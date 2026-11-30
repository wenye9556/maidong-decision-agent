"""EvidenceRecord 解析器：把稳定 evidence_id 还原为可核验的来源、原值与计算过程。"""
from __future__ import annotations

from typing import Any

from .config import DEMO_TODAY, SNAPSHOT_CAPTURED_AT
from .reporting import summarize_reviews
from .repository import Repository

FIELD_LABELS = {
    "court_type": "适用场地",
    "dusty_court_traction": "灰尘场地抓地评分",
    "outsole_durability": "外底耐磨评分",
    "lateral_stability": "侧向稳定评级",
    "torsion_support": "抗扭结构",
    "ankle_brace_compatible": "护踝结构兼容研判",
    "instep_pressure_risk": "鞋舌/脚背压迫风险",
    "breakin_sessions_required": "建议磨合次数",
    "cushion_level": "缓震等级",
    "ventilation_rep": "透气表现",
    "fit_width_bias": "鞋楦宽窄",
    "fit_length_bias": "鞋楦长短",
    "weight_grams": "单只鞋重",
    "final_price": "快照条件到手价",
    "shipping_days": "快照物流天数",
    "list_price": "快照挂牌价",
    "shipping_fee": "快照运费",
    "coupon_eligibility": "券资格核验状态",
    "price_conditions": "到手价条件",
    "platform": "渠道平台",
    "channel_type": "渠道类型",
    "colorway": "配色",
}

# 明确白名单：即使快照未来新增字段，也不会通过 evidence 端点意外披露。
PRODUCT_EVIDENCE_FIELDS = set(FIELD_LABELS) | {
    "product_id", "brand", "model", "narrative_role", "signature_line",
    "cushion_setup", "real_review_themes", "durability_risks",
}
SKU_EVIDENCE_FIELDS = {
    "final_price", "list_price", "shipping_days", "shipping_fee",
    "coupon_eligibility", "price_conditions", "captured_at",
    "platform", "channel_type", "colorway", "region", "provenance",
}

RULES = {
    "rule:budget_gate": ("预算硬闸", "最优合规 SKU 的全部适用券后价 ≤ 用户预算硬上限"),
    "rule:coupon_math": ("券后价计算", "仅叠加数据集中标记为可叠加且达到门槛的券；资格未核验时标为条件到手价"),
    "rule:buy_wait": ("买/等判断", "综合序列价格位置与赛前缓冲；没有额外降价证据时不预测 WAIT"),
}


def _record(
    evidence_id: str,
    provenance: str,
    summary: str,
    captured_at: str,
    raw_value: Any = None,
    raw_excerpt: str | None = None,
    source_url: str | None = None,
    computation: str | None = None,
    sensitive: bool = False,
) -> dict:
    return {
        "evidence_id": evidence_id,
        "provenance": provenance,
        "summary": summary,
        "raw_value": raw_value,
        "raw_excerpt": raw_excerpt,
        "source_url": source_url,
        "captured_or_computed_at": captured_at,
        "computation": computation,
        "sensitive": sensitive,
    }


def _first_url(value: Any) -> str | None:
    if isinstance(value, list):
        return next((item for item in value if isinstance(item, str) and item), None)
    return value if isinstance(value, str) and value else None


def resolve_evidence(repo: Repository, evidence_id: str) -> dict:
    if evidence_id in RULES:
        summary, computation = RULES[evidence_id]
        return _record(evidence_id, "derived_rule", summary, str(DEMO_TODAY), computation=computation)

    prefix, sep, body = evidence_id.partition(":")
    if not sep:
        raise ValueError("invalid evidence id")

    captured_at = repo.products_meta.get("captured_at", SNAPSHOT_CAPTURED_AT)

    if prefix == "prod":
        product_id, _, field = body.partition(".")
        product = repo.product_by_id(product_id)
        if not product:
            raise ValueError("unknown product evidence")

        # 无在售 SKU 等场景会引用商品级快照；不能因为缺少字段名就断链。
        if not field:
            sku_count = sum(1 for sku in repo.skus if sku.get("product_id") == product_id)
            return _record(
                evidence_id,
                "manual_snapshot",
                f"{product['brand']} {product['model']} · 商品级快照摘要",
                captured_at,
                raw_value={
                    "product_id": product_id,
                    "brand": product["brand"],
                    "model": product["model"],
                    "court_type": product.get("court_type"),
                    "sku_count": sku_count,
                },
                raw_excerpt="商品级快照摘要；无在售 SKU 时仍可核验商品档案与快照范围",
                source_url=_first_url(product.get("snapshot_urls")),
            )

        if field not in PRODUCT_EVIDENCE_FIELDS:
            raise ValueError("unknown product evidence field")
        value = product.get(field)
        provenance = product.get("attribute_provenance", {}).get(field, "expert_assessment")
        return _record(
            evidence_id,
            provenance,
            f"{product['brand']} {product['model']} · {FIELD_LABELS.get(field, field)}",
            captured_at,
            raw_value=value,
            raw_excerpt="人工研判值，依据为快照期资料与评价主题；不是官方实测分数" if provenance == "expert_assessment" else "官方/人工页面快照字段",
            source_url=_first_url(product.get("snapshot_urls")),
        )

    if prefix == "sku":
        sku_id, _, field = body.partition(".")
        sku = next((s for s in repo.skus if s.get("sku_id") == sku_id), None)
        if not sku or not field:
            raise ValueError("unknown sku evidence")
        if field.startswith("stock"):
            parts = field.split(".")
            size = parts[-1] if len(parts) > 1 else None
            value = sku.get("stock_by_size", {}).get(size) if size and size != "stock" else sku.get("stock_by_size")
            summary = f"SKU {sku_id} · 目标尺码快照库存"
        elif field in SKU_EVIDENCE_FIELDS:
            value = sku.get(field)
            summary = f"SKU {sku_id} · {FIELD_LABELS.get(field, field)}"
        else:
            raise ValueError("unknown sku evidence field")
        return _record(
            evidence_id,
            sku.get("provenance", "manual_snapshot"),
            summary,
            sku.get("captured_at", SNAPSHOT_CAPTURED_AT),
            raw_value=value,
            raw_excerpt=sku.get("price_conditions") or "人工核对快照；以平台实时页面为准",
            source_url=_first_url(sku.get("source_url")),
        )

    if prefix == "rev":
        product_id, _, _field = body.partition(".")
        reviews = repo.reviews_for_product(product_id)
        if not reviews:
            raise ValueError("unknown review evidence")
        summary = summarize_reviews(reviews)
        return _record(
            evidence_id,
            "synthetic_review",
            f"商品 {product_id} · 三源评价聚合",
            captured_at,
            raw_value={"blogger_count": summary["blogger_count"], "user_count": summary["user_count"]},
            raw_excerpt="；".join(summary["conflict_pairs"]) or summary["method_note"],
            computation="官方主张与模拟评价分层；不冒充真实用户原话",
        )

    if prefix == "ward":
        for item in repo.wardrobe:
            item_id = item.get("item_id")
            if item_id and (body == item_id or body.startswith(f"{item_id}.")):
                return _record(
                    evidence_id,
                    "user_input",
                    f"衣橱物品 · {item.get('name', item_id)}",
                    captured_at,
                    raw_value={
                        "tread_pct": item.get("outsole_tread_remaining_pct"),
                        "wearing_feel": item.get("wearing_feel"),
                    },
                    raw_excerpt="示例衣橱输入，可在管理中心修改",
                )
        if body == "inventory.empty_shoes":
            return _record(evidence_id, "user_input", "衣橱中没有实战篮球鞋", captured_at, raw_value=True)
        raise ValueError("unknown wardrobe evidence")

    if prefix in ("user", "price", "eval"):
        return _record(
            evidence_id,
            "user_input" if prefix == "user" else "derived_rule",
            "用户输入/规则计算证据",
            str(DEMO_TODAY),
            raw_excerpt="由本地会话输入或确定性规则生成",
            sensitive=prefix == "user",
        )
    raise ValueError("unknown evidence namespace")
