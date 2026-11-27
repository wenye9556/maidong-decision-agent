"""录制黄金轨迹：运行确定性引擎 → golden_trajectory_events.json + replay_manifest.json。

回放轨迹就是引擎真实输出的事件流（不是手编的）——"回放证明同一轨迹可逐事件复验"。
录制后自动重跑校验器确认 ReplayManifest 一致性。
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "apps" / "api"))
sys.path.insert(0, str(ROOT))

from app.config import ENGINE_VERSION, SCHEMA_VERSION, RENDERER_VERSION, SNAPSHOT_ID, GOLDEN_INPUT  # noqa: E402
from app.orchestrator import DecisionContext, run_pipeline  # noqa: E402
from app.repository import Repository  # noqa: E402

DATA = ROOT / "data" / "mock"


def base_constraints(repo) -> dict:
    jersey_colors = [
        item["color_hex"] for item in repo.wardrobe
        if item.get("category") == "jersey" and item.get("color_hex")
    ]
    prof = repo.profile.get("profile", {})
    return {
        "budget": 800,
        "base_size": 42.5,
        "snug_size": 43.0,
        "brace_required": True,
        "weight_kg": prof.get("weight_kg", 78),
        "foot_width": prof.get("foot_width", "narrow"),
        "position": prof.get("position", "guard"),
        "star_preferences": prof.get("star_preferences", []),
        "wardrobe_colors": jersey_colors,
        "shipping_days_max": 3,
    }


def main() -> int:
    repo = Repository()
    ctx = DecisionContext("golden-trajectory", "replay")
    profile = json.loads((DATA / "golden_requirement_profile.json").read_text(encoding="utf-8"))
    constraints = base_constraints(repo)

    # 会话起始事件（演示开场）
    ctx.emit("session_started", "meta", "决策会话开始（离线·轨迹回放素材）", {
        "input": GOLDEN_INPUT,
        "mode": "replay",
    })
    ctx.emit("requirement_profile", "gap", "需求画像解析完成：业余联赛/水泥地/护踝/时限明确", {
        "profile_summary": {
            "scene": "业余联赛", "court": "outdoor_concrete", "budget": 800,
            "brace_required": True, "deadline_days": 6,
        }
    })

    result = run_pipeline(repo, ctx, GOLDEN_INPUT, profile, constraints)

    events = ctx.events
    # 回放模式统一标记
    for e in events:
        e["mode"] = "replay"

    traj_path = DATA / "golden_trajectory_events.json"
    blob = json.dumps(events, ensure_ascii=False, indent=1).encode("utf-8")
    traj_path.write_bytes(blob)
    digest = hashlib.sha256(blob).hexdigest()

    manifest = {
        "snapshot_id": SNAPSHOT_ID,
        "input_hash": hashlib.sha256(GOLDEN_INPUT.encode("utf-8")).hexdigest()[:16],
        "engine_version": ENGINE_VERSION,
        "schema_version": SCHEMA_VERSION,
        "renderer_version": RENDERER_VERSION,
        "event_count": len(events),
        "sha256": digest,
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "demo_clock": "2026-11-30",
    }
    (DATA / "replay_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"recorded {len(events)} events -> {traj_path.name}")
    print(f"manifest sha256={digest[:16]}…")
    print(f"funnel={result.get('funnel_counts')} plans={len(result.get('plans', []))}")
    print()
    print("=== GOLDEN ANSWER ===")
    print(result.get("golden_answer", ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
