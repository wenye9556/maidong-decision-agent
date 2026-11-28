"""报告生成：FitReport / DecisionPlan / 黄金答案（确定性模板+证据槽）。

黄金答案覆盖率 100% 由构造保证：每个论断句在生成时必须携带 evidence_ids，
LLM 只允许在此之上润色（且过校验），不允许凭空生成。
"""
from __future__ import annotations

from typing import Any

TIER_TITLES = {
    "best_fit": "最合适",
    "worry_free": "最省心",
    "value": "最省钱",
    "star_alternative": "球星替代",
}


def dim_status(value, green_at, yellow_at, invert=False) -> str:
    if value is None:
        return "unknown"
    v = float(value)
    if invert:
        return "green" if v <= green_at else ("yellow" if v <= yellow_at else "red")
    return "green" if v >= green_at else ("yellow" if v >= yellow_at else "red")


def build_fit_matrix(product: dict, ev: dict, constraints: dict) -> dict:
    pid = product["product_id"]
    sku = ev["best_sku"]
    size_stock = ev["price_quote"]["timing_inputs"]["stock_at_snapshot"]
    shipping = sku.get("shipping_days", 99)
    traction = product.get("dusty_court_traction")
    durability = product.get("outsole_durability")
    stability = product.get("lateral_stability")
    breakin = product.get("breakin_sessions_required", 0)

    tongue_uncertain = (
        constraints.get("brace_required")
        and product.get("ankle_brace_compatible")
        and product.get("instep_pressure_risk") in ("medium", "unknown")
    )

    sizing_status = "unknown" if tongue_uncertain else ("green" if product.get("ankle_brace_compatible") else "red")

    return {
        "traction": {
            "status": dim_status(traction, 7, 5),
            "reason": f"灰尘环境抓地 {traction}/10" if traction else "灰尘抓地数据缺失",
            "evidence_ids": [f"prod:{pid}.dusty_court_traction"],
        },
        "durability": {
            "status": dim_status(durability, 7, 5),
            "reason": f"外底耐磨 {durability}/10" if durability else "耐磨数据缺失",
            "evidence_ids": [f"prod:{pid}.outsole_durability"],
        },
        "stability": {
            "status": {"high": "green", "medium": "yellow", "low": "red"}.get(stability or "", "unknown"),
            "reason": f"侧向稳定性 {stability}" + ("+抗扭结构" if product.get("torsion_support") else "，无抗扭结构"),
            "evidence_ids": [f"prod:{pid}.lateral_stability", f"prod:{pid}.torsion_support"],
        },
        "sizing": {
            "status": sizing_status,
            "reason": (
                "鞋舌系带空间×硬质护踝兼容性缺少多用户验证——不确定"
                if tongue_uncertain
                else ("鞋内空间兼容护踝" if product.get("ankle_brace_compatible") else "鞋内空间与护踝冲突")
            ),
            "evidence_ids": [f"prod:{pid}.ankle_brace_compatible", f"prod:{pid}.instep_pressure_risk"],
        },
        "stock_logistics": {
            "status": dim_status(size_stock, 3, 1) if shipping <= 3 else "red",
            "reason": f"目标尺码快照时记录为 {size_stock} 双；物流 {shipping} 天",
            "evidence_ids": [f"sku:{sku['sku_id']}.stock", f"sku:{sku['sku_id']}.shipping_days"],
        },
        "breakin": {
            "status": "green" if breakin == 0 else ("yellow" if breakin <= 2 else "red"),
            "reason": "零磨合可即战力" if breakin == 0 else f"需 {breakin} 次磨合",
            "evidence_ids": [f"prod:{pid}.breakin_sessions_required"],
        },
    }


def verdict_for(ev: dict, fit_matrix: dict) -> tuple[str, list[str]]:
    if not ev["ranking_eligible"]:
        return "uncertain", ["关键适配数据覆盖率不足 60%，不能进入正式排序"]
    if fit_matrix["sizing"]["status"] == "unknown":
        return "conditional", [fit_matrix["sizing"]["reason"] + "——按快照售后规则完成室内试穿核验"]
    if ev["conditional_only"]:
        return "conditional", ["部分维度数据覆盖有限——按快照售后规则完成室内试穿核验"]
    return "recommended", []


def cost_per_game_note(final_price: int) -> str:
    games = 2 * 4 * 18  # 每周 2 场 × 18 个月 ≈ 150 场
    return f"按每周 2 场穿 18 个月 ≈ 每场 ¥{final_price / games:.1f}"


def uncertainty_actions(product: dict, constraints: dict) -> list[str]:
    actions = []
    if constraints.get("brace_required"):
        actions.append("周三到货当晚：带硬质护踝+比赛厚袜，室内地毯试穿 15 分钟（走动+侧向滑步模拟）")
        actions.append("若鞋舌压迫或顶脚：周四上午申请退换，备选方案次日达仍赶得上周六")
    else:
        actions.append("到货后室内试穿确认尺码与包裹，再决定外场实战")
    return actions


def summarize_reviews(reviews: list[dict]) -> dict:
    """将三源数据整理为可审计摘要；官方内容仅作主张，不参与质量背书。"""
    bloggers = [r for r in reviews if r.get("source") == "blogger"]
    users = [r for r in reviews if r.get("source") == "user"]
    positive: list[str] = []
    negative: list[str] = []
    for review in reviews:
        positive.extend(t.get("tag") for t in review.get("positive_tags", []) if t.get("tag"))
        negative.extend(t.get("tag") for t in review.get("negative_tags", []) if t.get("tag"))

    conflicts: list[str] = []
    official_text = " ".join(r.get("text", "") for r in reviews if r.get("source") == "official")
    user_text = " ".join(r.get("text", "") for r in users)
    if "透气" in official_text and "闷" in user_text:
        conflicts.append("官方快照主张「透气升级」 vs 模拟网友聚合样本「连续实战后闷脚」")
    sponsored_text = " ".join(r.get("text", "") for r in bloggers if r.get("sponsored"))
    independent_text = " ".join(r.get("text", "") for r in bloggers if not r.get("sponsored"))
    if "耐磨" in sponsored_text and any(word in independent_text + user_text for word in ("纹路变浅", "耐磨差", "不耐磨")):
        conflicts.append("模拟赞助测评的耐磨主张 vs 模拟独立测评/网友样本的磨损观察")
    return {
        "blogger_count": len(bloggers),
        "user_count": len(users),
        "conflict_pairs": conflicts,
        "top_positive_themes": list(dict.fromkeys(positive))[:4],
        "top_negative_themes": list(dict.fromkeys(negative))[:4],
        "method_note": "评价均为标注模拟聚合摘要；官方快照只作为待验证主张，不作为质量证据",
    }


def build_claims(ev: dict, product: dict, constraints: dict) -> list[dict]:
    pid = product["product_id"]
    sku = ev["best_sku"]
    pq = ev["price_quote"]
    claims = []

    price_prefix = "条件到手" if pq.get("is_conditional") else "到手"
    if pq["coupon_breakdown"]:
        coupon_txt = "+".join(f"{c['label']} {c['amount']}" for c in pq["coupon_breakdown"])
        price_stmt = f"挂牌 ¥{pq['list_price']}，叠加{coupon_txt}后{price_prefix} ¥{pq['final_price']}（{pq['timing_inputs']['price_position']}）"
    else:
        price_stmt = f"{price_prefix} ¥{pq['final_price']}（{pq['timing_inputs']['price_position']}）"
    claims.append({
        "statement": price_stmt,
        "evidence_ids": [f"sku:{sku['sku_id']}.final_price", "rule:coupon_math"],
        "polarity": "positive",
        "claim_type": "price",
    })

    claims.append({
        "statement": f"{sku.get('shipping_days')} 天到货，赛前留 {pq['timing_inputs']['arrival_buffer_days']} 天缓冲（含磨合）",
        "evidence_ids": [f"sku:{sku['sku_id']}.shipping_days"],
        "polarity": "positive" if pq["timing_inputs"]["arrival_buffer_days"] >= 2 else "neutral",
        "claim_type": "logistics",
    })

    stock = pq["timing_inputs"]["stock_at_snapshot"]
    claims.append({
        "statement": f"目标尺码快照时记录为 {stock} 双——库存只改变等待风险",
        "evidence_ids": [f"sku:{sku['sku_id']}.stock"],
        "polarity": "neutral",
        "claim_type": "stock",
    })

    claims.append({
        "statement": f"灰尘抓地 {product.get('dusty_court_traction')}/10、外底耐磨 {product.get('outsole_durability')}/10、侧向稳定 {product.get('lateral_stability')}",
        "evidence_ids": [
            f"prod:{pid}.dusty_court_traction",
            f"prod:{pid}.outsole_durability",
            f"prod:{pid}.lateral_stability",
        ],
        "polarity": "positive",
        "claim_type": "performance",
    })

    if ev.get("review_summary") and ev["review_summary"].get("conflict_pairs"):
        claims.append({
            "statement": f"三源存在冲突：{ev['review_summary']['conflict_pairs'][0]}——结论站无赞助实测一侧",
            "evidence_ids": [f"rev:{pid}.conflict"],
            "polarity": "uncertain",
            "claim_type": "review",
        })

    return claims


def build_plan(ev: dict, tier: str, product: dict, constraints: dict) -> dict:
    fit_matrix = build_fit_matrix(product, ev, constraints)
    verdict, vreasons = verdict_for(ev, fit_matrix)

    title = TIER_TITLES.get(tier, tier)
    if verdict == "conditional":
        title = f"{title}·有条件推荐"

    return {
        "tier_tag": tier,
        "title": title,
        "product_id": product["product_id"],
        "sku_id": ev["best_sku"]["sku_id"],
        "product_name": f"{product['brand']} {product['model']}",
        "colorway": ev["best_sku"].get("colorway"),
        "colorway_hex": ev["best_sku"].get("colorway_hex"),
        "platform": ev["best_sku"].get("platform"),
        "fit_report": {
            "product_id": product["product_id"],
            "base_score": ev["base_score"],
            "preference_bonus": ev["preference_bonus"],
            "ranking_score": ev["ranking_score"],
            "dimensions": fit_matrix,
            "coverage": ev["coverage"],
            "verdict": verdict,
            "verdict_reasons": vreasons,
            "category_scores": {k: v for k, v in (ev.get("category_scores") or {}).items() if v is not None},
            "review_summary": ev.get("review_summary"),
            "evidence_ids": [eid for dim in fit_matrix.values() for eid in dim["evidence_ids"]],
        },
        "price_quote": ev["price_quote"],
        "claims": build_claims(ev, product, constraints),
        "cost_per_game_note": cost_per_game_note(ev["price_quote"]["final_price"]),
        "uncertainty_actions": uncertainty_actions(product, constraints) if verdict == "conditional" else [],
    }


def build_notable_rejection(ev: dict, product: dict, headline: str) -> dict:
    return {
        "product_id": product["product_id"],
        "product_name": f"{product['brand']} {product['model']}",
        "headline": headline,
        "rejection_reasons": [
            {"reason": r["reason"], "evidence_ids": r["evidence_ids"], "gate": r["gate"]}
            for r in ev["rejection_reasons"]
        ],
        "failed_gate": ev["first_failed_gate"],
        "preference_bonus_shown": ev.get("preference_bonus") or None,
        "score_shown": ev.get("ranking_score"),
        "price_note": ev.get("best_final"),
    }
