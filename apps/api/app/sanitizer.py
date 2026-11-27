"""医疗红线与诚信文案 sanitizer（双保险之后端正则改写，SSE 发射前执行）。

第一保险在系统提示词与模板；本模块是第二保险：任何 outbound 文本过此管道。
CI lint（scripts/lint_redlines.py）全仓扫描是第三道。
"""
from __future__ import annotations

import re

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


def redact_sensitive(obj, sensitive_fields: tuple[str, ...] = ("ankle_injury", "weight", "height", "injury_history")):
    """审计/日志发射端脱敏。"""
    if isinstance(obj, dict):
        return {
            k: (f"[SENSITIVE:{k}]" if k in sensitive_fields else redact_sensitive(v, sensitive_fields))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [redact_sensitive(v, sensitive_fields) for v in obj]
    return obj
