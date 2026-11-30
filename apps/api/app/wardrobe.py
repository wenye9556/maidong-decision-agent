"""衣橱缺口四态判定（确定性）。

四态：
- purchase_needed：无实战鞋、任一鞋外底 severe_flat，或穿着感受明确变差
- no_purchase_needed：最差的一双仍胎纹健康且感受良好——敢说不买
- needs_info：磨损/感受数据缺失或取值无法识别——不默认「买」
- defer_purchase：临界区间但本场可撑——先穿旧的打、同时盯促销

多鞋口径：只要有一双明确磨平就确认缺口；否则以胎纹最低的一双为准。
任何无法解析的胎纹都优先降级为 needs_info，绝不把脏数据当作「可以买」的依据。
"""
from __future__ import annotations

import math
from typing import Any

TREAD_HEALTHY_MIN = 60
TREAD_SEVERE_MAX = 15

GOOD_FEELS = frozenset({"good", "ok"})
BAD_FEELS = frozenset({"bad", "poor", "worn", "worn_out", "uncomfortable", "slippery", "loose"})


def _tread_pct(shoe: dict) -> float | None:
    """安全解析胎纹百分比；脏值/越界一律返回 None（不臆造）。"""
    raw = shoe.get("outsole_tread_remaining_pct")
    if raw is None or isinstance(raw, bool):
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value) or not 0 <= value <= 100:
        return None
    return value


def _condition(shoe: dict) -> dict[str, Any]:
    """保留快照原值，不把 int 悄悄变成 float，避免前端展示漂移。"""
    return {
        "name": shoe.get("name"),
        "tread_pct": shoe.get("outsole_tread_remaining_pct"),
        "wearing_feel": shoe.get("wearing_feel"),
    }


def evaluate_wardrobe(wardrobe: list[dict]) -> dict[str, Any]:
    items = [i for i in wardrobe if isinstance(i, dict)]
    shoes = [i for i in items if i.get("category") == "basketball_shoes"]
    jersey = [i for i in items if i.get("category") == "jersey"]
    brace = [i for i in items if i.get("category") == "ankle_brace"]
    socks = [i for i in items if i.get("category") == "socks"]

    owned_summary = {
        "jersey": len(jersey),
        "ankle_brace": len(brace),
        "socks": len(socks),
        "basketball_shoes": len(shoes),
    }

    if not shoes:
        return {
            "status": "purchase_needed",
            "summary": "衣橱中没有实战篮球鞋——缺口确认",
            "owned": owned_summary,
            "evidence_ids": ["ward:inventory.empty_shoes"],
            "shoe_condition": None,
        }

    label = "旧实战鞋" if len(shoes) == 1 else f"衣橱 {len(shoes)} 双实战鞋中最差的一双"
    parsed = [(shoe, _tread_pct(shoe)) for shoe in shoes]

    # 任一鞋明确磨平 → 缺口已确认，不必等其他鞋的数据补齐
    severe = [(shoe, tread) for shoe, tread in parsed if tread is not None and tread <= TREAD_SEVERE_MAX]
    if severe:
        shoe, tread = min(severe, key=lambda pair: pair[1])
        return {
            "status": "purchase_needed",
            "summary": f"{label}外底胎纹仅剩 {tread:g}%——灰尘水泥地抓地风险真实存在，缺口确认：室外篮球鞋 ×1",
            "owned": owned_summary,
            "evidence_ids": [f"ward:{shoe.get('item_id', 'shoe')}.outsole_tread"],
            "shoe_condition": _condition(shoe),
        }

    # 存在无法解析的胎纹 → 不默认买（单鞋时沿用既有文案口径）
    unknown = [shoe for shoe, tread in parsed if tread is None]
    if unknown:
        shoe = unknown[0]
        summary = (
            "旧鞋外底磨损程度未知——需要补充信息才能判断，不默认购买"
            if len(shoes) == 1 and len(unknown) == 1
            else f"衣橱 {len(shoes)} 双实战鞋中有 {len(unknown)} 双磨损程度未知——需要补充信息才能判断，不默认购买"
        )
        return {
            "status": "needs_info",
            "summary": summary,
            "owned": owned_summary,
            "evidence_ids": [f"ward:{shoe.get('item_id', 'shoe')}.tread.unknown"],
            "shoe_condition": _condition(shoe),
        }

    # 全部可解析且均 >15%：以最差的一双为准
    shoe, tread = min(parsed, key=lambda pair: pair[1])
    feel = shoe.get("wearing_feel")
    eids = [f"ward:{shoe.get('item_id', 'shoe')}.outsole_tread"]

    if tread >= TREAD_HEALTHY_MIN and feel in GOOD_FEELS:
        return {
            "status": "no_purchase_needed",
            "summary": f"{label}胎纹剩余 {tread:g}% 且穿着感受良好——不建议买，保留预算",
            "owned": owned_summary,
            "evidence_ids": eids,
            "shoe_condition": _condition(shoe),
        }

    # feel 缺失或取值不在已知白名单 → 归为信息不足，绝不推断为「感受差」
    if feel is None or (feel not in GOOD_FEELS and feel not in BAD_FEELS):
        return {
            "status": "needs_info",
            "summary": f"{label}胎纹 {tread:g}% 处于临界区间，但穿着感受缺失或取值无法识别——不默认购买",
            "owned": owned_summary,
            "evidence_ids": eids,
            "shoe_condition": _condition(shoe),
        }

    if feel in GOOD_FEELS:
        return {
            "status": "defer_purchase",
            "summary": f"{label}胎纹 {tread:g}%，本场可撑但寿命将尽——建议先穿旧鞋打完联赛，同时盯促销窗口，赛后购入",
            "owned": owned_summary,
            "evidence_ids": eids,
            "shoe_condition": _condition(shoe),
        }

    return {
        "status": "purchase_needed",
        "summary": f"{label}胎纹 {tread:g}% 且穿着感受明确变差——抓地/缓震已不可靠，缺口确认",
        "owned": owned_summary,
        "evidence_ids": eids,
        "shoe_condition": _condition(shoe),
    }
