"""两级评分卡（v1.1 锁定口径 + v1.2 公式注释）。

一级权重：先验 W0 + 画像偏移 Δ → clamp(5,50) → 归一化
一级得分 Cc = Σ(二级权重×二级分0—10)/100 ∈ [0,10]
基础分   S  = Σ(Wc×Cc)/10 ∈ [0,100]
排序分   R  = min(100, S + 偏好分)，偏好分 = round(5 + 10×affinity)

unknown 不赋值：二级指标缺失（None）时该指标不参与，一级内按已知权重归一并记录覆盖率；
覆盖率 <0.6 → ranking_eligible=False（不进正式排序）；0.6—0.8 → conditional_only。

口径说明：某个一级类别整体为 None 时，基础分按「该类权重计 0」保守处理，
不对剩余权重重新归一——避免数据缺口反而抬高总分。这是 v1.1 锁定的演示口径，
直接改动会影响金线分数，故保持不变，仅在此显式标注。
"""
from __future__ import annotations

import math
from typing import Any

from .config import CATEGORY_PRIORS, COVERAGE_HARD_MIN, COVERAGE_CONDITIONAL_MAX, LEVEL_MAP, SUBWEIGHTS


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _finite(value: Any) -> float | None:
    """有限数值 → float；其余（含 bool、NaN、inf、字符串）→ None。"""
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    v = float(value)
    return v if math.isfinite(v) else None


def resolve_weights(profile: dict, user_overrides: dict | None = None) -> dict[str, float]:
    """画像偏移 → 归一化一级权重。偏移映射是确定性代码，LLM 只产标签。"""
    prior_key = profile.get("weight_prior") or "regular"
    w0 = dict(CATEGORY_PRIORS.get(prior_key, CATEGORY_PRIORS["regular"]))
    delta = {k: 0.0 for k in w0}

    fields = profile.get("fields", {})
    if not isinstance(fields, dict):
        fields = {}

    def val(name: str) -> Any:
        f = fields.get(name)
        return f.get("value") if isinstance(f, dict) else None

    # 确定性偏移映射表（每条都是代码，不是 LLM 输出）
    if val("aesthetics_pull") == "strong":
        delta["aesthetics"] += 10
        delta["performance"] -= 5
    elif val("aesthetics_pull") == "none":
        delta["aesthetics"] -= 5
    if val("price_sensitivity") == "high":
        delta["price"] += 10
    elif val("price_sensitivity") == "low":
        delta["price"] -= 5
    focus = val("performance_focus") or []
    if isinstance(focus, list):
        if any(t in focus for t in ("durability", "court_grip", "ankle_support")):
            delta["performance"] += 5
    body = val("body_condition") or []
    if isinstance(body, list) and any("injury" in b or "wide_foot" in b for b in body if isinstance(b, str)):
        delta["fit"] += 3
    if val("scene_intensity") in ("amateur_match", "league"):
        # 联赛强度：性能/适配上移，口碑也更重要（高强度场景翻车的代价大）
        delta["performance"] += 5
        delta["fit"] += 5
        delta["reputation"] += 5
        delta["aesthetics"] -= 5
        delta["price"] -= 3

    if user_overrides and isinstance(user_overrides, dict):
        for k, v in user_overrides.items():
            if k not in delta:
                continue
            numeric = _finite(v)
            if numeric is None:
                # 非数值 / NaN / inf / bool 的脏覆盖直接忽略，不让整条确定性链路抛异常
                continue
            delta[k] += numeric

    clamped = {k: clamp(w0[k] + delta[k], 5, 50) for k in w0}
    total = sum(clamped.values())
    return {k: 100.0 * v / total for k, v in clamped.items()}


def level_to_score(level: str | None) -> float | None:
    """high/medium/low → 0—10；unknown/None/脏枚举 → None（不赋值，避免伪精确低分）。"""
    if level is None or not isinstance(level, str):
        return None
    mapped = LEVEL_MAP.get(level.lower())
    return None if mapped is None else mapped * 10.0


def range_to_score(value: float | int | None, lo: float, hi: float, invert: bool = False) -> float | None:
    """数值线性映射到 0—10；None/脏值 → None。"""
    v = _finite(value)
    if v is None:
        return None
    if hi == lo:
        return 10.0
    t = clamp((v - lo) / (hi - lo), 0.0, 1.0)
    if invert:
        t = 1.0 - t
    return round(t * 10.0, 2)


def aggregate_category(subscores: dict[str, float | None], category: str) -> tuple[float | None, float]:
    """一级聚合：跳过 None/脏值，按已知权重归一。返回 (得分0—10, 覆盖率)。"""
    weights = SUBWEIGHTS[category]
    known_w = 0.0
    acc = 0.0
    total_w = sum(weights.values())
    for key, w in weights.items():
        score = _finite(subscores.get(key))
        if score is not None:
            acc += w * score
            known_w += w
    if known_w == 0:
        return None, 0.0
    coverage = known_w / total_w
    # 按已知权重归一：得分 = acc/known_w（已含权重占比）
    return round(acc / known_w, 3), round(coverage, 3)


def compute_scores(
    category_scores: dict[str, float | None],
    coverage: dict[str, float],
    weights: dict[str, float],
    affinity: float,
) -> dict[str, Any]:
    """汇总基础分/排序分/门禁。"""
    base = 0.0
    for cat, w in weights.items():
        cs = _finite(category_scores.get(cat))
        if cs is not None:
            base += w * cs
    base = round(base / 10.0, 1)
    aff = _finite(affinity)
    aff = 0.0 if aff is None else aff
    bonus = round(5 + 10 * clamp(aff, 0.0, 1.0)) if aff > 0 else 0
    ranking = min(100.0, base + bonus)

    def cov(cat: str) -> float:
        v = _finite(coverage.get(cat, 0.0))
        return 0.0 if v is None else v

    eligible = all(cov(c) >= COVERAGE_HARD_MIN for c in weights)
    conditional = any(COVERAGE_HARD_MIN <= cov(c) < COVERAGE_CONDITIONAL_MAX for c in weights)
    return {
        "base_score": base,
        "preference_bonus": bonus,
        "ranking_score": round(ranking, 1),
        "ranking_eligible": eligible,
        "conditional_only": conditional,
    }
