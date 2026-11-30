"""四闸评估（全矩阵，非顺序早退）。

每双鞋都计算 G1—G4 四个硬闸的结果与拒绝理由；漏斗是包含「全部」在内的五层计数视图，
不是第五个闸。v1.2：G3 预算判定必须用「用尽全部适用券的理论最低到手价」。
"""
from __future__ import annotations

from typing import Any

from .coupons import best_final_price

# G1 耐磨门槛：1—10 评分中 ≥5 视为 medium 以上
DURABILITY_MEDIUM_MIN = 5
# G2 物流上限（演示剧本：≤3 天）
SHIPPING_DAYS_MAX = 3
# G4 磨合上限（比赛周六，周三到货，周四五磨合 1—2 次）
BREAKIN_MAX_SESSIONS = 2


def _number(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def needed_size(product: dict, base_size: float, snug_upsize: float) -> float:
    """偏窄楦需大半码：normal=42.5 / snug_last=43。"""
    if product.get("fit_width_bias") == "narrow":
        return snug_upsize
    return base_size


def size_key(size: float) -> str:
    return str(int(size)) if float(size).is_integer() else str(size)


def evaluate_gates(
    product: dict,
    sku_candidates: list[dict],
    coupons: list[dict],
    constraints: dict,
) -> dict[str, Any]:
    """单鞋全矩阵评估。

    constraints: {budget, base_size, snug_size, brace_required, shipping_days_max}
    返回 CandidateEvaluation 形状的字典（评分字段由 scoring 模块后补）。
    """
    g: dict[str, dict] = {}
    reasons: list[dict] = []

    # ---- SKU 富化：final_price + 逐 SKU 的尺码/库存/物流合规判定 ----
    # 先按（目标尺码有货 ∧ 物流达标）筛选合规 SKU，再在其中取理论最低价。
    size = needed_size(product, constraints["base_size"], constraints["snug_size"])
    sk = size_key(size)
    shipping_max = _number(constraints.get("shipping_days_max"), SHIPPING_DAYS_MAX)

    enriched = []
    for sku in sku_candidates:
        final, used = best_final_price(sku, coupons)
        stock_n = _number(sku.get("stock_by_size", {}).get(sk), 0)
        ship = _number(sku.get("shipping_days"), 99)
        enriched.append({
            **sku,
            "_final": final,
            "_coupons_used": used,
            "_stock": stock_n,
            "_ship": ship,
            "_size_ok": stock_n >= 1,
            "_ship_ok": ship <= shipping_max,
            "_compliant": stock_n >= 1 and ship <= shipping_max,
        })
    if not enriched:
        return {
            "product_id": product["product_id"],
            "best_sku_id": None,
            "gate_results": {
                "G1": {"passed": False, "reasons": ["无在售 SKU"]},
                "G2": {"passed": False, "reasons": ["无在售 SKU"]},
                "G3": {"passed": False, "reasons": ["无在售 SKU"]},
                "G4": {"passed": False, "reasons": ["无在售 SKU"]},
            },
            "first_failed_gate": "G1",
            "rejection_reasons": [
                {"gate": "G1", "reason": "无在售 SKU", "evidence_ids": [f"prod:{product['product_id']}"]}
            ],
            "passed_all_gates": False,
            "best_final": None,
        }

    pid = product["product_id"]

    # ---- G1 场地/场景（场景感知：目标场地决定规则）----
    target_court = constraints.get("court", "outdoor_concrete")
    g1_fail = []
    courts = product.get("court_type", [])
    if target_court == "outdoor_concrete":
        if "outdoor_concrete" not in courts and "all" not in courts:
            g1_fail.append({
                "gate": "G1",
                "reason": "非室外水泥地设计（室内取向）",
                "evidence_ids": [f"prod:{pid}.court_type"],
            })
        durability = _number(product.get("outsole_durability"), 0)
        if durability < DURABILITY_MEDIUM_MIN:
            g1_fail.append({
                "gate": "G1",
                "reason": f"外底耐磨不足（{product.get('outsole_durability')}/10 < 5），水泥地磨损快",
                "evidence_ids": [f"prod:{pid}.outsole_durability"],
            })
    elif target_court == "indoor":
        if "indoor" not in courts and "all" not in courts:
            g1_fail.append({
                "gate": "G1",
                "reason": "非室内场地设计",
                "evidence_ids": [f"prod:{pid}.court_type"],
            })
    g["G1"] = {"passed": not g1_fail, "reasons": [r["reason"] for r in g1_fail]}
    reasons.extend(g1_fail)

    # ---- 合规 SKU 判定（G2）：没有任何一个 SKU 同时满足尺码库存+物流 → G2 失败 ----
    compliant = [e for e in enriched if e["_compliant"]]
    best_compliant = min(compliant, key=lambda e: e["_final"]) if compliant else None

    g2_fail = []
    if not compliant:
        no_stock_all = all(not e["_size_ok"] for e in enriched)
        no_ship_all = all(not e["_ship_ok"] for e in enriched)
        cheapest = min(enriched, key=lambda e: e["_final"])
        fastest = min(enriched, key=lambda e: e["_ship"])
        if no_stock_all:
            g2_fail.append({
                "gate": "G2",
                "reason": f"目标尺码 {sk} 全渠道快照时无库存",
                "evidence_ids": [f"sku:{cheapest['sku_id']}.stock.{sk}", f"sku:{fastest['sku_id']}.shipping_days"],
            })
        if no_ship_all:
            g2_fail.append({
                "gate": "G2",
                "reason": f"最快物流 {fastest['_ship']:g} 天仍超过 {shipping_max:g} 天上限",
                "evidence_ids": [f"sku:{fastest['sku_id']}.shipping_days"],
            })
        if not no_stock_all and not no_ship_all:
            g2_fail.append({
                "gate": "G2",
                "reason": "无任何渠道同时满足目标尺码有货且物流达标",
                "evidence_ids": [f"sku:{cheapest['sku_id']}.stock.{sk}", f"sku:{fastest['sku_id']}.shipping_days"],
            })
    g["G2"] = {"passed": not g2_fail, "reasons": [r["reason"] for r in g2_fail]}
    reasons.extend(g2_fail)

    # ---- G3 预算硬闸（合规 SKU 中理论最低到手价）----
    price_basis = best_compliant or min(enriched, key=lambda e: e["_final"])
    over = price_basis["_final"] - _number(constraints.get("budget"), 0)
    g3_fail = []
    if over > 0:
        g3_fail.append({
            "gate": "G3",
            "reason": f"用尽全部适用券后到手 ¥{price_basis['_final']}，超预算 ¥{over:g}",
            "evidence_ids": [f"sku:{price_basis['sku_id']}.final_price", "rule:budget_gate"],
        })
    g["G3"] = {"passed": not g3_fail, "reasons": [r["reason"] for r in g3_fail]}
    reasons.extend(g3_fail)

    # ---- G4 稳定/护踝/抗扭/磨合（场景感知）----
    # 比赛场景需要 high 侧向稳定+抗扭结构；日常训练 medium 稳定性即可——
    # 把联赛标准硬套在常规训练用户身上，会把合格的口粮鞋错杀（历史实现即如此）。
    scene = constraints.get("scene_intensity") or "regular"
    match_scene = scene in ("amateur_match", "league")
    stability_floor = "high" if match_scene else "medium"
    stability_rank = {"low": 0, "medium": 1, "high": 2}
    g4_fail = []
    if constraints.get("brace_required") and not product.get("ankle_brace_compatible", False):
        g4_fail.append({
            "gate": "G4",
            "reason": "鞋内空间与硬质护踝冲突",
            "evidence_ids": [f"prod:{pid}.ankle_brace_compatible"],
        })
    product_stab = product.get("lateral_stability", "unknown")
    if stability_rank.get(product_stab, -1) < stability_rank[stability_floor]:
        need_txt = "联赛强度需 high" if match_scene else "日常训练至少 medium"
        g4_fail.append({
            "gate": "G4",
            "reason": f"侧向稳定性 {product_stab}（{need_txt}）",
            "evidence_ids": [f"prod:{pid}.lateral_stability"],
        })
    if match_scene and not product.get("torsion_support", False):
        g4_fail.append({
            "gate": "G4",
            "reason": "缺少抗扭结构（联赛强度必需）",
            "evidence_ids": [f"prod:{pid}.torsion_support"],
        })
    max_breakin = int(_number(constraints.get("max_breakin_sessions"), BREAKIN_MAX_SESSIONS))
    breakin_required = _number(product.get("breakin_sessions_required"), 0)
    if breakin_required > max_breakin:
        g4_fail.append({
            "gate": "G4",
            "reason": f"需 {product.get('breakin_sessions_required')} 次磨合，超过当前赛前窗口允许的 {max_breakin} 次",
            "evidence_ids": [f"prod:{pid}.breakin_sessions_required"],
        })
    g["G4"] = {"passed": not g4_fail, "reasons": [r["reason"] for r in g4_fail]}
    reasons.extend(g4_fail)

    first_failed = None
    for gate in ("G1", "G2", "G3", "G4"):
        if not g[gate]["passed"]:
            first_failed = gate
            break

    chosen = best_compliant or price_basis
    return {
        "product_id": pid,
        "best_sku_id": chosen["sku_id"],
        "gate_results": g,
        "first_failed_gate": first_failed,
        "rejection_reasons": reasons,
        "passed_all_gates": first_failed is None,
        "best_final": price_basis["_final"],
        "best_sku": chosen,
    }


def funnel_counts(evaluations: list[dict]) -> list[int]:
    """漏斗计数：[全部, 过G1, 过G1+G2, 过G1+G2+G3, 过全部]（顺序视图）。"""
    total = len(evaluations)
    after_g1 = sum(1 for e in evaluations if e["gate_results"]["G1"]["passed"])
    after_g2 = sum(
        1 for e in evaluations
        if e["gate_results"]["G1"]["passed"] and e["gate_results"]["G2"]["passed"]
    )
    after_g3 = sum(
        1 for e in evaluations
        if all(e["gate_results"][g]["passed"] for g in ("G1", "G2", "G3"))
    )
    after_g4 = sum(1 for e in evaluations if e["passed_all_gates"])
    return [total, after_g1, after_g2, after_g3, after_g4]
