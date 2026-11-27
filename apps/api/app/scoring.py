"""两级评分卡（v1.1 锁定口径 + v1.2 公式注释）。

一级权重：先验 W0 + 画像偏移 Δ → clamp(5,50) → 归一化
一级得分 Cc = Σ(二级权重×二级分0—10)/100 ∈ [0,10]
基础分   S  = Σ(Wc×Cc)/10 ∈ [0,100]
排序分   R  = min(100, S + 偏好分)，偏好分 = round(5 + 10×affinity)

unknown 不赋值：二级指标缺失（None）时该指标不参与，一级内按已知权重归一并记录覆盖率；
覆盖率 <0.6 → ranking_eligible=False（不进正式排序）；0.6—0.8 → conditional_only。
"""
from __future__ import annotations

from typing import Any

from .config import CATEGORY_PRIORS, COVERAGE_HARD_MIN, COVERAGE_CONDITIONAL_MAX, LEVEL_MAP, SUBWEIGHTS


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def resolve_weights(profile: dict, user_overrides: dict | None = None) -> dict[str, float]:
    """画像偏移 → 归一化一级权重。偏移映射是确定性代码，LLM 只产标签。"""
    prior_key = profile.get("weight_prior") or "regular"
    w0 = dict(CATEGORY_PRIORS.get(prior_key, CATEGORY_PRIORS["regular"]))
    delta = {k: 0.0 for k in w0}

    fields = profile.get("fields", {})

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
    if isinstance(body, list) and any("injury" in b or "wide_foot" in b for b in body):
        delta["fit"] += 3
    if val("scene_intensity") in ("amateur_match", "league"):
        # 联赛强度：性能/适配上移，口碑也更重要（高强度场景翻车的代价大）
        delta["performance"] += 5
        delta["fit"] += 5
        delta["reputation"] += 5
        delta["aesthetics"] -= 5
        delta["price"] -= 3

    if user_overrides:
        for k, v in user_overrides.items():
            if k in delta:
                delta[k] += float(v)

    clamped = {k: clamp(w0[k] + delta[k], 5, 50) for k in w0}
    total = sum(clamped.values())
    return {k: 100.0 * v / total for k, v in clamped.items()}


def level_to_score(level: str | None) -> float | None:
    """high/medium/low → 0—10；unknown/None → None（不赋值）。"""
    if level is None or level == "unknown":
        return None
    return LEVEL_MAP.get(level, 0.0) * 10.0


def range_to_score(value: float | int | None, lo: float, hi: float, invert: bool = False) -> float | None:
    """数值线性映射到 0—10；None → None。"""
    if value is None:
        return None
    if hi == lo:
        return 10.0
    t = clamp((value - lo) / (hi - lo), 0.0, 1.0)
    if invert:
        t = 1.0 - t
    return round(t * 10.0, 2)


def aggregate_category(subscores: dict[str, float | None], category: str) -> tuple[float | None, float]:
    """一级聚合：跳过 None，按已知权重归一。返回 (得分0—10, 覆盖率)。"""
    weights = SUBWEIGHTS[category]
    known_w = 0.0
    acc = 0.0
    total_w = sum(weights.values())
    for key, w in weights.items():
        score = subscores.get(key)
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
        cs = category_scores.get(cat)
        if cs is not None:
            base += w * cs
    base = round(base / 10.0, 1)
    bonus = round(5 + 10 * clamp(affinity, 0.0, 1.0)) if affinity > 0 else 0
    ranking = min(100.0, base + bonus)
    eligible = all(coverage.get(c, 0.0) >= COVERAGE_HARD_MIN for c in weights)
    conditional = any(COVERAGE_HARD_MIN <= coverage.get(c, 0.0) < COVERAGE_CONDITIONAL_MAX for c in weights)
    return {
        "base_score": base,
        "preference_bonus": bonus,
        "ranking_score": round(ranking, 1),
        "ranking_eligible": eligible,
        "conditional_only": (not conditional) is False and conditional,
    }
