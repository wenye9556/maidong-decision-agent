"""validate_mock_data.py — 20 条校验器（CI/启动双跑，任一失败即红）。

每条规则输出 [PASS]/[FAIL] 与定位信息；退出码非零表示存在失败。
规则编号与设计文档 §8.7 一致。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "mock"
sys.path.insert(0, str(ROOT / "apps" / "api"))
sys.path.insert(0, str(ROOT))

from app.config import (  # noqa: E402
    DEMO_TODAY, ENGINE_VERSION, GOLDEN_INPUT, RENDERER_VERSION,
    SCHEMA_VERSION, SNAPSHOT_ID,
)
from app.coupons import best_final_price  # noqa: E402
from app.gates import evaluate_gates, funnel_counts  # noqa: E402
from app.main import base_constraints, constraints_with_profile  # noqa: E402
from app.orchestrator import DecisionContext, decision_hash, run_pipeline  # noqa: E402
from app.repository import Repository  # noqa: E402
from scripts.schema_utils import validate_instance  # noqa: E402

RESULTS: list[tuple[int, str, bool, str]] = []


def check(num: int, name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((num, name, ok, detail))
    return ok


def load(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def main() -> int:
    products = load("products.json")["products"]
    skus_raw = load("skus.json")["skus"]
    coupons = load("coupon_rules.json")["coupons"]
    reviews = load("reviews.json")["reviews"]
    inventory = load("inventory.json")["inventory"]
    price_history = load("price_history.json")
    wardrobe = load("wardrobe_items.json")["items"]
    profile = load("user_profile.json")["profile"]

    # ============ 1. final ≤ list ============
    bad = [s["sku_id"] for s in skus_raw if s["final_price"] > s["list_price"]]
    check(1, "final ≤ list", not bad, f"违规: {bad}" if bad else "")

    # ============ 2. 历史最低关系正确 ============
    series_map = price_history.get("series", {})
    bad2 = []
    for sid, series in series_map.items():
        sku = next((s for s in skus_raw if s["sku_id"] == sid), None)
        if not sku:
            continue
        series_min = min(p["final_price"] for p in series)
        current = series[-1]["final_price"]
        if current != sku["final_price"]:
            bad2.append(f"{sid}: 序列终点 {current} != sku.final {sku['final_price']}")
        if series_min > current:
            bad2.append(f"{sid}: 序列最低 {series_min} > 当前 {current}")
    check(2, "历史最低关系正确", not bad2, "; ".join(bad2))

    # ============ 3. 尺码库存非负 ============
    bad3 = [
        row["sku_id"] for row in inventory
        if any(v < 0 for v in row["stock_by_size"].values())
    ]
    check(3, "尺码库存非负", not bad3, f"违规: {bad3}" if bad3 else "")

    # ============ 4. 差评标签与产品属性一致 ============
    # 高耐磨鞋（≥8）不得出现"外底磨损快/耐磨差"严重差评；轻量后卫鞋允许耐磨差评
    bad4 = []
    for r in reviews:
        if r["source"] not in ("user", "blogger"):
            continue
        prod = next((p for p in products if p["product_id"] == r["product_id"]), None)
        if not prod:
            continue
        for tag in r.get("negative_tags", []):
            t = tag.get("tag", "")
            sev = tag.get("severity", "low")
            if prod["outsole_durability"] >= 8 and ("磨损快" in t or "耐磨差" in t) and sev in ("high", "medium"):
                bad4.append(f"{r['review_id']}: 高耐磨鞋({prod['product_id']})却有严重耐磨差评「{t}」")
            if prod["cushion_level"] == "high" and "缓震差" in t and sev == "high":
                bad4.append(f"{r['review_id']}: 高缓震鞋却有严重缓震差评")
    check(4, "差评标签与产品属性一致", not bad4, "; ".join(bad4[:3]))

    # ============ 5. 每鞋 ≥1 缺点 ============
    bad5 = [p["product_id"] for p in products if not p.get("durability_risks") and not any(
        "negative" in r.get("sentiment", "") or r.get("negative_tags")
        for r in reviews if r["product_id"] == p["product_id"]
    )]
    check(5, "每鞋 ≥1 缺点", not bad5, f"无缺点鞋: {bad5}" if bad5 else "")

    # ============ 6. 主推 SKU 42/42.5/43 库存符合剧本 ============
    inv_map = {row["sku_id"]: row for row in inventory}
    hero_stock = inv_map.get("s-qc14e-tmall", {}).get("stock_by_size", {})
    ok6 = hero_stock.get("42.5") == 2 and hero_stock.get("42", 0) >= 1 and hero_stock.get("43", 0) >= 1
    detail6 = f"qc14e 42.5={hero_stock.get('42.5')}（剧本=2）"
    # witness8 全渠道 42.5=0；fanwu6 43=0
    w8_zero = all(inv_map.get(sid, {}).get("stock_by_size", {}).get("42.5") == 0
                  for sid in ("s-witness8-tb", "s-witness8-dewu", "s-witness8-tb-b"))
    fw43 = inv_map.get("s-fanwu6-tmall", {}).get("stock_by_size", {}).get("43") == 0
    ok6 = ok6 and w8_zero and fw43
    detail6 += f"; witness8 42.5 全渠道=0: {w8_zero}; fanwu6 43=0: {fw43}"
    check(6, "库存符合剧本", ok6, detail6)

    # ============ 7. 签名款溢价合理 ============
    # 签名鞋价格非异常低价（<200 不合理）；同鞋型签名款不显著低于非签名
    sig = [p for p in products if p.get("signature_line")]
    bad7 = []
    for p in sig:
        p_skus = [s for s in skus_raw if s["product_id"] == p["product_id"]]
        if p_skus and min(s["final_price"] for s in p_skus) < 200:
            bad7.append(f"{p['product_id']} 签名款价格异常低")
    check(7, "签名款溢价合理", not bad7, "; ".join(bad7))

    # ============ 8. 真实命名核查 ============
    KNOWN_BRANDS = {"Nike", "Jordan", "adidas", "Under Armour", "PUMA", "李宁", "安踏", "361°", "匹克"}
    bad8 = []
    for p in products:
        if p["brand"] not in KNOWN_BRANDS:
            bad8.append(f"{p['product_id']}: 未知品牌 {p['brand']}")
        if not p.get("model") or len(p["model"]) < 2:
            bad8.append(f"{p['product_id']}: 型号缺失")
    # 博主身份必须虚构标注：text 含【模拟博主/【模拟网友
    for r in reviews:
        if r["source"] in ("blogger", "user"):
            marker = "【模拟博主" if r["source"] == "blogger" else "【模拟网友"
            if marker not in r.get("text", ""):
                bad8.append(f"{r['review_id']}: 缺少虚构身份标注")
    check(8, "真实命名核查+虚构身份标注", not bad8, "; ".join(bad8[:4]))

    # ============ 9. 黄金画像下漏斗计数恰为 [28,12,9,6,3] ============
    repo = Repository()
    constraints = {
        "budget": 800, "base_size": 42.5, "snug_size": 43.0,
        "brace_required": True, "shipping_days_max": 3,
        # 金线剧本人物场景：业余联赛——G4 稳定性/抗扭按比赛强度硬闸。
        # 缺这个键时引擎按 regular 放宽，漏斗会和金线口径错位
        "scene_intensity": "amateur_match",
    }
    evals = []
    for p in repo.products:
        sku_cands = repo.skus_for_product(p["product_id"])
        evals.append(evaluate_gates(p, sku_cands, repo.coupons, constraints))
    counts = funnel_counts(evals)
    ok9 = counts == [28, 12, 9, 6, 3]
    detail9 = f"实际 {counts}"
    if not ok9:
        for gate in ("G1", "G2", "G3", "G4"):
            died = [e["product_id"] for e in evals if e["first_failed_gate"] == gate]
            detail9 += f" | {gate}死: {died}"
    check(9, "漏斗计数 [28,12,9,6,3]", ok9, detail9)

    # ============ 10. 券后数学一致 ============
    bad10 = []
    for s in skus_raw:
        final, _ = best_final_price(s, coupons)
        if final != s["final_price"]:
            bad10.append(f"{s['sku_id']}: 存 {s['final_price']} != 算 {final}")
    check(10, "券后数学一致", not bad10, "; ".join(bad10[:3]))

    # ============ 11. 医疗禁语扫描 ============
    from app.sanitizer import ALL_RULES
    text_blobs = []
    for r in reviews:
        text_blobs.append((f"review:{r['review_id']}", r.get("text", "")))
    for p in products:
        for t in p.get("real_review_themes", []):
            text_blobs.append((f"prod:{p['product_id']}.theme", t))
    bad11 = []
    for loc, text in text_blobs:
        for pattern, _, name in ALL_RULES:
            if name.startswith("medical") and re.search(pattern, text):
                bad11.append(f"{loc}: 命中 {name}")
    check(11, "医疗禁语扫描", not bad11, "; ".join(bad11[:3]))

    # ============ 12. evidence_id 引用完整性 ============
    # reviews/product 中引用的 product_id 都存在
    bad12 = []
    pids = {p["product_id"] for p in products}
    for r in reviews:
        if r["product_id"] not in pids:
            bad12.append(f"{r['review_id']}: 引用不存在的产品 {r['product_id']}")
    sku_pids = [s for s in skus_raw if s["product_id"] not in pids]
    bad12 += [f"sku {s['sku_id']}: 产品不存在" for s in sku_pids]
    check(12, "evidence_id 引用完整性", not bad12, "; ".join(bad12[:3]))

    # ============ 13. 三源覆盖达标+主推款含冲突对 ============
    key_products = ["p-qc14e", "p-kai1", "p-wow11", "p-gtcut4", "p-lbj23", "p-wnz6", "p-witness8"]
    bad13 = []
    for pid in key_products:
        rs = [r for r in reviews if r["product_id"] == pid]
        bloggers = [r for r in rs if r["source"] == "blogger"]
        users = [r for r in rs if r["source"] == "user"]
        officials = [r for r in rs if r["source"] == "official"]
        if len(bloggers) < 2:
            bad13.append(f"{pid}: 博主 {len(bloggers)}<2")
        if len(users) < 3 and pid in ("p-qc14e", "p-kai1", "p-wow11"):
            bad13.append(f"{pid}: 网友 {len(users)}<3")
        if len(officials) < 1:
            bad13.append(f"{pid}: 官方 {len(officials)}<1")
    # 冲突对：qc14e 官方透气 vs 网友闷脚
    qc_official = any(r["source"] == "official" and "透气" in r.get("text", "") for r in reviews if r["product_id"] == "p-qc14e")
    qc_vent_neg = any(
        any("闷脚" in t.get("tag", "") for t in r.get("negative_tags", []))
        for r in reviews if r["product_id"] == "p-qc14e" and r["source"] == "user"
    )
    if not (qc_official and qc_vent_neg):
        bad13.append("qc14e 缺少官方透气×网友闷脚冲突对")
    check(13, "三源覆盖达标+冲突对", not bad13, "; ".join(bad13[:4]))

    # ============ 14. DEMO_TODAY 相对一致性（T0 锚定） ============
    bad14 = []
    for s in skus_raw:
        if s.get("captured_at") != "2026-11-28":
            bad14.append(f"{s['sku_id']}: captured_at={s.get('captured_at')}")
    series_offsets = [p["day_offset"] for pts in series_map.values() for p in pts]
    if series_offsets and (min(series_offsets) != -29 or max(series_offsets) != 0):
        bad14.append("价格序列偏移范围不是 [-29,0]")
    check(14, "DEMO_TODAY 相对一致性", not bad14, "; ".join(bad14[:3]))

    # ============ 15. claim—证据字段映射（错误证据变异测试） ============
    from app.llm_service import validate_claims
    valid_ids = {
        f"prod:{p['product_id']}.dusty_court_traction" for p in products
    } | {f"sku:{s['sku_id']}.final_price" for s in skus_raw} | {"rule:coupon_math"}
    good_claim = [{
        "statement": "到手 ¥440",
        "evidence_ids": ["sku:s-qc14e-tmall.final_price"],
        "polarity": "positive",
        "claim_type": "price",
    }]
    passed_ok, _ = validate_claims(good_claim, valid_ids)
    mutant_claim = [{
        "statement": "到手 ¥440",
        "evidence_ids": ["prod:p-qc14e.dusty_court_traction"],  # 错误：价格 claim 引用性能字段
        "polarity": "positive",
        "claim_type": "price",
    }]
    passed_bad, dropped_bad = validate_claims(mutant_claim, valid_ids)
    ok15 = len(passed_ok) == 1 and len(passed_bad) == 0 and len(dropped_bad) == 1
    check(15, "claim 字段映射+变异测试", ok15, f"正常过={len(passed_ok)}, 变异拦截={len(dropped_bad)}")

    # ============ 16. 覆盖率门禁逻辑存在性（引擎级，此处验证映射函数行为） ============
    from app.scoring import aggregate_category
    score, cov = aggregate_category({"a": None, "final_price_position": 8.0}, "price")
    ok16 = cov < 1.0 and score is not None
    none_score, zero_cov = aggregate_category({k: None for k in ("final_price_position",)}, "price")
    ok16 = ok16 and zero_cov < 0.6
    check(16, "覆盖率门禁（unknown 不赋值）", ok16, f"partial cov={cov}, empty cov={zero_cov}")

    # ============ 17. ReplayManifest + 契约实例严格校验（缺文件即失败） ============
    manifest_path = DATA / "replay_manifest.json"
    traj_path = DATA / "golden_trajectory_events.json"
    bad17 = []
    if not manifest_path.exists() or not traj_path.exists():
        bad17.append("回放 manifest 或轨迹文件缺失")
    else:
        import hashlib
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        traj_blob = traj_path.read_bytes()
        digest = hashlib.sha256(traj_blob).hexdigest()
        if digest != manifest.get("sha256"):
            bad17.append("轨迹 sha256 不匹配")
        expected_versions = {
            "engine_version": ENGINE_VERSION,
            "schema_version": SCHEMA_VERSION,
            "renderer_version": RENDERER_VERSION,
            "snapshot_id": SNAPSHOT_ID,
            "demo_clock": str(DEMO_TODAY),
        }
        for key, value in expected_versions.items():
            if manifest.get(key) != value:
                bad17.append(f"{key} 漂移")
        if len(json.loads(traj_blob)) != manifest.get("event_count"):
            bad17.append("事件数不匹配")
        expected_hash = decision_hash(GOLDEN_INPUT, base_constraints())
        if manifest.get("input_hash") != expected_hash:
            bad17.append("黄金输入/约束哈希漂移")
        bad17 += [f"ReplayManifest schema: {x}" for x in validate_instance("replay_manifest", manifest)[:3]]
        golden_profile = load("golden_requirement_profile.json")
        bad17 += [f"RequirementProfile schema: {x}" for x in validate_instance("requirement_profile", golden_profile)[:3]]
        sku_errors = []
        for sku in Repository().skus:
            sku_errors += [f"{sku['sku_id']}: {x}" for x in validate_instance("product_sku", sku)[:1]]
        bad17 += sku_errors[:3]
    check(17, "ReplayManifest + 契约实例严格校验", not bad17, "; ".join(bad17[:4]) if bad17 else "sha256/版本/事件数/输入哈希/契约全通过")

    # ============ 18. 券一致性（理论最低到手价 + G3 判定口径） ============
    bad18 = []
    for s in skus_raw:
        final, used = best_final_price(s, coupons)
        if final != s["final_price"]:
            bad18.append(f"{s['sku_id']}: final_price {s['final_price']} != 理论最低 {final}")
        for c in coupons:
            if c["scope"] not in ("store", "platform", "single_sku"):
                bad18.append(f"券 {c['rule_id']} scope 非法")
    # G3 拒绝价格口径抽查：yushuai20 最优合规 SKU 必须 >800 且等于理论最低
    y_ev = next((e for e in evals if e["product_id"] == "p-yushuai20"), None)
    if y_ev and y_ev.get("best_final") is not None:
        if not (y_ev["best_final"] > 800):
            bad18.append(f"yushuai20 best_final={y_ev['best_final']} 应 >800（G3 剧本）")
    check(18, "券一致性（理论最低价）", not bad18, "; ".join(bad18[:4]))

    # ============ 19. provenance 归属 ============
    PERF_FIELDS = [
        "dusty_court_traction", "outsole_durability", "lateral_stability",
        "heel_lockdown", "cushion_level", "breakin_sessions_required",
        "ankle_brace_compatible", "fit_width_bias", "fit_length_bias",
        "instep_pressure_risk", "ventilation_rep",
    ]
    bad19 = []
    DEEP_PRODUCTS = {"p-qc14e", "p-kai1", "p-wow11", "p-gtcut4", "p-lbj23", "p-wnz6", "p-witness8"}
    for p in products:
        prov_map = p.get("attribute_provenance", {})
        for f in PERF_FIELDS:
            if prov_map.get(f) == "official_snapshot":
                bad19.append(f"{p['product_id']}.{f}: 性能评级不得标 official_snapshot")
            if f in prov_map and prov_map.get(f) not in ("expert_assessment", "manual_snapshot"):
                bad19.append(f"{p['product_id']}.{f}: provenance={prov_map.get(f)} 异常")
        if p["product_id"] in DEEP_PRODUCTS and len(p.get("real_review_themes", [])) < 3:
            bad19.append(f"{p['product_id']}: 深采鞋 real_review_themes {len(p.get('real_review_themes', []))}<3")
    check(19, "provenance 归属", not bad19, "; ".join(bad19[:4]))

    # ============ 20. 主链路排序冒烟（真实调用确定性引擎，不再恒真占位） ============
    golden_profile = load("golden_requirement_profile.json")
    golden_constraints = constraints_with_profile(base_constraints(), golden_profile)
    smoke = run_pipeline(
        repo,
        DecisionContext("validator", "local_recompute"),
        golden_profile["source_input"],
        golden_profile,
        golden_constraints,
        emit=False,
    )
    top = smoke.get("scored", [])[:3]
    top_ids = [item["product_id"] for item in top]
    scores = [item.get("ranking_score") or 0 for item in top]
    ok20 = (
        smoke.get("funnel_counts") == [28, 12, 9, 6, 3]
        and top_ids[:1] == ["p-qc14e"]
        and set(top_ids) == {"p-qc14e", "p-kai1", "p-wow11"}
        and all(item.get("ranking_eligible") for item in top)
        and all(scores[i] >= scores[i + 1] for i in range(len(scores) - 1))
    )
    check(20, "主链路排序冒烟", ok20, f"Top3={top_ids}, scores={scores}, funnel={smoke.get('funnel_counts')}")

    # ============ 汇总 ============
    print("=" * 60)
    failed = 0
    for num, name, ok, detail in sorted(RESULTS):
        status = "PASS" if ok else "FAIL"
        line = f"[{status}] {num:02d}. {name}"
        if detail:
            line += f" — {detail[:160]}"
        print(line)
        if not ok:
            failed += 1
    print("=" * 60)
    print(f"{'ALL GREEN' if failed == 0 else f'{failed} FAILED'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
