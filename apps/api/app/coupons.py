"""券解析引擎（v1.2 券一致性核心）。

规则语义：
- scope=store：该店铺（store_id 匹配）内所有 SKU 可用
- scope=platform：该平台（platform 匹配）指定类目（category 匹配）内 SKU 可用
- scope=single_sku：仅指定 SKU 可用
- stackable=false 的券互斥（单张，或单张 + 全部可叠加券）；threshold 满减券按 list_price 判定门槛

校验器第 18 条与运行时共用同一实现：每 SKU 的 final_price 必须等于
「用尽全部适用券后的理论最低到手价」。

输入防御：重复 rule_id 去重、非法/负数/非有限金额券忽略、缺失关键字段跳过。
这是演示简化模型：满减门槛按挂牌价判定，不递归考虑券后价再次触发门槛。
"""
from __future__ import annotations

import math
from typing import Any


def _amount(coupon: dict) -> float | None:
    """券面额必须是有限正数；脏券直接忽略，避免把价格打到 0 或负数。"""
    raw = coupon.get("amount")
    if raw is None or isinstance(raw, bool):
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value) or value <= 0:
        return None
    return value


def _list_price(sku: dict) -> float:
    raw = sku.get("list_price")
    if raw is None or isinstance(raw, bool):
        return 0.0
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return 0.0
    return value if math.isfinite(value) and value >= 0 else 0.0


def coupon_applies(coupon: dict, sku: dict) -> bool:
    if not isinstance(coupon, dict) or not isinstance(sku, dict):
        return False
    scope = coupon.get("scope")
    if scope == "single_sku":
        ids = coupon.get("sku_ids") or []
        return isinstance(ids, (list, tuple, set)) and sku.get("sku_id") in ids
    if scope == "store":
        store = coupon.get("store_id")
        return store is not None and sku.get("store_id") == store
    if scope == "platform":
        if not coupon.get("platform") or sku.get("platform") != coupon.get("platform"):
            return False
        cats = coupon.get("categories")
        if not cats:
            return True
        return isinstance(cats, (list, tuple, set)) and sku.get("category") in cats
    return False


def _satisfies_threshold(coupon: dict, list_price: float) -> bool:
    threshold = coupon.get("threshold") or 0
    try:
        return list_price >= float(threshold)
    except (TypeError, ValueError):
        return list_price >= 0


def _dedupe(coupons: list[dict]) -> list[dict]:
    """同一 rule_id 只计一次，避免脏数据把同一张券叠加多遍。"""
    seen: set[str] = set()
    result: list[dict] = []
    for coupon in coupons:
        if not isinstance(coupon, dict):
            continue
        rid = coupon.get("rule_id")
        key = str(rid) if rid is not None else f"__anon_{len(result)}"
        if key in seen:
            continue
        seen.add(key)
        result.append(coupon)
    return result


def best_final_price(sku: dict, coupons: list[dict]) -> tuple[int, list[dict]]:
    """返回 (理论最低到手价, 使用的券列表)。

    可叠加券整体叠加；互斥券只取单张或单张 + 全部可叠加券，互斥券彼此不组合。
    """
    list_price = _list_price(sku)
    applicable = [
        c for c in _dedupe(coupons)
        if _amount(c) is not None
        and coupon_applies(c, sku)
        and _satisfies_threshold(c, list_price)
    ]
    if not applicable:
        return int(list_price), []

    stackable = [c for c in applicable if c.get("stackable", True)]
    exclusive = [c for c in applicable if not c.get("stackable", True)]

    best_price = list_price
    best_combo: list[dict] = []

    def consider(combo: list[dict]) -> None:
        nonlocal best_price, best_combo
        total = sum(_amount(c) or 0.0 for c in combo)
        price = max(0.0, list_price - total)
        if price < best_price:
            best_price = price
            best_combo = combo

    # 可叠加券：全部叠加（门槛按挂牌价判定，演示简化模型）
    if stackable:
        consider(list(stackable))

    # 互斥券：单张 / 单张 + 全部可叠加券。
    # 历史实现里另有一段 combinations(exclusive) 子集枚举，其中 len(subset)>1
    # 全部 continue，r=1 分支与此处完全重复，属于死代码，已移除。
    for ex in exclusive:
        consider([ex])
        if stackable:
            consider([ex] + list(stackable))

    return int(best_price), best_combo


def coupon_breakdown(sku: dict, coupons: list[dict]) -> list[dict]:
    """到手价瀑布数据。"""
    _, used = best_final_price(sku, coupons)
    return [
        {
            "rule_id": c.get("rule_id"),
            "label": c.get("label"),
            "amount": c.get("amount"),
            "scope": c.get("scope"),
            "condition": c.get("condition"),
        }
        for c in used
    ]
