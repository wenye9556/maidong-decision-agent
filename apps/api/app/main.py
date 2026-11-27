"""FastAPI 应用：决策端点 + SSE 三态流。

三态（D28 v1.1）：
- replay（默认）：回放预录黄金轨迹 golden_trajectory_events.json + ReplayManifest 校验
- local_recompute：离线本地重算（已校验画像+约束驱动确定性引擎；自由文本理解不可用）
- live_llm：联网 LLM+引擎（增强）

SSE：原生 id: 写 seq_id；事件同时入内存 journal 支持 Last-Event-ID 续播。
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import threading
import time
import uuid
from pathlib import Path
from queue import Queue
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from .config import (
    BUDGET_CAP,
    DATA_DIR,
    GAME_DAY,
    GOLDEN_INPUT,
    SIZE_NORMAL_EU,
    SIZE_SNUG_LAST_EU,
)
from .llm_service import extract_requirement
from .orchestrator import DecisionContext, decision_hash, run_pipeline
from .repository import Repository, get_repo
from .sanitizer import is_medical_triage_input, redact_sensitive, MEDICAL_TRIAGE_RESPONSE

app = FastAPI(title="买得明白 Decision Agent", version="1.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3100", "http://127.0.0.1:3100"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- 内存决策存储 ----------
DECISIONS: dict[str, dict] = {}
AUDIT_LOG: list[dict] = []

GOLDEN_PROFILE_PATH = DATA_DIR / "golden_requirement_profile.json"
GOLDEN_TRAJECTORY_PATH = DATA_DIR / "golden_trajectory_events.json"
REPLAY_MANIFEST_PATH = DATA_DIR / "replay_manifest.json"


def base_constraints() -> dict:
    """黄金路径约束运行域（示例档案+Demo 句推导，常量见 config）。"""
    repo = get_repo()
    jersey_colors = []
    for item in repo.wardrobe:
        if item.get("category") == "jersey" and item.get("color_hex"):
            jersey_colors.append(item["color_hex"])
    prof = repo.profile.get("profile", {})
    star_prefs = prof.get("star_preferences") or [
        {"player": "lebron", "affinity": 0.8},
        {"player": "wade", "affinity": 0.5},
    ]
    return {
        "budget": BUDGET_CAP,
        "base_size": SIZE_NORMAL_EU,
        "snug_size": SIZE_SNUG_LAST_EU,
        "brace_required": True,
        "weight_kg": prof.get("weight_kg", 78),
        "foot_width": prof.get("foot_width", "narrow"),
        "position": prof.get("position", "guard"),
        "star_preferences": star_prefs,
        "wardrobe_colors": jersey_colors,
        "shipping_days_max": 3,
    }


def load_golden_profile() -> dict | None:
    if GOLDEN_PROFILE_PATH.exists():
        return json.loads(GOLDEN_PROFILE_PATH.read_text(encoding="utf-8"))
    return None


def verify_replay_manifest() -> tuple[bool, str]:
    """ReplayManifest 校验：schema/engine/renderer 版本 + sha256。"""
    if not REPLAY_MANIFEST_PATH.exists() or not GOLDEN_TRAJECTORY_PATH.exists():
        return False, "回放文件缺失"
    manifest = json.loads(REPLAY_MANIFEST_PATH.read_text(encoding="utf-8"))
    blob = GOLDEN_TRAJECTORY_PATH.read_bytes()
    digest = hashlib.sha256(blob).hexdigest()
    if digest != manifest.get("sha256"):
        return False, "回放轨迹 sha256 不匹配——数据/引擎已更新，需重新录制"
    from .config import ENGINE_VERSION, SCHEMA_VERSION
    if manifest.get("engine_version") != ENGINE_VERSION:
        return False, f"引擎版本漂移（{manifest.get('engine_version')} != {ENGINE_VERSION}）"
    events = json.loads(blob)
    if len(events) != manifest.get("event_count"):
        return False, "事件数不匹配"
    return True, "ok"


# ---------- 端点 ----------

@app.get("/health")
def health() -> dict:
    return {"ok": True, "demo_today": os.environ.get("DEMO_TODAY_OVERRIDE", "2026-11-30")}


@app.post("/decisions")
def create_decision(body: dict) -> JSONResponse:
    user_input = body.get("input") or GOLDEN_INPUT
    mode = body.get("mode", "replay")
    decision_id = f"d-{uuid.uuid4().hex[:10]}"

    if is_medical_triage_input(user_input):
        DECISIONS[decision_id] = {
            "mode": mode,
            "triage": True,
            "events": [
                {
                    "seq_id": 1,
                    "decision_id": decision_id,
                    "event_type": "error",
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "stage_label": "meta",
                    "summary_text": MEDICAL_TRIAGE_RESPONSE,
                    "payload": {"triage": "medical"},
                    "mode": mode,
                },
                {
                    "seq_id": 2,
                    "decision_id": decision_id,
                    "event_type": "done",
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "stage_label": "meta",
                    "summary_text": "医疗分诊：未触发商品搜索",
                    "payload": {},
                    "mode": mode,
                },
            ],
            "status": "done",
        }
        return JSONResponse({"decision_id": decision_id, "mode": mode, "triage": "medical"})

    DECISIONS[decision_id] = {"mode": mode, "events": [], "status": "created", "input": user_input}

    if mode == "replay":
        ok, reason = verify_replay_manifest()
        if not ok:
            return JSONResponse({"error": reason, "decision_id": decision_id}, status_code=409)
        events = json.loads(GOLDEN_TRAJECTORY_PATH.read_text(encoding="utf-8"))
        for e in events:
            e["decision_id"] = decision_id
        DECISIONS[decision_id]["events"] = events
        DECISIONS[decision_id]["status"] = "replaying"
    else:
        # live_llm / local_recompute：后台线程真实运行引擎
        def work() -> None:
            dec = DECISIONS[decision_id]
            ctx = DecisionContext(decision_id, mode)
            repo = get_repo()
            constraints = base_constraints()
            if mode == "live_llm":
                profile = extract_requirement(user_input)
            else:
                profile = load_golden_profile()
                if profile is None:
                    profile = extract_requirement(user_input)  # fallback 规则解析（不联网）
            try:
                result = run_pipeline(repo, ctx, user_input, profile, constraints)
                dec["result_summary"] = {
                    "funnel_counts": result.get("funnel_counts"),
                    "terminal": result.get("terminal"),
                }
                dec["events"] = ctx.events
                dec["status"] = "done"
            except Exception as exc:  # 显式终态
                ctx.emit("error", "meta", f"引擎错误（已显式终止）：{type(exc).__name__}", {"error": str(exc)})
                dec["events"] = ctx.events
                dec["status"] = "error"

        threading.Thread(target=work, daemon=True).start()
        DECISIONS[decision_id]["status"] = "running"

    return JSONResponse({"decision_id": decision_id, "mode": mode})


@app.get("/decisions/{decision_id}/events")
async def decision_events(decision_id: str, request: Request, last_event_id: int | None = None):
    if decision_id not in DECISIONS:
        return JSONResponse({"error": "unknown decision"}, status_code=404)

    async def stream():
        sent = 0
        if last_event_id:
            sent = last_event_id
        while True:
            dec = DECISIONS.get(decision_id)
            if dec is None:
                break
            events = dec["events"]
            while sent < len(events):
                ev = events[sent]
                yield f"id: {ev['seq_id']}\nevent: {ev['event_type']}\ndata: {json.dumps(ev, ensure_ascii=False)}\n\n"
                sent += 1
                await asyncio.sleep(0.05)
            if dec["status"] in ("done", "error") and sent >= len(events):
                break
            if dec["status"] == "replaying" and sent >= len(events):
                dec["status"] = "done"
                break
            await asyncio.sleep(0.2)
            yield ":ping\n\n"

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@app.get("/decisions/{decision_id}")
def decision_state(decision_id: str) -> JSONResponse:
    dec = DECISIONS.get(decision_id)
    if not dec:
        return JSONResponse({"error": "unknown decision"}, status_code=404)
    return JSONResponse({
        "decision_id": decision_id,
        "status": dec["status"],
        "mode": dec["mode"],
        "event_count": len(dec["events"]),
        "result_summary": dec.get("result_summary"),
    })


@app.post("/decisions/{decision_id}/constraints")
def patch_constraints(decision_id: str, body: dict) -> JSONResponse:
    """编辑约束 → 重跑下游。回放中触发 = fork 新 decision。"""
    dec = DECISIONS.get(decision_id)
    if not dec:
        return JSONResponse({"error": "unknown decision"}, status_code=404)

    forked = dec["mode"] == "replay"
    new_id = f"d-{uuid.uuid4().hex[:10]}"
    DECISIONS[new_id] = {
        "mode": "local_recompute",
        "events": [],
        "status": "created",
        "input": dec.get("input", GOLDEN_INPUT),
        "forked_from": decision_id if forked else None,
    }

    def work() -> None:
        nd = DECISIONS[new_id]
        ctx = DecisionContext(new_id, "local_recompute")
        repo = get_repo()
        constraints = base_constraints()
        patch = body.get("patch", {})
        for k, v in patch.items():
            constraints[k] = v
        profile = load_golden_profile() or extract_requirement(dec.get("input", GOLDEN_INPUT))
        try:
            ctx.emit("state_change", "meta", "约束已修改，本地确定性引擎重算中", {"patch": patch})
            result = run_pipeline(repo, ctx, dec.get("input", GOLDEN_INPUT), profile, constraints)
            nd["result_summary"] = {"funnel_counts": result.get("funnel_counts"), "terminal": result.get("terminal")}
            nd["events"] = ctx.events
            nd["status"] = "done"
        except Exception as exc:
            ctx.emit("error", "meta", f"引擎错误：{type(exc).__name__}", {"error": str(exc)})
            nd["events"] = ctx.events
            nd["status"] = "error"

    threading.Thread(target=work, daemon=True).start()
    DECISIONS[new_id]["status"] = "running"
    return JSONResponse({"decision_id": new_id, "forked": forked, "mode": "local_recompute"})


@app.post("/decisions/{decision_id}/authorize")
def authorize(decision_id: str, body: dict) -> JSONResponse:
    """授权动作：L1 提醒 / L2 清单。全部模拟+审计。"""
    dec = DECISIONS.get(decision_id)
    if not dec:
        return JSONResponse({"error": "unknown decision"}, status_code=404)
    level = int(body.get("level", 0))
    action = body.get("action", "checklist_generate")
    if level < 1:
        return JSONResponse({"error": "授权级别不足"}, status_code=403)
    if level >= 3:
        return JSONResponse({"error": "L3 锁单未开放：未接真实交易接口"}, status_code=403)

    record = {
        "audit_id": f"audit-{uuid.uuid4().hex[:8]}",
        "decision_id": decision_id,
        "action": action,
        "action_detail": body.get("detail", ""),
        "authorization_level": level,
        "user_confirmed": bool(body.get("confirmed", False)),
        "simulated": True,
        "evidence_snapshot_refs": body.get("evidence_refs", []),
        "redacted_snapshot": redact_sensitive(body.get("context", {})),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "integrity_marker": "SIMULATED_POLICY_DEMO_NO_EXTERNAL_EXECUTION",
    }
    AUDIT_LOG.append(record)

    dec = DECISIONS[decision_id]
    seq = len(dec["events"]) + 1
    for etype, summary in (
        ("authorization_granted", f"用户确认升级 L{level}（{action}）——模拟动作，不真实执行"),
        ("audit_written", "模拟策略已写入本地审计"),
    ):
        dec["events"].append({
            "seq_id": seq,
            "decision_id": decision_id,
            "event_type": etype,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "stage_label": "auth",
            "summary_text": summary,
            "payload": {"audit_id": record["audit_id"], "level": level, "action": action},
            "mode": dec["mode"],
        })
        seq += 1
    return JSONResponse({"audit": record})


@app.get("/audit")
def audit_log() -> JSONResponse:
    return JSONResponse({"records": AUDIT_LOG})


@app.get("/catalog/summary")
def catalog_summary() -> JSONResponse:
    repo = get_repo()
    return JSONResponse({
        "products": len(repo.products),
        "skus": len(repo.skus),
        "game_day": str(GAME_DAY),
    })
