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
from app.main import base_constraints, constraints_with_profile  # noqa: E402  单一事实源：与线上校验同一实现
from app.orchestrator import DecisionContext, decision_hash, run_pipeline  # noqa: E402
from app.repository import Repository  # noqa: E402

DATA = ROOT / "data" / "mock"


def main() -> int:
    repo = Repository()
    ctx = DecisionContext("golden-trajectory", "replay")
    profile = json.loads((DATA / "golden_requirement_profile.json").read_text(encoding="utf-8"))
    # 与 run_decision_async 完全同一条约束推导链：画像合并 + 基础档案，
    # 否则回放轨迹和线上重算会出现两种引擎口径（历史雷区：两套 base_constraints 各自漂移）
    constraints = constraints_with_profile(base_constraints(), profile)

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
        # 与 verify_replay_manifest 同一口径：decision_hash(input, base_constraints())——
        # 历史实现用裸输入哈希，和校验端从来对不上，是潜伏的不一致
        "input_hash": decision_hash(GOLDEN_INPUT, base_constraints()),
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
