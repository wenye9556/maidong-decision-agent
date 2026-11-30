from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.evidence import resolve_evidence
from app.llm_service import chat_completions_url, extract_requirement
from app.main import DECISIONS, app, base_constraints, constraints_with_profile
from app.orchestrator import DecisionContext, run_pipeline
from app.pricing import evaluate_price
from app.repository import Repository
from app.wardrobe import evaluate_wardrobe

client = TestClient(app)


def test_chat_url_does_not_duplicate_v1():
    assert chat_completions_url("https://eazydata.org/v1") == "https://eazydata.org/v1/chat/completions"
    assert chat_completions_url("https://eazydata.org/v1/") == "https://eazydata.org/v1/chat/completions"
    assert chat_completions_url("https://api.deepseek.com") == "https://api.deepseek.com/v1/chat/completions"


def test_offline_extraction_never_requires_network():
    profile = extract_requirement("明天室内比赛，预算 500", allow_network=False)
    assert profile["fallback_used"] is True
    assert profile["fallback_reason"] == "offline_mode"
    assert profile["hard_constraints"]["budget"] == 500


def test_extracted_hard_constraints_reach_engine_domain():
    profile = extract_requirement("明天室内比赛，预算 500", allow_network=False)
    constraints = constraints_with_profile(base_constraints(), profile)
    assert constraints["budget"] == 500
    assert constraints["shipping_days_max"] == 1
    assert constraints["max_breakin_sessions"] == 0


def test_no_purchase_and_needs_info_are_explicit_done_terminals():
    repo = Repository()
    profile = json.loads((ROOT / "data/mock/golden_requirement_profile.json").read_text(encoding="utf-8"))
    constraints = base_constraints()
    constraints["wardrobe_tread_override"] = 80
    ctx = DecisionContext("test-no-buy", "local_recompute")
    result = run_pipeline(repo, ctx, "test", profile, constraints)
    assert result["terminal"] == "no_purchase_needed"
    assert ctx.events[-1]["event_type"] == "done"
    assert not any(e["event_type"] == "candidate_filter" for e in ctx.events)

    missing = evaluate_wardrobe([{"category": "basketball_shoes", "item_id": "old", "name": "旧鞋"}])
    assert missing["status"] == "needs_info"


def test_price_does_not_invent_wait_prediction_and_blocks_late_arrival():
    sku = {"sku_id": "test", "list_price": 800, "shipping_days": 3, "coupon_rule_ids": []}
    series = [{"day_offset": -1, "final_price": 600}, {"day_offset": 0, "final_price": 800}]
    quote = evaluate_price(sku, [], series, "synthetic_series", 6, 0, 2)
    assert quote["timing_advice"] == "HOLD_REVIEW"
    late = evaluate_price(sku, [], series, "synthetic_series", 2, 1, 2)
    assert late["timing_advice"] == "NO_TIME"


def test_evidence_resolver_returns_actual_provenance():
    record = resolve_evidence(Repository(), "prod:p-qc14e.torsion_support")
    assert record["provenance"] == "official_snapshot"
    assert record["raw_value"] is True


def test_every_golden_evidence_id_is_resolvable():
    events = json.loads((ROOT / "data/mock/golden_trajectory_events.json").read_text(encoding="utf-8"))
    ids: set[str] = set()

    def walk(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key == "evidence_ids" and isinstance(item, list):
                    ids.update(str(evidence_id) for evidence_id in item)
                else:
                    walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(events)
    assert len(ids) >= 10
    repo = Repository()
    for evidence_id in sorted(ids):
        assert resolve_evidence(repo, evidence_id)["evidence_id"] == evidence_id


def test_replay_rejects_unrelated_input():
    response = client.post("/decisions", json={"mode": "replay", "input": "完全不同的需求"})
    assert response.status_code == 409
    assert "离线重算" in response.json()["error"]


def test_local_decision_uses_non_golden_budget():
    response = client.post("/decisions", json={"mode": "local_recompute", "input": "下周比赛，室外水泥地，预算 500"})
    assert response.status_code == 200
    decision_id = response.json()["decision_id"]
    deadline = time.time() + 5
    while time.time() < deadline:
        state = client.get(f"/decisions/{decision_id}").json()
        if state["status"] in ("done", "error"):
            break
        time.sleep(0.05)
    assert state["status"] == "done"
    cards = next(e for e in DECISIONS[decision_id]["events"] if e["event_type"] == "constraint_delta")["payload"]["cards"]
    assert next(c for c in cards if c["field"] == "budget")["value"] == "¥500"


def test_authorization_requires_confirmation_and_returns_events():
    created = client.post("/decisions", json={"mode": "replay", "input": "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋"})
    decision_id = created.json()["decision_id"]
    denied = client.post(f"/decisions/{decision_id}/authorize", json={"level": 2, "action": "checklist_generate", "confirmed": False})
    assert denied.status_code == 400
    granted = client.post(f"/decisions/{decision_id}/authorize", json={"level": 2, "action": "checklist_generate", "confirmed": True})
    assert granted.status_code == 200
    assert len(granted.json()["events"]) == 2
    assert granted.json()["audit"]["simulated"] is True


def test_patch_validation_and_evidence_endpoint():
    created = client.post("/decisions", json={"mode": "replay", "input": "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋"})
    decision_id = created.json()["decision_id"]
    invalid = client.post(f"/decisions/{decision_id}/constraints", json={"patch": {"unknown": 1}})
    assert invalid.status_code == 400
    evidence = client.get("/evidence/prod:p-qc14e.court_type")
    assert evidence.status_code == 200
    assert evidence.json()["evidence_id"] == "prod:p-qc14e.court_type"


# ---------------------------------------------------------------------------
# 确定性引擎数据卫生 / 诚信 / 契约一致性回归（本轮加固）
# ---------------------------------------------------------------------------

def test_claim_polarity_follows_contract_enum_and_coupon_math_is_valid():
    from app.llm_service import CLAIM_POLARITIES, validate_claims

    assert "uncertain" in CLAIM_POLARITIES
    assert "unknown" not in CLAIM_POLARITIES
    valid_ids = {"sku:s.final_price", "rule:coupon_math", "rev:p.conflict"}
    good = [{
        "statement": "到手 ¥440",
        "evidence_ids": ["sku:s.final_price", "rule:coupon_math"],
        "polarity": "uncertain",
        "claim_type": "price",
    }]
    passed, dropped = validate_claims(good, valid_ids)
    assert len(passed) == 1 and not dropped, "合法冲突极性 uncertain 与 rule:coupon_math 不应被剥离"

    legacy = [{**good[0], "polarity": "unknown"}]
    passed2, dropped2 = validate_claims(legacy, valid_ids)
    assert not passed2 and len(dropped2) == 1, "契约外的 unknown 极性必须拦截"


def test_dirty_level_enum_is_not_scored():
    from app.scoring import level_to_score

    assert level_to_score("garbage") is None
    assert level_to_score(None) is None
    assert level_to_score("unknown") is None
    assert level_to_score("high") == 10.0
    assert level_to_score("MEDIUM") == 6.0


def test_weight_overrides_ignore_non_finite_values():
    from app.scoring import resolve_weights

    profile = {"weight_prior": "regular", "fields": {}}
    base = resolve_weights(profile)
    dirty = resolve_weights(profile, {
        "price": float("nan"),
        "performance": float("inf"),
        "fit": "not-a-number",
        "reputation": True,
    })
    assert dirty == base, "脏覆盖应被忽略而不是抛异常或污染权重"


def test_zero_valued_performance_attributes_are_preserved():
    from app.subscores import performance_subscores

    scores = performance_subscores({
        "dusty_court_traction": 0,
        "outsole_durability": 0,
        "dirt_resistance": 0,
    })
    assert scores["dusty_traction"] == 0.0
    assert scores["outsole_durability"] == 0.0
    assert scores["dirt_resistance"] == 0.0
    assert performance_subscores({})["dusty_traction"] is None


def test_invalid_hex_and_mixed_negative_tags_do_not_raise():
    from app.subscores import aesthetics_subscores, reputation_subscores

    res = aesthetics_subscores(
        {"colorway_heat": 8, "versatility": 7, "style_match_score": 6},
        {"colorway_hex": ["ZZZZZZ", "###", None]},
        {"wardrobe_colors": ["#ff0000"]},
    )
    assert res["wardrobe_match"] in (5.5, 8.5, None)

    reps = reputation_subscores([
        {"source": "user", "sentiment": "positive", "profile_match": True,
         "negative_tags": ["dirty-string", {"severity": "high"}]},
        {"source": "user", "sentiment": "negative", "profile_match": False,
         "negative_tags": [{"severity": "high"}]},
    ])
    assert reps["negative_severity"] < 9.0, "混合脏 tag 不应让 high 严重度统计整段丢失"


def test_wardrobe_picks_worst_shoe_and_unknown_feel_needs_info():
    def shoe(item_id, tread, feel="good"):
        return {
            "item_id": item_id, "category": "basketball_shoes", "name": item_id,
            "outsole_tread_remaining_pct": tread, "wearing_feel": feel,
        }

    worst = evaluate_wardrobe([shoe("a", 80), shoe("b", 10)])
    assert worst["status"] == "purchase_needed"
    assert worst["evidence_ids"] == ["ward:b.outsole_tread"]

    all_healthy = evaluate_wardrobe([shoe("a", 90), shoe("b", 65)])
    assert all_healthy["status"] == "no_purchase_needed"

    unknown_feel = evaluate_wardrobe([shoe("a", 40, "mystery")])
    assert unknown_feel["status"] == "needs_info", "未知感受不能推断为「感受差，该买」"

    dirty_tread = evaluate_wardrobe([shoe("a", "not-a-number")])
    assert dirty_tread["status"] == "needs_info"


def test_pricing_handles_zero_series_min_without_division_error():
    sku = {"sku_id": "t", "list_price": 800, "shipping_days": 2, "coupon_rule_ids": []}
    quote = evaluate_price(sku, [], [{"day_offset": 0, "final_price": 0}],
                           "synthetic_series", 6, 0, 2)
    assert quote["series_min_final"] == 0
    assert quote["final_vs_series_min"] is None
    assert quote["timing_advice"] == "HOLD_REVIEW"


def test_coupons_ignore_duplicate_rules_and_invalid_amounts():
    from app.coupons import best_final_price

    sku = {"sku_id": "s", "list_price": 500, "platform": "tmall",
           "category": "basketball_shoes", "store_id": "x"}
    rule = {"rule_id": "c1", "label": "券", "scope": "platform", "platform": "tmall",
            "amount": 50, "threshold": 0, "stackable": True}
    price, used = best_final_price(sku, [rule, dict(rule)])
    assert price == 450 and len(used) == 1, "重复 rule_id 不能叠加两次"

    bad = {**rule, "rule_id": "c2", "amount": -100}
    price2, used2 = best_final_price(sku, [bad])
    assert price2 == 500 and used2 == [], "非法金额券必须忽略"


def test_performance_claim_is_honest_and_all_claims_pass_validation():
    from app.llm_service import validate_claims
    from app.reporting import build_claims

    def make_ev():
        return {
            "best_sku": {"sku_id": "s-test", "shipping_days": 2},
            "price_quote": {
                "list_price": 800, "final_price": 600, "is_conditional": False,
                "coupon_breakdown": [],
                "timing_inputs": {
                    "price_position": "序列内最低", "arrival_buffer_days": 3,
                    "stock_at_snapshot": 2,
                },
            },
            "review_summary": {"conflict_pairs": []},
        }

    base_product = {"product_id": "p-test"}
    missing = build_claims(make_ev(), base_product, {})
    perf_missing = next(c for c in missing if c["claim_type"] == "performance")
    assert "None" not in perf_missing["statement"]
    assert perf_missing["polarity"] == "neutral"

    low = build_claims(make_ev(), {**base_product, "dusty_court_traction": 2,
                                   "outsole_durability": 3, "lateral_stability": "high"}, {})
    assert next(c for c in low if c["claim_type"] == "performance")["polarity"] == "negative"

    high = build_claims(make_ev(), {**base_product, "dusty_court_traction": 9,
                                    "outsole_durability": 8, "lateral_stability": "high"}, {})
    perf_high = next(c for c in high if c["claim_type"] == "performance")
    assert perf_high["polarity"] == "positive"

    valid_ids = {eid for c in high for eid in c["evidence_ids"]}
    passed, dropped = validate_claims(high, valid_ids)
    assert len(passed) == len(high) and not dropped, "生成的 claims 必须能全部通过自身校验"


def test_review_themes_ranked_by_frequency():
    from app.reporting import summarize_reviews

    reviews = [
        {"source": "user", "text": "", "positive_tags": [{"tag": "抓地"}, {"tag": "缓震"}], "negative_tags": []},
        {"source": "user", "text": "", "positive_tags": [{"tag": "抓地"}], "negative_tags": [{"tag": "闷脚"}]},
        {"source": "user", "text": "", "positive_tags": [{"tag": "缓震"}], "negative_tags": [{"tag": "闷脚"}]},
        {"source": "user", "text": "", "positive_tags": [{"tag": "缓震"}], "negative_tags": []},
    ]
    summary = summarize_reviews(reviews)
    assert summary["top_positive_themes"][0] == "缓震", "应按频次而非首次出现顺序"
    assert summary["top_negative_themes"][0] == "闷脚"
