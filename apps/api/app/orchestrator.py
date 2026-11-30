"""编排器：六步闭环的确定性状态机。

intake → constraint_build → wardrobe_match → candidate_filter → compare → authorization
LLM 只在 intake（抽取）与解释层出现；其余全部确定性。
所有输出事件（summary 与 payload）统一经 sanitize_event 后进入 SSE 管道。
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
from .reporting import summarize_reviews
from .sanitizer import sanitize_event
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


def build_constraint_cards(profile: dict, constraints: dict) -> list[dict]:
    """由本次实际画像生成 UI 约束卡，避免自由输入与展示卡片脱节。"""
    fields = profile.get("fields", {})
    scene_value = (fields.get("scene_intensity") or {}).get("value")
    scene_labels = {"casual": "随便玩玩", "regular": "常规训练", "amateur_match": "业余联赛", "league": "联赛"}
    body = (fields.get("body_condition") or {}).get("value") or []
    stars = constraints.get("star_preferences") or []
    star_text = "、".join(str(s.get("player")) for s in stars) if stars else "无"
    court_labels = {"outdoor_concrete": "室外水泥地", "outdoor_plastic": "室外塑胶", "indoor": "室内场地"}

    def card(card_id: str, field: str, label: str, value, confidence: float, kind: str, quote: str | None = None, sensitive: bool = False) -> dict:
        return {
            "id": card_id,
            "field": field,
            "label": label,
            "value": value,
            "confidence": confidence,
            "source": "user_dialog" if quote else "profile",
            "evidence_quote": quote,
            "constraint_type": kind,
            "sensitive": sensitive,
            "updated_at": f"{DEMO_TODAY} 10:02",
        }

    position_labels = {"guard": "后卫/突破", "wing": "锋线", "big": "内线", "unknown": "未声明"}
    pos_value = constraints.get("position") or "unknown"
    size_val = constraints.get("base_size")
    size_txt = f"{size_val:g} 码" if isinstance(size_val, (int, float)) else "未声明"
    court_txt = court_labels.get(constraints.get("court"), "默认水泥地·可改")

    return [
        card("c-01", "court", "场地", court_txt, 0.98 if constraints.get("court") else 0.4, "hard_gate", "场地"),
        card("c-02", "scene", "场景", scene_labels.get(scene_value, "常规训练"), 0.9 if scene_value else 0.45, "context"),
        card("c-03", "budget", "预算硬上限", f"¥{constraints['budget']}", 0.99, "hard_gate", "预算"),
        card("c-04", "deadline", "时效", f"物流≤{constraints.get('shipping_days_max', 3)}天", 0.9, "context", "比赛"),
        card("c-05", "ankle_injury", "脚踝历史", "既往旧伤" if "ankle_injury" in body else "未声明", 0.85 if "ankle_injury" in body else 0.4, "weight_shift", "踝" if "ankle_injury" in body else None, True),
        card("c-06", "brace_required", "护踝", "比赛必戴" if constraints.get("brace_required") else "非强制", 0.9, "hard_gate", "护踝"),
        card("c-07", "star_preferences", "球星偏好", star_text, 0.8, "preference_bonus", None),
        card("c-08", "base_size", "尺码", size_txt, 0.95, "hard_gate", "码"),
        card("c-09", "position", "打法", position_labels.get(pos_value, "未声明"), 0.85 if pos_value != "unknown" else 0.4, "context", "突破" if pos_value == "guard" else None),
    ]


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
        self.seq += 1
        event = {
            "seq_id": self.seq,
            "decision_id": self.decision_id,
            "event_type": event_type,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "stage_label": stage_label,
            "summary_text": summary,
            "payload": payload,
            "mode": self.mode,
        }
        clean_event = sanitize_event(event)
        self.events.append(clean_event)
        return clean_event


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

    # ---- Step 0: 约束卡与衣橱比对（缺口三态）----
    send(
        "constraint_delta",
        "gap",
        "本次决策约束已生成；所有卡片都可回溯到画像或示例档案",
        {"cards": build_constraint_cards(requirement_profile, constraints)},
    )
    wardrobe_items = repo.wardrobe
    tread_override = constraints.get("wardrobe_tread_override")
    if tread_override is not None:
        wardrobe_items = [dict(item) for item in wardrobe_items]
        for item in wardrobe_items:
            if item.get("category") == "basketball_shoes":
                item["outsole_tread_remaining_pct"] = int(tread_override)
                if int(tread_override) >= 60:
                    item["wearing_feel"] = "good"
    wardrobe_result = evaluate_wardrobe(wardrobe_items)
    out["wardrobe"] = wardrobe_result
    send(
        "wardrobe_matched",
        "gap",
        wardrobe_result["summary"],
        {"gap": wardrobe_result},
    )
    if wardrobe_result["status"] in ("no_purchase_needed", "defer_purchase"):
        out["terminal"] = wardrobe_result["status"]
        terminal_summary = (
            "终态：不建议买——现有装备足以覆盖场景"
            if wardrobe_result["status"] == "no_purchase_needed"
            else "终态：本场先穿旧鞋，赛后再购——不进入商品漏斗"
        )
        send("state_change", "gap", terminal_summary, {"terminal": wardrobe_result["status"]})
        send("done", "meta", "衣橱缺口判定完成，未触发商品搜索", {"terminal": wardrobe_result["status"]})
        return out
    if wardrobe_result["status"] == "needs_info":
        out["terminal"] = "needs_info"
        send(
            "followup_suggested",
            "gap",
            "需要补充旧鞋磨损与穿着感受，不默认购买",
            {"questions": ["旧鞋外底胎纹大约还剩多少？", "最近一次实战是否出现打滑或明显缓震衰减？"]},
        )
        send("state_change", "gap", "终态：信息不足——先补证据，再决定是否进入商品漏斗", {"terminal": "needs_info"})
        send("done", "meta", "信息不足，已停止商品推荐", {"terminal": "needs_info"})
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
                "total": counts[0],
                # 语境参数随事件走：对话层文案必须按本次实际约束说话，不允许写死剧本数字
                "budget": constraints.get("budget"),
                "base_size": constraints.get("base_size"),
                "snug_size": constraints.get("snug_size"),
                "court": constraints.get("court") or "outdoor_concrete",
                "brace_required": bool(constraints.get("brace_required")),
                "max_breakin_sessions": constraints.get("max_breakin_sessions", 2),
                "eliminated": [
                    {
                        "product_id": e["product_id"],
                        "reasons": [r["reason"] for r in e["rejection_reasons"] if r["gate"] == gate],
                    }
                    for e in failed_here
                ],
            },
        )

    # ---- 球星偏好加成：全矩阵永远计算（含淘汰者）——球星时刻的证据 ----
    for ev in evaluations:
        product = repo.product_by_id(ev["product_id"])
        aff = star_affinity(product, constraints)
        ev["star_affinity"] = aff
        ev["preference_bonus"] = round(5 + 10 * min(max(aff, 0.0), 1.0)) if aff > 0 else 0

    # ---- Step 2: 合格者评分 ----
    weights = resolve_weights(requirement_profile, constraints.get("weight_overrides"))
    out["weights"] = weights
    passed = [e for e in evaluations if e["passed_all_gates"]]
    scored = []
    for ev in passed:
        product = repo.product_by_id(ev["product_id"])
        sku = ev["best_sku"]
        final = ev["best_final"]
        reviews = repo.reviews_for_product(product["product_id"])
        series, series_provenance, _series_source_sku, _series_fallback = repo.resolve_price_series(sku["sku_id"])
        series_min = min((p["final_price"] for p in series), default=None)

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

        affinity = ev.get("star_affinity", 0.0)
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
                "preference_bonus": agg["preference_bonus"] if agg["preference_bonus"] else ev.get("preference_bonus", 0),
                "ranking_score": agg["ranking_score"],
                "ranking_eligible": agg["ranking_eligible"],
                "conditional_only": agg["conditional_only"],
                "price_quote": price_quote,
                "product": product,
                "reviews_count": len(reviews),
                "review_summary": summarize_reviews(reviews),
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
            "funnel_counts": counts,
            "passed_count": len(scored),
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

    # ---- Step 3: 焦点拒绝事件（notable_rejections）----
    from .reporting import build_notable_rejection, build_plan
    notable = []
    for role, headline in (
        ("reject_star", "球星时刻"),
        ("reject_indoor_flagship", "当季室内旗舰"),
        ("reject_clearance", "上代清仓诱惑"),
        ("reject_oos", "缺码可惜款"),
    ):
        ev = next((e for e in evaluations if repo.product_by_id(e["product_id"]).get("narrative_role") == role), None)
        # 换了约束后这双鞋可能本来就该进决赛圈——把已通过全闸的鞋说成「拒绝」是事实错误
        if ev and not ev["passed_all_gates"]:
            product = repo.product_by_id(ev["product_id"])
            nr = build_notable_rejection(ev, product, headline)
            nr["catalog_index"] = repo.products.index(product)
            notable.append(nr)
            bonus_txt = f"（偏好 +{nr['preference_bonus_shown']} 分仍拒）" if nr.get("preference_bonus_shown") else ""
            send(
                "candidate_rejected",
                "which",
                f"拒绝 {nr['product_name']}{bonus_txt}：{nr['rejection_reasons'][0]['reason'] if nr['rejection_reasons'] else ''}",
                {"rejection": nr},
            )
    out["notable_rejections"] = notable

    # ---- Step 4: 三方案组装 ----
    tiers = ["best_fit", "worry_free", "star_alternative"]
    plans = []
    for i, ev in enumerate(scored[:3]):
        product = repo.product_by_id(ev["product_id"])
        plan = build_plan(ev, tiers[i], product, constraints)
        plans.append(plan)
    out["plans"] = plans

    send(
        "plan_generated",
        "when",
        f"三方案生成：{plans[0]['product_name']}（{plans[0]['title']}）领衔" if plans else "无合格方案",
        {"plans": plans, "funnel_counts": counts},
    )

    if plans:
        top = plans[0]
        pq = top["price_quote"]
        send(
            "price_evaluated",
            "when",
            f"{top['product_name']}：{pq['timing_inputs']['price_position']}，缓冲 {pq['timing_inputs']['arrival_buffer_days']} 天——{'现在买' if pq['timing_advice']=='BUY_NOW' else pq['timing_advice']}",
            {"price_quote": pq, "product_id": top["product_id"]},
        )

    # ---- Step 5: 三源摘要事件 ----
    top_review_summary = plans[0]["fit_report"].get("review_summary") if plans else None
    send(
        "reviews_summarized",
        "when",
        "三源摘要完成：官方主张、模拟测评与模拟网友样本分层展示",
        {
            "product_id": plans[0]["product_id"] if plans else None,
            "review_summary": top_review_summary,
        },
    )

    # ---- Step 6: 黄金答案（确定性模板+证据槽；live 模式追加 LLM 解说之声）----
    golden = build_golden_answer(out, constraints)
    voice_text = None
    if ctx.mode == "live_llm" and plans:
        try:
            from .voice import voice_for_golden_answer

            top = plans[0]
            pq = top["price_quote"]
            voice_facts = {
                "funnel_counts": counts,
                "rejected": [
                    {
                        "name": nr["product_name"],
                        "reason": nr["rejection_reasons"][0]["reason"] if nr["rejection_reasons"] else "",
                        "bonus": nr.get("preference_bonus_shown") or 0,
                    }
                    for nr in out.get("notable_rejections", [])
                ],
                "plan": {
                    "name": top["product_name"],
                    "price": pq["final_price"],
                    "position": pq["timing_inputs"]["price_position"],
                    "buffer": pq["timing_inputs"]["arrival_buffer_days"],
                    "cost_note": top.get("cost_per_game_note", ""),
                },
                "uncertain": "鞋舌与护踝兼容性不确定，建议到货试穿核验" if top["fit_report"]["verdict"] == "conditional" else "",
            }
            voice_text = voice_for_golden_answer(voice_facts)
        except Exception:
            voice_text = None  # 任何失败都用模板，体验无差别降级
    send(
        "golden_answer",
        "auth",
        "决策报告生成完毕",
        {"text": golden, "voice": voice_text, "plans_count": len(plans)},
    )

    send("done", "meta", "决策流水线完成", {"funnel_counts": counts})

    out["evaluations"] = evaluations
    out["golden_answer"] = golden
    return out


def build_golden_answer(out: dict, constraints: dict) -> str:
    """黄金答案确定性模板（v1.2 修订口径：真实快照价格+结构拒绝主理由）。"""
    plans = out.get("plans") or []
    if not plans:
        return "当前约束下没有能通过全部硬闸的商品——这不是推荐失败，而是避免错误购买的正确答案。"
    counts = out.get("funnel_counts", [])
    funnel_txt = "→".join(str(c) for c in counts)
    top = plans[0]
    pq = top["price_quote"]

    reject_txt_parts = []
    for nr in out.get("notable_rejections", []):
        reasons = "、".join(r["reason"] for r in nr["rejection_reasons"][:2])
        bonus = f"获得透明的 +{nr['preference_bonus_shown']} 分偏好加成但仍被拒绝——" if nr.get("preference_bonus_shown") else ""
        reject_txt_parts.append(f"拒绝 {nr['product_name']}（{bonus}{reasons}）")
    reject_txt = "；".join(reject_txt_parts[:3])

    coupons_txt = ""
    if pq["coupon_breakdown"]:
        parts = "+".join(f"{c['label']} {c['amount']}" for c in pq["coupon_breakdown"])
        coupons_txt = f"挂牌 ¥{pq['list_price']} 叠加{parts}后 "
    uncertain = ""
    if plans[0]["fit_report"]["verdict"] == "conditional":
        uncertain = (
            "一个诚实的保留：鞋舌系带与硬质护踝的兼容性标记为不确定——"
            "建议到货后带护踝在室内地毯试穿 15 分钟，按该款快照售后规则完成核验（以平台实时规则为准）。"
        ) if constraints.get("brace_required") else (
            "一个诚实的保留：部分适配维度数据覆盖有限——"
            "建议到货后室内试穿核验，按该款快照售后规则处理（以平台实时规则为准）。"
        )

    # 衣橱与护踝文案全部按本次实际约束/衣橱状态说话——换了人就不能再念剧本台词
    wardrobe_summary = (out.get("wardrobe") or {}).get("summary") or "衣橱缺口已确认"
    if constraints.get("brace_required"):
        brace_clause = "因为右踝旧伤且比赛必戴护踝，"
    else:
        brace_clause = "按你当前的约束（未要求护踝兼容），"
    total_in = counts[0] if counts else 0
    total_out = counts[-1] if counts else 0
    return (
        f"系统检查衣橱：{wardrobe_summary}。"
        f"{brace_clause}{total_in} 双被确定性过滤到 {total_out} 双（{funnel_txt}）：{reject_txt}。"
        f"我们推荐 {top['product_name']}（{top['title']}）：{coupons_txt}到手 ¥{pq['final_price']}，"
        f"{pq['timing_inputs']['price_position']}，{top['fit_report']['dimensions']['stock_logistics']['reason'].split('；')[1] if '；' in top['fit_report']['dimensions']['stock_logistics']['reason'] else '物流达标'}，"
        f"赛前还有 {pq['timing_inputs']['arrival_buffer_days']} 天缓冲含磨合——{top['cost_per_game_note']}。"
        f"{uncertain}"
        f"最后，当前授权级别 L0：经你确认升级 L1/L2 后，系统模拟生成领券与试穿核验清单和售罄盯守并写入审计——"
        f"不下单、不真实执行、不会真发通知。"
    )


def star_affinity(product: dict, constraints: dict) -> float:
    """球星偏好强度 0—1：签名线命中用户任一偏好球星（取最强 affinity）。

    全城系列属韦德产品线（韦德全城），编织在 signature_line 里；
    constraints["star_preferences"] = [{"player": "lebron", "affinity": 0.8}, ...]
    """
    line = (product.get("signature_line") or "").lower()
    if not line:
        return 0.0
    best = 0.0
    for pref in constraints.get("star_preferences", []):
        player = (pref.get("player") or "").lower()
        if player and (player in line or line in player):
            best = max(best, float(pref.get("affinity", 0.5)))
    return best


def decision_hash(user_input: str, constraints: dict) -> str:
    blob = json.dumps({"input": user_input, "constraints": constraints}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]
