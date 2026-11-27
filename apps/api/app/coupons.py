"""券解析引擎（v1.2 券一致性核心）。

规则语义：
- scope=store：该店铺（store_id 匹配）内所有 SKU 可用
- scope=platform：该平台（platform 匹配）指定类目（category 匹配）内 SKU 可用
- scope=single_sku：仅指定 SKU 可用
- stackable=false 的券互斥（取最优惠组合）；threshold 满减券按 list_price 判定门槛

校验器第 18 条与运行时共用同一实现：每 SKU 的 final_price 必须等于
"用尽全部适用券后的理论最低到手价"。
"""
from __future__ import annotations

from itertools import combinations
from typing import Any


def coupon_applies(coupon: dict, sku: dict) -> bool:
    scope = coupon.get("scope")
    if scope == "single_sku":
        return sku["sku_id"] in coupon.get("sku_ids", [])
    if scope == "store":
        return sku.get("store_id") == coupon.get("store_id")
    if scope == "platform":
        if sku.get("platform") != coupon.get("platform"):
            return False
        cats = coupon.get("categories")
        if not cats:
            return True
        return sku.get("category") in cats
    return False


def _satisfies_threshold(coupon: dict, list_price: int) -> bool:
    threshold = coupon.get("threshold") or 0
    return list_price >= threshold


def best_final_price(sku: dict, coupons: list[dict]) -> tuple[int, list[dict]]:
    """返回 (理论最低到手价, 使用的券列表)。

    在适用券集合中枚举可叠加组合，取最低；不叠加券单独比较。
    """
    applicable = [c for c in coupons if coupon_applies(c, sku) and _satisfies_threshold(c, sku["list_price"])]
    if not applicable:
        return sku["list_price"], []

    stackable = [c for c in applicable if c.get("stackable", True)]
    exclusive = [c for c in applicable if not c.get("stackable", True)]

    best_price = sku["list_price"]
    best_combo: list[dict] = []

    # 可叠加券：全部叠加（满减门槛按 list 判定，简化模型，文档口径）
    if stackable:
        total_discount = sum(c["amount"] for c in stackable)
        price = max(0, sku["list_price"] - total_discount)
        if price < best_price:
            best_price = price
            best_combo = list(stackable)

    # 互斥券：单张或（单张+全部可叠加）
    for ex in exclusive:
        for include_stack in (False, True):
            combo = [ex] + (list(stackable) if include_stack else [])
            total = sum(c["amount"] for c in combo)
            price = max(0, sku["list_price"] - total)
            if price < best_price:
                best_price = price
                best_combo = combo
            # 任意子集也枚举（互斥券组内多张时）
    if len(exclusive) > 1:
        for r in range(1, len(exclusive) + 1):
            for subset in combinations(exclusive, r):
                if len(subset) > 1:
                    continue  # 互斥券彼此不可组合
                combo = list(subset) + list(stackable)
                total = sum(c["amount"] for c in combo)
                price = max(0, sku["list_price"] - total)
                if price < best_price:
                    best_price = price
                    best_combo = combo

    return best_price, best_combo


def coupon_breakdown(sku: dict, coupons: list[dict]) -> list[dict]:
    """到手价瀑布数据。"""
    _, used = best_final_price(sku, coupons)
    return [
        {
            "rule_id": c["rule_id"],
            "label": c["label"],
            "amount": c["amount"],
            "scope": c["scope"],
            "condition": c.get("condition"),
        }
        for c in used
    ]
