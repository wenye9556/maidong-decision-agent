"""衣橱缺口三态判定。

- purchase_needed：无实战鞋或外底 severe_flat
- no_purchase_needed：tread≥60% 且穿着感受良好
- needs_info：15—60% 区间缺穿着感受等数据——不默认"买"
- defer_purchase（P2 Q&A 分支）：能撑本场但必须换——先穿旧的打、同时盯促销
"""
from __future__ import annotations

from typing import Any

TREAD_HEALTHY_MIN = 60
TREAD_SEVERE_MAX = 15


def evaluate_wardrobe(wardrobe: list[dict]) -> dict[str, Any]:
    shoes = [i for i in wardrobe if i.get("category") == "basketball_shoes"]
    jersey = [i for i in wardrobe if i.get("category") == "jersey"]
    brace = [i for i in wardrobe if i.get("category") == "ankle_brace"]
    socks = [i for i in wardrobe if i.get("category") == "socks"]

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

    shoe = shoes[0]
    tread = shoe.get("outsole_tread_remaining_pct")
    feel = shoe.get("wearing_feel")
    shoe_condition = {
        "name": shoe.get("name"),
        "tread_pct": tread,
        "wearing_feel": feel,
    }

    if tread is None:
        return {
            "status": "needs_info",
            "summary": "旧鞋外底磨损程度未知——需要补充信息才能判断，不默认购买",
            "owned": owned_summary,
            "evidence_ids": [f"ward:{shoe.get('item_id', 'shoe')}.tread.unknown"],
            "shoe_condition": shoe_condition,
        }

    if tread <= TREAD_SEVERE_MAX:
        return {
            "status": "purchase_needed",
            "summary": f"旧实战鞋外底胎纹仅剩 {tread}%——灰尘水泥地抓地风险真实存在，缺口确认：室外篮球鞋 ×1",
            "owned": owned_summary,
            "evidence_ids": [f"ward:{shoe.get('item_id', 'shoe')}.outsole_tread"],
            "shoe_condition": shoe_condition,
        }

    if tread >= TREAD_HEALTHY_MIN and feel in ("good", "ok"):
        return {
            "status": "no_purchase_needed",
            "summary": f"旧鞋胎纹剩余 {tread}% 且穿着感受良好——不建议买，保留预算",
            "owned": owned_summary,
            "evidence_ids": [f"ward:{shoe.get('item_id', 'shoe')}.outsole_tread"],
            "shoe_condition": shoe_condition,
        }

    # 中间区间
    if feel is None:
        return {
            "status": "needs_info",
            "summary": f"旧鞋胎纹 {tread}% 处于临界区间，但缺少穿着感受信息——不默认购买",
            "owned": owned_summary,
            "evidence_ids": [f"ward:{shoe.get('item_id', 'shoe')}.outsole_tread"],
            "shoe_condition": shoe_condition,
        }
    if feel in ("good", "ok"):
        return {
            "status": "defer_purchase",
            "summary": f"旧鞋胎纹 {tread}%，本场可撑但寿命将尽——建议先穿旧鞋打完联赛，同时盯促销窗口，赛后购入",
            "owned": owned_summary,
            "evidence_ids": [f"ward:{shoe.get('item_id', 'shoe')}.outsole_tread"],
            "shoe_condition": shoe_condition,
        }
    return {
        "status": "purchase_needed",
        "summary": f"旧鞋胎纹 {tread}% 且穿着感受差——抓地/缓震已不可靠，缺口确认",
        "owned": owned_summary,
        "evidence_ids": [f"ward:{shoe.get('item_id', 'shoe')}.outsole_tread"],
        "shoe_condition": shoe_condition,
    }
