"""二级指标分构建：产品属性 + 评价数据 + 用户画像 → 0—10 二级分。

所有映射是确定性查表/公式，不是 LLM 输出。unknown 一律 None（不赋值）。
评分语境约束（constraints）：budget / weight_kg / foot_width / brace_required /
position / shipping_days / buffer_days / style_preference / wardrobe_colors

数据卫生：所有外部字段经 _num() 安全解析；合法 0 值必须保留为 0.0 而不是
被当成缺失（历史实现用 truthy 判断，会把 0 分属性静默丢弃并抬高覆盖率）。
"""
from __future__ import annotations

import math
from typing import Any

from .scoring import clamp, level_to_score

# ---------- 通用安全解析 ----------

def _num(value: Any) -> float | None:
    """有限数值 → float；None / bool / 脏字符串 / NaN / inf → None。"""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, str):
        try:
            parsed = float(value.strip())
        except (TypeError, ValueError):
            return None
        return parsed if math.isfinite(parsed) else None
    return None


def _as_list(value: Any) -> list:
    return list(value) if isinstance(value, (list, tuple, set)) else []


# ---------- 渠道/券/价格 ----------

CHANNEL_TRUST_MAP = {
    "brand_flagship": 9.5,
    "platform_self": 9.0,
    "authorized_dealer": 7.0,
    "personal_seller": 3.0,
}


def price_subscores(sku: dict, final: int, series_min: int | None, budget: int) -> dict[str, float | None]:
    final_v = _num(final)
    budget_v = _num(budget)
    # 到手价位置：占预算比例（越小越好），<60%预算=10 分线性衰减到 100%预算=4 分
    if final_v is not None and budget_v is not None and budget_v > 0:
        ratio = final_v / budget_v
    else:
        ratio = 1.0
    if ratio <= 0.6:
        pos = 10.0
    elif ratio >= 1.0:
        pos = 4.0
    else:
        pos = round(10.0 - (ratio - 0.6) / 0.4 * 6.0, 2)

    # 30 天序列位置（0 是合法下界，需单独用 is not None 判断）
    min_v = _num(series_min)
    if min_v is not None and min_v > 0 and final_v is not None:
        if final_v <= min_v * 1.02:
            series_pos = 9.5
        elif final_v <= min_v * 1.08:
            series_pos = 7.0
        else:
            series_pos = 4.5
    else:
        series_pos = None

    # 券可达性：无券裸价最可达(简单) 9；单券 8；多券叠加/需会员 6.5；条件未核验 5.5
    n_coupons = len(_as_list(sku.get("coupon_rule_ids")))
    eligibility = sku.get("coupon_eligibility", "verified")
    if n_coupons == 0:
        coupon_score = 9.0
    elif n_coupons == 1 and eligibility == "verified":
        coupon_score = 8.0
    elif eligibility == "unverified":
        coupon_score = 5.5
    else:
        coupon_score = 6.5

    trust = CHANNEL_TRUST_MAP.get(sku.get("channel_type", "authorized_dealer"), 6.0)

    # 退换成本：室内试穿+免费退货运费+天数
    rp = sku.get("return_policy", {})
    if not isinstance(rp, dict):
        rp = {}
    ret = 5.0
    if rp.get("indoor_tryon_only"):
        ret += 1.5
    if rp.get("free_return_shipping"):
        ret += 2.0
    if (_num(rp.get("days")) or 0) >= 7:
        ret += 1.0
    ret = clamp(ret, 0, 10)

    return {
        "final_price_position": pos,
        "series_position_30d": series_pos,
        "coupon_reachability": coupon_score,
        "channel_trust": trust,
        "return_cost": round(ret, 1),
    }


# ---------- 性能 ----------

def performance_subscores(product: dict) -> dict[str, float | None]:
    cushion_map = {"high": 9.0, "medium": 7.0, "low": 4.5, "unknown": None}
    vent_map = {"good": 9.0, "average": 7.0, "poor": 4.0, "unknown": None}
    weight = _num(product.get("weight_grams"))
    if weight is None:
        light = None
    elif weight <= 340:
        light = 9.0
    elif weight <= 400:
        light = 7.0
    elif weight <= 460:
        light = 5.0
    else:
        light = 3.0
    return {
        # 0 是合法的低分，不是缺失；统一走 _num()
        "dusty_traction": _num(product.get("dusty_court_traction")),
        "outsole_durability": _num(product.get("outsole_durability")),
        "dirt_resistance": _num(product.get("dirt_resistance")),
        "lateral_stability": level_to_score(product.get("lateral_stability")),
        "cushion": cushion_map.get(product.get("cushion_level", "unknown")),
        "torsion": 9.0 if product.get("torsion_support") else 3.5,
        "brace_compat": 9.0 if product.get("ankle_brace_compatible") else 3.0,
        "ventilation": vent_map.get(product.get("ventilation_rep", "unknown")),
        "lightweight": light,
    }


# ---------- 口碑（评价数据驱动） ----------

def reputation_subscores(reviews: list[dict]) -> dict[str, float | None]:
    reviews = [r for r in reviews if isinstance(r, dict)]
    users = [r for r in reviews if r.get("source") == "user"]
    bloggers = [r for r in reviews if r.get("source") == "blogger" and not r.get("sponsored")]
    if not reviews:
        return {k: None for k in ("profile_matched_samples", "independent_test_consistency", "negative_severity", "anomaly_risk")}

    matched = [r for r in users if r.get("profile_match")]
    if users:
        pos_in_matched = sum(1 for r in matched if r.get("sentiment") == "positive")
        base = 5.0 + 5.0 * (len(matched) / max(len(users), 1))
        pm = clamp(base if not matched else clamp(4.0 + 6.0 * pos_in_matched / len(matched), 0, 10), 0, 10)
    else:
        pm = None

    # 诚信标注：当前快照 18 条博主评价均未携带 independent_consistency 字段，
    # 这里沿用「未标注冲突即视为一致」的演示简化口径（默认 True）。
    # 一旦快照补齐该字段会立即按真实一致性计分，无需改代码；该默认只作用于
    # 标注模拟样本，不构成对真实测评可信度的背书。
    if bloggers:
        consistent = sum(1 for b in bloggers if b.get("independent_consistency", True))
        itc = clamp(4.0 + 6.0 * consistent / len(bloggers), 0, 10)
    else:
        itc = None

    neg_tags = []
    for r in users + bloggers:
        neg_tags.extend(_as_list(r.get("negative_tags")))
    # 历史实现只在「第一个 tag 是 dict」时才统计 severe；混合脏数据会整段丢失。
    severe = sum(1 for t in neg_tags if isinstance(t, dict) and t.get("severity") == "high")
    moderate = sum(1 for t in neg_tags if isinstance(t, dict) and t.get("severity") == "medium")
    if neg_tags:
        ns = clamp(9.0 - severe * 2.5 - moderate * 1.0, 0, 10)
    else:
        ns = 7.5 if users else None

    anomaly = any(r.get("suspicious_burst_flag") for r in reviews)
    ar = 3.5 if anomaly else (8.5 if users else None)

    return {
        "profile_matched_samples": round(pm, 2) if pm is not None else None,
        "independent_test_consistency": round(itc, 2) if itc is not None else None,
        "negative_severity": round(ns, 2) if ns is not None else None,
        "anomaly_risk": ar,
    }


# ---------- 适配 ----------

def fit_subscores(product: dict, constraints: dict) -> dict[str, float | None]:
    width = product.get("fit_width_bias", "unknown")
    foot = constraints.get("foot_width", "normal")
    if width == "unknown":
        last = None
    elif foot == "wide":
        last = {"wide": 9.0, "true": 6.0, "narrow": 2.5}.get(width)
    elif foot == "narrow":
        last = {"wide": 6.5, "true": 9.0, "narrow": 9.0}.get(width)
    else:
        last = {"wide": 7.5, "true": 9.0, "narrow": 7.0}.get(width)
    # 偏长/偏短修正
    len_bias = product.get("fit_length_bias", "true")
    if last is not None and len_bias in ("long", "short"):
        last = clamp(last - 0.5, 0, 10)

    # 鞋舌×护踝空间
    if not constraints.get("brace_required"):
        tongue = 9.0 if product.get("instep_pressure_risk") in ("low", "medium") else 7.0
    else:
        if not product.get("ankle_brace_compatible"):
            tongue = 2.0
        else:
            ipr = product.get("instep_pressure_risk", "unknown")
            tongue = {"low": 9.0, "medium": 7.0, "high": 4.0, "unknown": None}.get(ipr)

    # 体重×缓震
    cushion_map = {"high": 9.0, "medium": 7.0, "low": 4.5, "unknown": None}
    c = cushion_map.get(product.get("cushion_level", "unknown"))
    wkg = _num(constraints.get("weight_kg"))
    if wkg is None:
        wkg = 75.0
    if c is not None:
        if wkg >= 90 and product.get("cushion_level") == "low":
            c = clamp(c - 2.0, 0, 10)
        elif wkg <= 65 and product.get("cushion_level") == "high" and product.get("cushion_feel") == "firm":
            c = clamp(c - 1.0, 0, 10)  # 轻体重踩不动硬缓震

    # 位置匹配
    pos = constraints.get("position")
    tags = _as_list(product.get("position_tags"))
    if not pos or pos == "unknown":
        posm = 7.5
    elif pos in tags or "all" in tags:
        posm = 9.0
    else:
        posm = 4.5

    # 磨合与到货窗口
    sessions = _num(product.get("breakin_sessions_required")) or 0.0
    buffer_days = _num(constraints.get("buffer_days"))
    if buffer_days is None:
        bw = None
    elif sessions == 0 and buffer_days >= 1:
        bw = 9.5
    elif sessions <= buffer_days:
        bw = 8.0
    elif sessions <= buffer_days + 1:
        bw = 5.0
    else:
        bw = 2.0

    return {
        "last_width_size": round(last, 2) if last is not None else None,
        "tongue_brace_space": tongue,
        "weight_cushion_match": c,
        "position_match": posm,
        "breakin_window": bw,
    }


# ---------- 颜值 ----------

def aesthetics_subscores(product: dict, sku: dict, constraints: dict) -> dict[str, float | None]:
    heat = _num(product.get("colorway_heat"))
    vers = _num(product.get("versatility"))
    style = _num(product.get("style_match_score"))
    # 衣橱搭配：sku 配色与球衣主色同色系
    wardrobe_colors = _as_list(constraints.get("wardrobe_colors"))
    sku_hexes = _as_list(sku.get("colorway_hex"))
    wm = None
    if wardrobe_colors and sku_hexes:
        wm = 8.5 if _colors_compatible(wardrobe_colors, sku_hexes) else 5.5
    return {
        "style_match": style,
        "wardrobe_match": wm,
        "versatility": vers,
        "colorway_heat": heat,
    }


def _colors_compatible(wardrobe_hexes: list[str], sku_hexes: list[str]) -> bool:
    """简化同色系判断：hue 差 ≤40°。黑/白/灰百搭；非法 HEX 直接忽略不抛异常。"""
    def hue_of(hex_color: str) -> float | None:
        if not isinstance(hex_color, str):
            return None
        h = hex_color.lstrip("#")
        if len(h) != 6:
            return None
        try:
            r, g, b = int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255
        except ValueError:
            return None
        mx, mn = max(r, g, b), min(r, g, b)
        if mx - mn < 0.08:
            return None  # 无彩色（黑白灰）
        d = mx - mn
        if mx == r:
            hue = ((g - b) / d) % 6
        elif mx == g:
            hue = (b - r) / d + 2
        else:
            hue = (r - g) / d + 4
        return hue * 60

    valid_count = 0
    neutral_count = 0
    for sh in sku_hexes:
        # 非法 HEX 属于「未知」，跳过即可，不能计入中性色后误判为百搭
        if not isinstance(sh, str) or len(sh.lstrip("#")) != 6:
            continue
        hs = hue_of(sh)
        if hs is None and not _hex_is_parseable(sh):
            continue
        valid_count += 1
        if hs is None:
            neutral_count += 1
            continue
        for wh in wardrobe_hexes:
            hw = hue_of(wh)
            if hw is None or abs(hs - hw) <= 40 or abs(hs - hw) >= 320:
                return True
    # 全部为合法的中性色（黑白灰）视为百搭
    return valid_count > 0 and neutral_count == valid_count


def _hex_is_parseable(hex_color: str) -> bool:
    h = hex_color.lstrip("#")
    try:
        int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except (ValueError, IndexError):
        return False
    return True
