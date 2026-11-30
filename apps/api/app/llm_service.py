"""LLM 理解层：需求画像抽取、离线规则回退与解释 claims 校验。

边界铁律：
- LLM 只做理解与表达；过滤、评分、价格判断全部由确定性引擎完成
- 追问、解释文案与最终报告由编排器/报告层确定性生成，不把决策权交给模型
- 抽取输出必须过 schema/枚举校验，失败回退关键词规则解析
- 解释输出为结构化 claims，后端校验 evidence_id 存在性、字段映射与极性，失败剥离
- 抽取超时默认 12s、解释超时默认 8s；两次超时均无缝回退本地确定性链路
"""
from __future__ import annotations

import json
import re
from typing import Any

from .config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, LLM_TIMEOUT_EXTRACT, LLM_TIMEOUT_EXPLAIN

# ---------- 抽取 ----------

EXTRACT_ENUMS = {
    "scene_intensity": {"casual", "regular", "amateur_match", "league", None},
    "position": {"guard", "wing", "big", "unknown", None},
    "price_sensitivity": {"low", "medium", "high", None},
    "aesthetics_pull": {"none", "mild", "strong", None},
    "time_pressure": {"deadline", "flexible", None},
    "emotional_driver": {"none", "star_fan", "impulse_new", None},
    "buy_motive": {"self", "gift", "impulse_star", "collection", None},
    "experience_level": {"novice", "casual", "veteran", None},
}

EXTRACT_SYSTEM_PROMPT = """你是购物需求理解器。从用户的非标准需求描述中抽取结构化画像。
只输出 JSON，不要输出任何其他文字。每个字段给出 confidence(0-1) 与 evidence_quote（原句证据片段，不超过 8 个字，无则 null）。
输出务必精简，不要格式化空白。禁止输出医疗建议相关字段。拿不准的字段 value 给 null。

输出 schema：
{
  "scene_intensity": {"value": "casual|regular|amateur_match|league|null", "confidence": 0-1, "evidence_quote": "..."},
  "position": {"value": "guard|wing|big|unknown|null", ...},
  "price_sensitivity": {"value": "low|medium|high|null", ...},
  "aesthetics_pull": {"value": "none|mild|strong|null", ...},
  "performance_focus": {"value": ["court_grip","durability","cushion","ankle_support","lightweight","ventilation"], ...},
  "body_condition": {"value": ["weight_heavy","wide_foot","narrow_foot","ankle_injury","knee_issue","flat_foot"], ...},
  "time_pressure": {"value": "deadline|flexible|null", ...},
  "emotional_driver": {"value": "none|star_fan|impulse_new|null", ...},
  "buy_motive": {"value": "self|gift|impulse_star|collection|null", ...},
  "experience_level": {"value": "novice|casual|veteran|null", ...},
  "hard_constraints": {
    "budget": number|null,
    "court": "indoor|outdoor_concrete|outdoor_plastic|null",
    "deadline_days": number|null,
    "brace_required": true|false|null,
    "star_player": string|null,
    "size_hint": string|null
  }
}"""


def validate_extraction(data: dict) -> bool:
    """枚举、结构与证据引文校验；Prompt 约束必须由代码兜底。"""
    if not isinstance(data, dict):
        return False
    # 证据引文超长是输出瑕疵不是语义错误：先截断到 8 字再校验，不整条回退
    for field in list(EXTRACT_ENUMS) + ["performance_focus", "body_condition"]:
        node = data.get(field)
        if isinstance(node, dict) and isinstance(node.get("evidence_quote"), str) and len(node["evidence_quote"]) > 8:
            node["evidence_quote"] = node["evidence_quote"][:8]
    for field, allowed in EXTRACT_ENUMS.items():
        node = data.get(field)
        if not isinstance(node, dict):
            return False
        if node.get("value") not in allowed:
            return False
        conf = node.get("confidence")
        if not isinstance(conf, (int, float)) or isinstance(conf, bool) or not (0 <= conf <= 1):
            return False
        quote = node.get("evidence_quote")
        if quote is not None and (not isinstance(quote, str) or len(quote) > 8):
            return False
    for list_field in ("performance_focus", "body_condition"):
        node = data.get(list_field)
        if not isinstance(node, dict):
            return False
        # prompt 明说拿不准给 null：列表字段的 null 是合法「未知」，规一为 [] 而不是整条判死
        if node.get("value") is None:
            node["value"] = []
        if not isinstance(node.get("value"), list):
            return False
        conf = node.get("confidence")
        if not isinstance(conf, (int, float)) or isinstance(conf, bool) or not (0 <= conf <= 1):
            return False
        quote = node.get("evidence_quote")
        if quote is not None and (not isinstance(quote, str) or len(quote) > 8):
            return False
        allowed = {
            "performance_focus": {"court_grip", "durability", "cushion", "ankle_support", "lightweight", "ventilation"},
            "body_condition": {"weight_heavy", "wide_foot", "narrow_foot", "ankle_injury", "knee_issue", "flat_foot"},
        }[list_field]
        if any(item not in allowed for item in node["value"]):
            return False
    hard = data.get("hard_constraints")
    if not isinstance(hard, dict):
        return False
    if hard.get("budget") is not None and (not isinstance(hard["budget"], (int, float)) or isinstance(hard["budget"], bool) or not 100 <= hard["budget"] <= 100000):
        return False
    if hard.get("court") not in ("indoor", "outdoor_concrete", "outdoor_plastic", None):
        return False
    if hard.get("deadline_days") is not None and (not isinstance(hard["deadline_days"], (int, float)) or isinstance(hard["deadline_days"], bool) or not 0 <= hard["deadline_days"] <= 365):
        return False
    if hard.get("brace_required") not in (True, False, None):
        return False
    for text_field in ("star_player", "size_hint"):
        if hard.get(text_field) is not None and not isinstance(hard[text_field], str):
            return False
    return True


def rule_based_fallback(user_input: str) -> dict:
    """LLM 失败时的关键词规则解析回退（低置信标注）。"""
    def field(value, quote=None):
        return {"value": value, "confidence": 0.45, "evidence_quote": quote, "source": "rule_fallback", "user_edited": False}

    def listfield(values, quote=None):
        return {"value": values, "confidence": 0.45, "evidence_quote": quote, "source": "rule_fallback", "user_edited": False}

    scene = None
    if re.search(r"联赛|比赛|对抗", user_input):
        scene = "amateur_match"
    elif re.search(r"随便|养生|娱乐", user_input):
        scene = "casual"
    elif re.search(r"训练|常打", user_input):
        scene = "regular"

    focus = []
    if re.search(r"水泥|外场|室外", user_input):
        focus += ["durability", "court_grip"]
    if re.search(r"缓震|膝盖", user_input):
        focus.append("cushion")
    if re.search(r"踝|崴", user_input):
        focus.append("ankle_support")

    body = []
    if re.search(r"踝|崴", user_input):
        body.append("ankle_injury")
    if re.search(r"宽脚|脚宽", user_input):
        body.append("wide_foot")

    budget = None
    # 预算抓取要容忍口语：「预算大概600」「600块以内」「我只有400」「最多500」
    m = (
        re.search(r"预算[^0-9]{0,6}(\d{3,5})", user_input)
        or re.search(r"(?:只有|最多|顶多|控制在|不超过|就)\s*(\d{3,5})\s*(?:块|元)?", user_input)
        or re.search(r"(\d{3,5})\s*(?:块|元)?\s*(?:以内|左右|上下|之内)", user_input)
    )
    if m:
        budget = int(m.group(1))

    # 尺码：「41码」「穿42.5」「我码数是41」「鞋码41」
    size_hint = None
    ms = re.search(r"(?:码数?是?|鞋码|穿|尺码)?\s*(\d{2}(?:\.5)?)\s*(?:码|eu)", user_input, re.IGNORECASE)
    if ms:
        size_hint = f"{ms.group(1)}码"

    # 打法/位置口头描述 → position 标签（确定性映射）
    position = None
    if re.search(r"突破|后卫|变向|速度|控卫|分卫", user_input):
        position = "guard"
    elif re.search(r"中锋|大前|内线|篮板|背打", user_input):
        position = "big"
    elif re.search(r"锋线|小前|侧翼", user_input):
        position = "wing"

    star_player = None
    for pattern, player in (
        (r"詹姆斯|勒布朗|lebron", "lebron"), (r"韦德|wade", "wade"),
        (r"库里|curry", "curry"), (r"欧文|irving", "irving"),
        (r"杜兰特|durant", "durant"), (r"哈登|harden", "harden"),
    ):
        if re.search(pattern, user_input, re.IGNORECASE):
            star_player = player
            break

    if re.search(r"(不|无需|不用|没|别).{0,6}(需要|戴|用)?护踝|护踝.{0,4}(不需要|不用|不戴)", user_input):
        brace_required = False
    elif re.search(r"护踝", user_input):
        brace_required = True
    else:
        brace_required = None

    prior_map = {
        "casual": "casual",
        "regular": "regular",
        "amateur_match": "amateur_match",
        "league": "amateur_match",
    }
    weight_prior = prior_map.get(scene, "regular")

    return {
        "fields": {
            "scene_intensity": field(scene),
            "position": field(position, "突破" if position == "guard" else None),
            "price_sensitivity": field("high" if budget and budget < 600 else None),
            "aesthetics_pull": field("strong" if re.search(r"帅|颜值|好看|配色", user_input) else None),
            "performance_focus": listfield(focus),
            "body_condition": listfield(body),
            "time_pressure": field("deadline" if re.search(r"下周|明天|后天|周末|周六|周日", user_input) else None),
            "emotional_driver": field("star_fan" if re.search(r"詹姆斯|库里|科比|韦德|哈登|杜兰特|欧文|约基奇", user_input) else None),
            "buy_motive": field("gift" if re.search(r"送|给.*买", user_input) else "self"),
            "experience_level": field(None),
        },
        "overall_confidence": 0.45,
        "source_input": user_input,
        "fallback_used": True,
        "weight_prior": weight_prior,
        "hard_constraints": {
            "budget": budget,
            "court": ("outdoor_concrete" if re.search(r"水泥", user_input) else "indoor" if re.search(r"室内|木地板", user_input) else None),
            "deadline_days": (1 if re.search(r"明天", user_input) else 2 if re.search(r"后天", user_input) else 6 if re.search(r"下周", user_input) else None),
            "brace_required": brace_required,
            "star_player": star_player,
            "size_hint": size_hint,
        },
    }


def normalize_llm_extraction(raw: dict, user_input: str) -> dict:
    """LLM 抽取结果 → RequirementProfile 形状。"""
    def norm(node, src="llm_extract"):
        return {
            "value": node.get("value"),
            "confidence": node.get("confidence", 0.5),
            "evidence_quote": node.get("evidence_quote"),
            "source": src,
            "user_edited": False,
        }

    fields = {}
    for name in (
        "scene_intensity", "position", "price_sensitivity", "aesthetics_pull",
        "performance_focus", "body_condition", "time_pressure",
        "emotional_driver", "buy_motive", "experience_level",
    ):
        fields[name] = norm(raw.get(name, {}))

    scene = fields["scene_intensity"]["value"]
    prior = {
        "casual": "casual",
        "regular": "regular",
        "amateur_match": "amateur_match",
        "league": "amateur_match",
    }.get(scene, "regular")

    known_confidences = [f["confidence"] for f in fields.values() if f.get("value") not in (None, [])]
    return {
        "fields": fields,
        "overall_confidence": round(sum(known_confidences) / len(known_confidences), 3) if known_confidences else 0.0,
        "source_input": user_input,
        "fallback_used": False,
        "weight_prior": prior,
        "hard_constraints": raw.get("hard_constraints", {}),
    }


def chat_completions_url(base_url: str | None) -> str:
    """兼容服务根地址、/v1 地址和完整 chat/completions 地址，避免重复拼接 /v1。"""
    base = (base_url or "https://api.deepseek.com").rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    if base.endswith("/v1"):
        return f"{base}/chat/completions"
    return f"{base}/v1/chat/completions"


def extract_requirement(
    user_input: str,
    timeout: float = LLM_TIMEOUT_EXTRACT,
    allow_network: bool = True,
) -> dict:
    """主入口：联网增强时调用 LLM；离线模式强制走本地规则，绝不因存在 key 而外呼。"""
    if not allow_network or not LLM_API_KEY:
        profile = rule_based_fallback(user_input)
        profile["fallback_reason"] = "offline_mode" if not allow_network else "key_missing"
        return profile
    try:
        import httpx

        payload = {
            "model": LLM_MODEL or "deepseek-3.2",
            "messages": [
                {"role": "system", "content": EXTRACT_SYSTEM_PROMPT},
                {"role": "user", "content": user_input},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.1,
            "max_tokens": 1200,
            # deepseek-3.2 推理链实测使延迟 ×2-3 且偶发 JSON 破损；
            # reasoning_effort=none 实测 3.9s 稳定干净 JSON（scripts/test_llm_params.py）
            "reasoning_effort": "none",
        }
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(
                chat_completions_url(LLM_BASE_URL),
                headers={"Authorization": f"Bearer {LLM_API_KEY}"},
                json=payload,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            data = json.loads(content)
        if not validate_extraction(data):
            profile = rule_based_fallback(user_input)
            profile["fallback_reason"] = "schema_validation_failed"
            return profile
        profile = normalize_llm_extraction(data, user_input)
        profile["hard_constraints"] = data.get("hard_constraints", {})
        profile["fallback_reason"] = None
        return profile
    except Exception as exc:
        # 不向事件流泄露响应体、请求头或密钥；仅保留可诊断的异常类别。
        profile = rule_based_fallback(user_input)
        profile["fallback_reason"] = f"llm_unavailable:{type(exc).__name__}"
        return profile


# ---------- 解释 claims 校验 ----------

# 与 contracts/decision_plan.json 的 claim_type / polarity 枚举保持一致。
# 契约是单一事实源：新增 claim_type 或证据前缀时，两处必须同步。
CLAIM_TYPE_FIELD_MAP = {
    # rule:coupon_math 是 build_claims() 里价格论断实际引用的规则证据；
    # 历史实现漏掉该前缀，一旦校验接入就会把合法价格 claim 整条剥离。
    "price": ["sku:", "price:", "rule:buy_wait", "rule:coupon_math"],
    "sizing": ["sku:", "prod:", "user:"],
    "performance": ["prod:", "rev:"],
    "stock": ["sku:"],
    "logistics": ["sku:"],
    "review": ["rev:"],
    "fit": ["prod:", "rev:", "user:"],
    "wardrobe": ["ward:"],
    "authorization": ["rule:"],
    "general": [],
}

# 与 contracts/decision_plan.json 中 polarity 的 enum 逐字一致：
# ["positive", "negative", "neutral", "uncertain"]。
# 历史实现写成 "unknown"，会把合法的冲突 claim（uncertain）整条剥离。
CLAIM_POLARITIES = frozenset({"positive", "negative", "neutral", "uncertain"})
DEFAULT_POLARITY = "uncertain"


def validate_claims(claims: list[dict], valid_evidence_ids: set[str]) -> tuple[list[dict], list[dict]]:
    """校验 claims：证据存在 + 每个证据都匹配 claim_type + 极性合法。"""
    passed, dropped = [], []
    for claim in claims:
        if not isinstance(claim, dict):
            dropped.append(claim)
            continue
        ids = claim.get("evidence_ids") or []
        ctype = claim.get("claim_type", "general")
        if not isinstance(ids, list) or not ids or not claim.get("statement"):
            dropped.append(claim)
            continue
        if any(not isinstance(eid, str) or eid not in valid_evidence_ids for eid in ids):
            dropped.append(claim)
            continue
        if claim.get("polarity", DEFAULT_POLARITY) not in CLAIM_POLARITIES:
            dropped.append(claim)
            continue
        prefixes = CLAIM_TYPE_FIELD_MAP.get(ctype, [])
        if prefixes and not all(any(eid.startswith(p) for p in prefixes) for eid in ids):
            dropped.append(claim)
            continue
        passed.append(claim)
    return passed, dropped
