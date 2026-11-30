"""价格判断：到手价瀑布 + 30 天序列 + 买/等公式。

买/等公式（§6.7，x=5%，y=2）：
- BUY_NOW：上游四闸与覆盖率门禁已通过（由编排器保证），且 final ≤ 序列最低×1.03、buffer≥2
- WAIT：有已标注依据的预期降幅 >5% 且 buffer≥2——无可靠预测依据时不得伪造预期降幅
- BUY_IF_CONFIRMED：接近低位但缓冲不足，需先确认到货与退换条件
- NO_TIME：物流+磨合已赶不上比赛，不催促购买
- HOLD_REVIEW：数据不足，明示人工复核
- 低库存不单独触发购买，只改变等待风险；文案统一「快照时记录为 N 双」

判定顺序说明：历史低位优先于预期降幅，避免用未核验的未来预测覆盖已发生的低价事实；
若未来快照同时提供已核验预期降幅，应重新复核该优先级。
"""
from __future__ import annotations

import math
from typing import Any

from .coupons import best_final_price, coupon_breakdown

NEAR_LOW_RATIO = 1.03
EXPECTED_DROP_THRESHOLD = 0.05


def series_stats(series: list[dict]) -> dict[str, Any]:
    """脏点跳过；0 是合法价格下界，用 is not None 而不是 truthy 判断。"""
    if not series:
        return {"min_final": None, "points": []}
    finals = []
    for p in series:
        if not isinstance(p, dict):
            continue
        v = p.get("final_price")
        if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0:
            finals.append(v)
    if not finals:
        return {"min_final": None, "points": series}
    return {"min_final": min(finals), "points": series}


def evaluate_price(
    sku: dict,
    coupons: list[dict],
    series: list[dict],
    series_provenance: str,
    days_to_game: int,
    breakin_sessions: int,
    size_stock: int,
) -> dict[str, Any]:
    final, _ = best_final_price(sku, coupons)
    breakdown = coupon_breakdown(sku, coupons)
    stats = series_stats(series)
    min_final = stats["min_final"]

    shipping = sku.get("shipping_days", 99)
    buffer_days = days_to_game - (shipping + breakin_sessions)

    # min_final == 0 是合法（ albeit 异常）价格，不能当作「无序列」；同时也避免除零
    if min_final is not None and min_final > 0:
        ratio = round(final / min_final, 4)
    else:
        ratio = None

    if ratio is not None and final <= min_final:
        position = "在该演示序列内最低" if series_provenance == "synthetic_series" else "30 天快照序列内最低"
    elif ratio is not None:
        position = f"高于序列最低 {round((ratio - 1) * 100)}%"
    else:
        position = "无序列数据"

    # ---- 买/等判定：历史低位不是未来降价预测；没有额外证据不得输出 WAIT ----
    advice = "HOLD_REVIEW"
    timing_reason = "价格或时间证据不足，建议人工复核"
    if buffer_days < 0:
        advice = "NO_TIME"
        timing_reason = "按快照物流与磨合估算已赶不上比赛，不应催促购买"
    elif ratio is not None:
        near_low = ratio <= NEAR_LOW_RATIO
        expected_drop = sku.get("expected_drop_pct")
        if near_low and buffer_days >= 2:
            advice = "BUY_NOW"
            timing_reason = "接近序列低位且赛前缓冲充足；库存只影响等待风险"
        elif isinstance(expected_drop, (int, float)) and not isinstance(expected_drop, bool) and expected_drop > EXPECTED_DROP_THRESHOLD and buffer_days >= 2:
            advice = "WAIT"
            timing_reason = f"存在已标注的预期降幅 {round(expected_drop * 100)}%，且等待不影响赛前使用"
        elif near_low:
            advice = "BUY_IF_CONFIRMED"
            timing_reason = "价格接近序列低位，但缓冲不足；只有确认到货与退换条件后才考虑购买"
        else:
            timing_reason = "当前价高于序列低位，但没有可靠的未来降价依据，继续人工核验而非预测"

    return {
        "sku_id": sku["sku_id"],
        "list_price": sku["list_price"],
        "coupon_breakdown": breakdown,
        "final_price": final,
        "is_conditional": sku.get("coupon_eligibility") == "unverified",
        "price_series_30d": stats["points"],
        "series_provenance": series_provenance,
        "series_min_final": min_final,
        "final_vs_series_min": ratio,
        "timing_advice": advice,
        "timing_reason": timing_reason,
        "timing_inputs": {
            "price_position": position,
            "arrival_buffer_days": buffer_days,
            "stock_at_snapshot": size_stock,
        },
        "stock_note": f"快照时记录为 {size_stock} 双",
        "channel_risk": channel_risk_note(sku),
    }


def channel_risk_note(sku: dict) -> str | None:
    ct = sku.get("channel_type")
    if ct == "personal_seller":
        return "个人卖家渠道：真伪与售后风险显著高于官方渠道，低价异常需警惕"
    if ct == "authorized_dealer":
        return "授权经销渠道：建议核对授权资质"
    return None
