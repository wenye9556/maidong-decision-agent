"""编排器：六步闭环的确定性状态机。

intake → constraint_build → wardrobe_match → candidate_filter → compare → authorization
LLM 只在 intake（抽取）与解释层出现；其余全部确定性。
所有输出事件过 sanitizer 后进入 SSE 管道。
"""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Callable

from .config import (
    DEMO_TODAY,
    GAME_DAY,
    SIZE_NORMAL_EU,
    SIZE_SNUG_LAST_EU,
)
from .coupons import best_final_price
from .gates import evaluate_gates, funnel_counts, needed_size, size_key
from .pricing import evaluate_price
from .repository import Repository
from .sanitizer import sanitize_text
from .scoring import aggregate_category, compute_scores, resolve_weights
from .subscores import (
    aesthetics_subscores,
    fit_subscores,
    performance_subscores,
    price_subscores,
    reputation_subscores,
)
from .wardrobe import evaluate_wardrobe


def decide_size_constraints(profile: dict, product: dict | None = None) -> dict:
    sizing = profile.get("sizing", {})
    return {
        "base_size": float(sizing.get("normal_eu", SIZE_NORMAL_EU)),
        "snug_size": float(sizing.get("snug_last_eu", SIZE_SNUG_LAST_EU)),
    }


def days_to_game() -> int:
    return (GAME_DAY - DEMO_TODAY).days


class DecisionContext:
    """单条决策的运行时上下文 + 事件 journal。"""

    def __init__(self, decision_id: str, mode: str):
        self.decision_id = decision_id
        self.mode = mode  # replay | local_recompute | live_llm
        self.seq = 0
        self.events: list[dict] = []
        self.evidence_registry: dict[str, dict] = {}

    def register_evidence(self, evidence_id: str, record: dict) -> None:
        self.evidence_registry[evidence_id] = {"evidence_id": evidence_id, **record}

    def emit(self, event_type: str, stage_label: str, summary: str, payload: dict) -> dict:
        clean_summary, _ = sanitize_text(summary)
        self.seq += 1
        event = {
            "seq_id": self.seq,
            "decision_id": self.decision_id,
            "event_type": event_type,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "stage_label": stage_label,
            "summary_text": clean_summary,
            "payload": payload,
            "mode": self.mode,
        }
        self.events.append(event)
        return event


def run_pipeline(
    repo: Repository,
    ctx: DecisionContext,
    user_input: str,
    requirement_profile: dict,
    constraints: dict,
    emit: bool = True,
) -> dict[str, Any]:
    """主流水线。返回结果字典（同时事件已入 ctx.journal）。

    constraints 运行域：
      budget, base_size, snug_size, brace_required, weight_kg, foot_width,
      position, wardrobe_colors, shipping_days_max
    """
    out: dict[str, Any] = {}

    def send(etype: str, stage: str, summary: str, payload: dict) -> None:
        if emit:
            ctx.emit(etype, stage, summary, payload)

    # ---- Step 0: 衣橱比对（缺口三态）----
    wardrobe_result = evaluate_wardrobe(repo.wardrobe)
    out["wardrobe"] = wardrobe_result
    send(
        "wardrobe_matched",
        "gap",
        wardrobe_result["summary"],
        {"gap": wardrobe_result},
    )
    if wardrobe_result["status"] in ("no_purchase_needed",):
        out["terminal"] = "no_purchase_needed"
        send(
            "state_change",
            "gap",
            "终态：不建议买——现有装备足以覆盖场景",
            {"terminal": "no_purchase_needed"},
        )
        return out

    # ---- Step 1: 全矩阵五闸 ----
    coupons = repo.coupons
    evaluations = []
    for product in repo.products:
        sku_candidates = repo.skus_for_product(product["product_id"])
        ev = evaluate_gates(product, sku_candidates, coupons, constraints)
        evaluations.append(ev)

    counts = funnel_counts(evaluations)
    out["funnel_counts"] = counts

    # 逐闸事件（顺序视图的计数 + 焦点拒绝）
    gate_labels = {
        "G1": "场地/场景",
        "G2": "尺码/库存/物流",
        "G3": "预算硬闸",
        "G4": "稳定/护踝/耐磨收敛",
    }
    for idx, gate in enumerate(("G1", "G2", "G3", "G4"), start=1):
        failed_here = [
            e for e in evaluations
            if e["first_failed_gate"] == gate
        ]
        send(
            "candidate_filter",
            "which",
            f"{gate} {gate_labels[gate]}：{counts[idx-1]} → {counts[idx]}",
            {
                "gate": gate,
                "label": gate_labels[gate],
                "before": counts[idx - 1],
                "after": counts[idx],
                "eliminated": [
                    {
                        "product_id": e["product_id"],
                        "reasons": [r["reason"] for r in e["rejection_reasons"] if r["gate"] == gate],
                    }
                    for e in failed_here
                ],
            },
        )

    # ---- Step 2: 合格者评分 ----
    weights = resolve_weights(requirement_profile)
    out["weights"] = weights
    passed = [e for e in evaluations if e["passed_all_gates"]]
    scored = []
    for ev in passed:
        product = repo.product_by_id(ev["product_id"])
        sku = ev["best_sku"]
        final = ev["best_final"]
        reviews = repo.reviews_for_product(product["product_id"])
        series = repo.price_series_for_sku(sku["sku_id"])
        series_min = min((p["final_price"] for p in series), default=None)
        series_provenance = repo.price_history.get("series_provenance", {}).get(
            sku["sku_id"], "synthetic_series"
        )

        sizing_constraints = {
            **constraints,
            "buffer_days": days_to_game() - (sku.get("shipping_days", 99) + product.get("breakin_sessions_required", 0)),
        }
        sub_all: dict[str, dict[str, float | None]] = {
            "price": price_subscores(sku, final, series_min, constraints["budget"]),
            "performance": performance_subscores(product),
            "aesthetics": aesthetics_subscores(product, sku, constraints),
            "reputation": reputation_subscores(reviews),
            "fit": fit_subscores(product, sizing_constraints),
        }
        cat_scores: dict[str, float | None] = {}
        coverage: dict[str, float] = {}
        for cat, subs in sub_all.items():
            s, cov = aggregate_category(subs, cat)
            cat_scores[cat] = s
            coverage[cat] = cov

        affinity = star_affinity(product, constraints)
        agg = compute_scores(cat_scores, coverage, weights, affinity)

        price_quote = evaluate_price(
            sku, coupons, series, series_provenance,
            days_to_game(), product.get("breakin_sessions_required", 0),
            sku.get("stock_by_size", {}).get(size_key(needed_size(product, constraints["base_size"], constraints["snug_size"])), 0),
        )

        ev.update(
            {
                "subscores": sub_all,
                "category_scores": cat_scores,
                "coverage": coverage,
                "base_score": agg["base_score"],
                "preference_bonus": agg["preference_bonus"],
                "ranking_score": agg["ranking_score"],
                "ranking_eligible": agg["ranking_eligible"],
                "conditional_only": agg["conditional_only"],
                "price_quote": price_quote,
                "product": product,
                "reviews_count": len(reviews),
            }
        )
        scored.append(ev)

    scored.sort(key=lambda e: (e["ranking_eligible"], e["ranking_score"] or 0), reverse=True)
    out["scored"] = scored

    send(
        "score_computed",
        "which",
        f"{len(scored)} 双通过全部硬闸，两级评分卡排序完成",
        {
            "weights": weights,
            "top": [
                {
                    "product_id": e["product_id"],
                    "base_score": e["base_score"],
                    "preference_bonus": e["preference_bonus"],
                    "ranking_score": e["ranking_score"],
                }
                for e in scored[:3]
            ],
        },
    )

    out["evaluations"] = evaluations
    return out


def star_affinity(product: dict, constraints: dict) -> float:
    """球星偏好强度 0—1：签名线命中用户偏好球星。"""
    pref = (constraints.get("star_player") or "").lower()
    line = (product.get("signature_line") or "").lower()
    if not pref or not line:
        return 0.0
    if pref in line or line in pref:
        return float(constraints.get("star_affinity_strength", 0.8))
    return 0.0


def decision_hash(user_input: str, constraints: dict) -> str:
    blob = json.dumps({"input": user_input, "constraints": constraints}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]
