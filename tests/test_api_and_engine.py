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
