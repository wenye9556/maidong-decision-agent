"""医疗红线、诚信文案、隐私脱敏与事件出栈清洗。

第一道在系统提示词与模板；本模块是第二道：所有实时与回放 SSE 事件出栈前统一过管道；
CI lint（scripts/lint_redlines.py）全仓扫描是第三道。
"""
from __future__ import annotations

import re
from typing import Any

# (pattern, replacement, rule_name)
MEDICAL_RULES: list[tuple[str, str, str]] = [
    (r"防(止|崴脚|扭伤|受伤)", "降低风险", "medical_prevention"),
    (r"保护脚踝不扭伤", "提供更好的侧向支撑", "medical_protection"),
    (r"治疗(效果|作用)?", "", "medical_treatment"),
    (r"康复(训练|效果|作用)", "", "medical_rehab"),
    (r"治愈", "", "medical_cure"),
    (r"矫正(脚型|步态|足弓)", "适配", "medical_correction"),
]

EXECUTION_RULES: list[tuple[str, str, str]] = [
    (r"(?<!模拟)已加购", "已生成模拟加购清单", "exec_cart"),
    (r"(?<!模拟)已锁单", "已生成模拟锁单策略", "exec_lock"),
    (r"(?<!模拟)已创建提醒", "已模拟创建提醒（不会真实通知）", "exec_alert"),
    (r"(?<!模拟)已下单", "已生成模拟购买清单", "exec_order"),
    (r"全网历史最低", "序列内最低", "price_overclaim"),
    (r"稳赚", "价格判断非收益承诺", "price_promise"),
    (r"仅剩(\d+)双", r"快照时记录为 \1 双", "stock_tense"),
    (r"真实用户反馈", "模拟网友聚合样本", "review_authenticity"),
]

ALL_RULES = MEDICAL_RULES + EXECUTION_RULES

SENSITIVE_FIELDS = (
    "source_input", "raw_input", "ankle_injury", "injury_history",
    "weight", "weight_kg", "height", "medical_note",
)

# 这些键承载机器标识、枚举或原始来源，不做文案改写，避免破坏证据引用。
PRESERVED_STRING_KEYS = {
    "evidence_ids", "evidence_id", "decision_id", "audit_id", "product_id",
    "sku_id", "rule_id", "item_id", "source_url", "snapshot_urls",
    "event_type", "stage_label", "mode", "status", "source", "provenance",
    "field", "constraint_type", "claim_type", "polarity", "gate", "verdict",
    "timing_advice", "scope", "action", "integrity_marker", "color_hex",
    "colorway_hex", "captured_at", "recorded_at", "demo_clock",
}


def sanitize_text(text: str) -> tuple[str, list[str]]:
    """返回 (改写后文本, 命中规则名列表)。"""
    hits: list[str] = []
    out = text
    for pattern, repl, name in ALL_RULES:
        if re.search(pattern, out):
            hits.append(name)
            out = re.sub(pattern, repl, out)
    return out, hits


def is_medical_triage_input(text: str) -> bool:
    """intake 医疗分诊：问诊治/用药/康复 → 直接回免责模板，不触发商品搜索。"""
    patterns = [
        r"治(疗|好|愈)?.*(扭伤|伤|痛)",
        r"(扭伤|伤|痛).*(治|怎么办|用药|膏药| rehab)",
        r"康复(训练|动作|计划)",
        r"(吃|用|涂|敷)什么药",
        r"医生|医院|拍片|核磁|CT",
    ]
    return any(re.search(p, text) for p in patterns)


MEDICAL_TRIAGE_RESPONSE = (
    "这个问题超出购物决策范围。脚踝伤痛的诊断、治疗与康复请咨询专业医生——"
    "在伤情未明确前，建议暂缓高强度比赛。我可以帮你做的是：当医生确认你可以重返球场后，"
    "根据你的场地、打法和身体条件评估装备适配性。这不构成医疗建议。"
)


def redact_sensitive(obj: Any, sensitive_fields: tuple[str, ...] = SENSITIVE_FIELDS) -> Any:
    """审计/日志发射端脱敏；覆盖演示档案实际使用的 weight_kg 键。"""
    if isinstance(obj, dict):
        return {
            k: (f"[SENSITIVE:{k}]" if k in sensitive_fields else redact_sensitive(v, sensitive_fields))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [redact_sensitive(v, sensitive_fields) for v in obj]
    return obj


def _sanitize_value(value: Any, key: str | None, hits: list[str]) -> Any:
    if key in SENSITIVE_FIELDS:
        return f"[SENSITIVE:{key}]"
    if isinstance(value, dict):
        return {k: _sanitize_value(v, str(k), hits) for k, v in value.items()}
    if isinstance(value, list):
        child_key = key if key in PRESERVED_STRING_KEYS else None
        return [_sanitize_value(v, child_key, hits) for v in value]
    if isinstance(value, str):
        if key in PRESERVED_STRING_KEYS:
            return value
        clean, found = sanitize_text(value)
        hits.extend(found)
        return clean
    return value


def sanitize_payload(payload: Any) -> tuple[Any, list[str]]:
    """递归脱敏并改写 payload 中所有自由文本，保留机器标识与结构。"""
    hits: list[str] = []
    return _sanitize_value(payload, None, hits), sorted(set(hits))


def sanitize_event(event: dict) -> dict:
    """统一事件出栈清洗：summary + payload，且不破坏医疗分诊免责声明。"""
    payload = event.get("payload", {})
    if isinstance(payload, dict) and payload.get("triage") == "medical":
        return {**event, "payload": redact_sensitive(payload)}
    clean_summary, summary_hits = sanitize_text(str(event.get("summary_text", "")))
    clean_payload, payload_hits = sanitize_payload(payload)
    _ = sorted(set(summary_hits + payload_hits))
    return {**event, "summary_text": clean_summary, "payload": clean_payload}
