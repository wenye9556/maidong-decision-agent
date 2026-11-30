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
import math
import os
import re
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
    DEMO_TODAY,
    ENGINE_VERSION,
    GAME_DAY,
    GOLDEN_INPUT,
    RENDERER_VERSION,
    SCHEMA_VERSION,
    SIZE_NORMAL_EU,
    SIZE_SNUG_LAST_EU,
    SNAPSHOT_ID,
)
from .evidence import resolve_evidence
from .llm_service import extract_requirement
from .orchestrator import DecisionContext, decision_hash, run_pipeline
from .repository import Repository, get_repo
from .sanitizer import is_medical_triage_input, redact_sensitive, MEDICAL_TRIAGE_RESPONSE, sanitize_event, sanitize_payload

app = FastAPI(title="买得明白 Decision Agent", version="1.3.0")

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


def _number_in_range(value: Any, low: float, high: float) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
        and low <= float(value) <= high
    )


def _int_in_range(value: Any, low: int, high: int) -> bool:
    return _number_in_range(value, low, high) and float(value).is_integer()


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
        "scene_intensity": prof.get("scene_intensity", "amateur_match"),
        "star_preferences": star_prefs,
        "wardrobe_colors": jersey_colors,
        "shipping_days_max": 3,
    }


def profile_for_input(user_input: str, mode: str) -> dict:
    """黄金输入使用已校验画像；其他离线输入只走本地规则，联网增强才允许 LLM 外呼。"""
    if mode != "live_llm" and user_input == GOLDEN_INPUT:
        return load_golden_profile() or extract_requirement(user_input, allow_network=False)
    return extract_requirement(user_input, allow_network=mode == "live_llm")


def parse_size_hint(raw: Any) -> float | None:
    """从自由文本尺码提示解析欧码（41 / 41码 / 穿41.5 / EU42）；非法或越界返回 None。"""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        value = float(raw)
        return value if 34 <= value <= 52 else None
    if not isinstance(raw, str):
        return None
    m = re.search(r"(\d{2}(?:\.5)?)", raw)
    if not m:
        return None
    value = float(m.group(1))
    if 34 <= value <= 52:
        return value
    return None


def constraints_with_profile(base: dict, profile: dict) -> dict:
    """将 LLM/规则抽取的硬约束合并进引擎；模型绝不直接写评分或过滤结果。"""
    constraints = dict(base)
    hard = profile.get("hard_constraints") or {}
    if isinstance(hard.get("budget"), (int, float)) and hard["budget"] > 0:
        constraints["budget"] = int(hard["budget"])
    if hard.get("court"):
        constraints["court"] = hard["court"]
    if hard.get("brace_required") is not None:
        constraints["brace_required"] = bool(hard["brace_required"])
    # 用户口头报的尺码优先于档案默认（档案只在没有尺码信息时兜底）
    size = parse_size_hint(hard.get("size_hint"))
    if size is not None:
        constraints["base_size"] = size
        constraints["snug_size"] = size + 0.5
    # 画像字段进引擎语境：位置影响 fit.position_match；场景强度决定 G4 稳定性门槛
    # （LLM 只产标签，全部映射是确定性代码）
    fields = profile.get("fields") or {}
    pos_node = fields.get("position") or {}
    if pos_node.get("value") in ("guard", "wing", "big"):
        constraints["position"] = pos_node["value"]
    scene_node = fields.get("scene_intensity") or {}
    if scene_node.get("value"):
        constraints["scene_intensity"] = scene_node["value"]
    deadline = hard.get("deadline_days")
    if isinstance(deadline, (int, float)):
        constraints["deadline_days"] = int(deadline)
        constraints["shipping_days_max"] = 1 if deadline <= 2 else min(3, max(1, int(deadline) - 2))
        constraints["max_breakin_sessions"] = 0 if deadline <= 2 else 2
    if hard.get("star_player"):
        raw_player = str(hard["star_player"]).strip().lower()
        aliases = {
            "詹姆斯": "lebron", "勒布朗": "lebron", "韦德": "wade", "库里": "curry",
            "欧文": "irving", "杜兰特": "durant", "哈登": "harden", "东契奇": "luka",
        }
        player = next((english for alias, english in aliases.items() if alias in raw_player), raw_player)
        if player:
            constraints["star_preferences"] = [{"player": player, "affinity": 0.8}]
    return constraints


def run_decision_async(
    decision_id: str,
    mode: str,
    patch: dict | None = None,
    profile_override: dict | None = None,
) -> None:
    """共享实时执行器：事件列表原地 journal，SSE 在运行中即可读取。"""
    dec = DECISIONS[decision_id]
    ctx = DecisionContext(decision_id, mode)
    dec["events"] = ctx.events
    try:
        user_input = dec.get("input", GOLDEN_INPUT)
        # 思考过程可视化（v2.2）：LLM 抽取需要 5—12 秒，期间必须让用户看到 Agent 在想什么，
        # 否则前端就是死寂。先出足迹，再开始昂贵的抽取调用。
        mode_label = {"live_llm": "联网·LLM 理解", "local_recompute": "本地规则解析", "replay": "回放"}[mode]
        ctx.emit(
            "thinking",
            "meta",
            f"收到。先看看你想干什么（{mode_label}）",
            {"phase": "understanding", "input_preview": user_input[:80]},
        )
        # fork 重算时沿用首次 LLM 抽取的画像——否则联网理解出的位置/场景会在编辑约束后静默退化回规则
        profile = profile_override or profile_for_input(user_input, mode)
        dec["profile"] = profile
        # 足迹事件立即持久化到 journal（SSE 是拉取式，worker 太快时第一帧可能被错过，
        # 所以决策级事件全部用 ctx.emit 落进 DECISIONS journal，不因运行速度丢失）
        if profile.get("fallback_used"):
            reason = str(profile.get("fallback_reason") or "")
            if reason == "offline_mode":
                fb_txt = "离线模式，我用本地规则理解——精细的说法可能抓不全，抽错了直接改卡片"
            elif reason == "key_missing":
                fb_txt = "联网理解没配密钥，降级到本地规则——有说错的地方直接改卡片"
            else:
                fb_txt = "联网理解刚才超时了，我先用本地规则顶上——抽错的地方直接改卡片，我再重算"
            ctx.emit("thinking", "meta", fb_txt, {"phase": "fallback_notice", "fallback_reason": reason})
        hard = profile.get("hard_constraints") or {}
        hard_bits = []
        if hard.get("budget"):
            hard_bits.append(f"预算 {hard['budget']}")
        size_hint = parse_size_hint(hard.get("size_hint"))
        if size_hint is not None:
            hard_bits.append(f"{size_hint:g} 码")
        if hard.get("court"):
            hard_bits.append("水泥地" if hard["court"] == "outdoor_concrete" else hard["court"])
        if hard.get("brace_required"):
            hard_bits.append("要戴护踝")
        if hard.get("deadline_days"):
            hard_bits.append(f"{hard['deadline_days']} 天倒计时")
        if hard_bits:
            ctx.emit(
                "thinking",
                "meta",
                "听明白了几个硬条件：" + "、".join(hard_bits) + "——先翻你衣橱，别急着推鞋",
                {"phase": "constraints_extracted", "hard": {k: hard.get(k) for k in ("budget", "court", "brace_required", "deadline_days", "size_hint")}},
            )
        constraints = constraints_with_profile(base_constraints(), profile)
        for key, value in (patch or {}).items():
            constraints[key] = value
        if patch:
            ctx.emit("state_change", "meta", "约束已修改，本地确定性引擎重算中", {"patch": patch})
        ctx.emit(
            "requirement_profile",
            "gap",
            "需求画像解析完成" + ("（本地规则回退）" if profile.get("fallback_used") else ""),
            {
                "profile": profile,
                "fallback_used": profile.get("fallback_used", False),
                "fallback_reason": profile.get("fallback_reason"),
            },
        )
        result = run_pipeline(get_repo(), ctx, user_input, profile, constraints)
        dec["result_summary"] = {"funnel_counts": result.get("funnel_counts"), "terminal": result.get("terminal")}
        dec["status"] = "done"
    except Exception as exc:
        ctx.emit("error", "meta", f"引擎错误（已显式终止）：{type(exc).__name__}", {"error_type": type(exc).__name__})
        ctx.emit("done", "meta", "决策已终止", {"terminal": "error"})
        dec["status"] = "error"


def load_golden_profile() -> dict | None:
    if GOLDEN_PROFILE_PATH.exists():
        return json.loads(GOLDEN_PROFILE_PATH.read_text(encoding="utf-8"))
    return None


def verify_replay_manifest() -> tuple[bool, str]:
    """回放完整性门禁：轨迹 sha256 + 全版本 + 快照/时钟 + 事件数 + 输入哈希。"""
    if not REPLAY_MANIFEST_PATH.exists() or not GOLDEN_TRAJECTORY_PATH.exists():
        return False, "回放文件缺失"
    manifest = json.loads(REPLAY_MANIFEST_PATH.read_text(encoding="utf-8"))
    blob = GOLDEN_TRAJECTORY_PATH.read_bytes()
    digest = hashlib.sha256(blob).hexdigest()
    if digest != manifest.get("sha256"):
        return False, "回放轨迹 sha256 不匹配——数据/引擎已更新，需重新录制"
    version_checks = (
        ("engine_version", ENGINE_VERSION),
        ("schema_version", SCHEMA_VERSION),
        ("renderer_version", RENDERER_VERSION),
        ("snapshot_id", SNAPSHOT_ID),
        ("demo_clock", str(DEMO_TODAY)),
    )
    for key, expected in version_checks:
        if manifest.get(key) != expected:
            return False, f"{key} 漂移（{manifest.get(key)} != {expected}）"
    events = json.loads(blob)
    if len(events) != manifest.get("event_count"):
        return False, "事件数不匹配"
    expected_input_hash = decision_hash(GOLDEN_INPUT, base_constraints())
    if manifest.get("input_hash") != expected_input_hash:
        return False, "黄金输入/基础约束哈希漂移——需重新录制"
    return True, "ok"


# ---------- 端点 ----------

@app.get("/health")
def health() -> dict:
    repo = get_repo()
    return {
        "ok": True,
        "demo_today": repo.meta["demo_today"],
        "snapshot_id": repo.meta["snapshot_id"],
        "captured_at": repo.meta["captured_at"],
        "llm_configured": bool(os.environ.get("LLM_API_KEY")),
        "engine_version": ENGINE_VERSION,
    }


@app.post("/decisions")
def create_decision(body: dict) -> JSONResponse:
    user_input = str(body.get("input") or GOLDEN_INPUT).strip()
    mode = body.get("mode", "replay")
    if mode not in ("replay", "local_recompute", "live_llm"):
        return JSONResponse({"error": "未知演示模式"}, status_code=400)
    if not user_input or len(user_input) > 1000:
        return JSONResponse({"error": "需求描述需为 1—1000 个字符"}, status_code=400)
    # 医疗分诊优先于模式绑定：任何模式下医疗输入都走分诊，不触发商品搜索（S10）
    if is_medical_triage_input(user_input):
        decision_id = f"d-{uuid.uuid4().hex[:10]}"
        DECISIONS[decision_id] = {
            "mode": mode,
            "triage": True,
            "input": user_input,
            "events": [
                {
                    "seq_id": 1,
                    "decision_id": decision_id,
                    "event_type": "error",
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "stage_label": "meta",
                    "summary_text": MEDICAL_TRIAGE_RESPONSE,
                    "payload": {"triage": "medical", "response": MEDICAL_TRIAGE_RESPONSE},
                    "mode": mode,
                },
                {
                    "seq_id": 2,
                    "decision_id": decision_id,
                    "event_type": "done",
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "stage_label": "meta",
                    "summary_text": "医疗分诊：未触发商品搜索",
                    "payload": {"terminal": "medical_triage"},
                    "mode": mode,
                },
            ],
            "status": "done",
        }
        return JSONResponse({"decision_id": decision_id, "mode": mode, "triage": "medical"})
    if mode == "replay" and user_input != GOLDEN_INPUT:
        return JSONResponse({"error": "轨迹回放只绑定黄金输入；编辑需求请选择离线重算或联网 LLM"}, status_code=409)
    decision_id = f"d-{uuid.uuid4().hex[:10]}"

    DECISIONS[decision_id] = {"mode": mode, "events": [], "status": "created", "input": user_input}

    if mode == "replay":
        ok, reason = verify_replay_manifest()
        if not ok:
            DECISIONS.pop(decision_id, None)
            return JSONResponse({"error": reason}, status_code=409)
        events = json.loads(GOLDEN_TRAJECTORY_PATH.read_text(encoding="utf-8"))
        DECISIONS[decision_id]["events"] = [
            sanitize_event({**event, "decision_id": decision_id})
            for event in events
        ]
        DECISIONS[decision_id]["status"] = "replaying"
    else:
        threading.Thread(target=run_decision_async, args=(decision_id, mode), daemon=True).start()
        DECISIONS[decision_id]["status"] = "running"

    return JSONResponse({"decision_id": decision_id, "mode": mode})


@app.get("/decisions/{decision_id}/events")
async def decision_events(decision_id: str, request: Request, last_event_id: int | None = None):
    if decision_id not in DECISIONS:
        return JSONResponse({"error": "unknown decision"}, status_code=404)

    async def stream():
        resume_from = last_event_id
        if resume_from is None and request.headers.get("last-event-id"):
            try:
                resume_from = int(request.headers["last-event-id"])
            except ValueError:
                resume_from = 0
        sent = max(0, min(resume_from or 0, len(DECISIONS[decision_id]["events"])))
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

    patch = body.get("patch", {})
    if not isinstance(patch, dict) or not patch:
        return JSONResponse({"error": "patch 必须是非空对象"}, status_code=400)
    allowed = {
        "budget", "brace_required", "wardrobe_tread_override", "shipping_days_max",
        "court", "foot_width", "weight_kg", "max_breakin_sessions",
        "base_size", "position",
    }
    if any(key not in allowed for key in patch):
        return JSONResponse({"error": "包含不支持的约束字段", "allowed": sorted(allowed)}, status_code=400)
    if "base_size" in patch and not _number_in_range(patch["base_size"], 34, 52):
        return JSONResponse({"error": "鞋码需在 34—52 之间"}, status_code=400)
    if "weight_kg" in patch and not _number_in_range(patch["weight_kg"], 40, 150):
        return JSONResponse({"error": "体重需在 40—150kg 之间"}, status_code=400)
    if "position" in patch and patch["position"] not in ("guard", "wing", "big", "unknown"):
        return JSONResponse({"error": "未知位置类型"}, status_code=400)
    if "budget" in patch and not _number_in_range(patch["budget"], 100, 100000):
        return JSONResponse({"error": "预算需在 100—100000 之间"}, status_code=400)
    if "wardrobe_tread_override" in patch and not _number_in_range(patch["wardrobe_tread_override"], 0, 100):
        return JSONResponse({"error": "胎纹百分比需在 0—100 之间"}, status_code=400)
    if "shipping_days_max" in patch and not _int_in_range(patch["shipping_days_max"], 1, 30):
        return JSONResponse({"error": "物流上限需为 1—30 天的整数"}, status_code=400)
    if "max_breakin_sessions" in patch and not _int_in_range(patch["max_breakin_sessions"], 0, 10):
        return JSONResponse({"error": "磨合上限需为 0—10 次的整数"}, status_code=400)
    if "foot_width" in patch and patch["foot_width"] not in ("narrow", "normal", "wide"):
        return JSONResponse({"error": "未知脚型宽度"}, status_code=400)
    if "brace_required" in patch and not isinstance(patch["brace_required"], bool):
        return JSONResponse({"error": "护踝约束必须是布尔值"}, status_code=400)
    if "court" in patch and patch["court"] not in ("indoor", "outdoor_concrete", "outdoor_plastic"):
        return JSONResponse({"error": "未知场地类型"}, status_code=400)

    # 尺码联动：改 base_size 未给 snug_size 时按 +0.5 推导（偏窄楦大半码的档案规则）
    if "base_size" in patch:
        patch = dict(patch)
        patch.setdefault("snug_size", float(patch["base_size"]) + 0.5)

    forked = dec["mode"] == "replay"
    new_id = f"d-{uuid.uuid4().hex[:10]}"
    # 补丁沿 fork 链累积合并：第二次编辑不能静默丢掉第一次的修改（历史 bug：patch 整体覆盖）
    merged_patch = {**(dec.get("patch") or {}), **patch}
    # fork 沿用原决策的运行模式与已抽取画像：联网理解出的位置/场景不因编辑约束而退化
    carry_mode = dec["mode"] if dec["mode"] in ("live_llm", "local_recompute") else "local_recompute"
    DECISIONS[new_id] = {
        "mode": carry_mode,
        "events": [],
        "status": "running",
        "input": dec.get("input", GOLDEN_INPUT),
        "forked_from": decision_id,
        "patch": merged_patch,
    }
    threading.Thread(
        target=run_decision_async,
        args=(new_id, carry_mode, merged_patch, dec.get("profile")),
        daemon=True,
    ).start()
    return JSONResponse({"decision_id": new_id, "forked": forked, "mode": carry_mode})


# ---------- 自由文本插话：LLM/规则重抽取 → 约束补丁 ----------

FAST_INTENT_RULES = (
    # (正则, patch 键, 值)。数字类意图一律交给抽取链路，这里只兜底非数字意图。
    (re.compile(r"不想磨合|零磨合|马上穿|直接打"), {"max_breakin_sessions": 0}),
    (re.compile(r"不戴护踝|不用护踝|摘了护踝|没有护踝"), {"brace_required": False}),
    # 衣橱缺口的用户事实确认：胎纹健康 → 不该买分支；磨平 → 确认缺口
    (re.compile(r"胎纹.{0,4}(健康|还行|还好|没事)|旧鞋.{0,4}(能穿|还能打)"), {"wardrobe_tread_override": 80}),
    (re.compile(r"(确实|真的).{0,4}磨平|磨平|打滑"), {"wardrobe_tread_override": 10}),
)

HARD_TO_PATCH_KEYS = ("budget", "court", "deadline_days", "brace_required", "size_hint")


def interrupt_patch_from_text(text: str, allow_network: bool, current_budget: float | None) -> dict:
    """自由插话 → 引擎约束补丁。抽取层概率化，补丁键值全部走确定性映射。"""
    patch: dict[str, Any] = {}
    profile = extract_requirement(text, allow_network=allow_network)
    hard = profile.get("hard_constraints") or {}

    if isinstance(hard.get("budget"), (int, float)) and hard["budget"] > 0:
        patch["budget"] = int(hard["budget"])
    size = parse_size_hint(hard.get("size_hint"))
    if size is not None:
        patch["base_size"] = size
    if hard.get("court") in ("indoor", "outdoor_concrete", "outdoor_plastic"):
        patch["court"] = hard["court"]
    if isinstance(hard.get("brace_required"), bool):
        patch["brace_required"] = hard["brace_required"]
    deadline = hard.get("deadline_days")
    if isinstance(deadline, (int, float)) and deadline > 0:
        patch["shipping_days_max"] = 1 if deadline <= 2 else min(3, max(1, int(deadline) - 2))
        patch["max_breakin_sessions"] = 0 if deadline <= 2 else 2

    # 画像字段 → 约束语境（位置/脚型/体重走确定性映射，不由模型直写）
    fields = profile.get("fields") or {}
    pos = (fields.get("position") or {}).get("value")
    if pos in ("guard", "wing", "big"):
        patch["position"] = pos
    body = (fields.get("body_condition") or {}).get("value") or []
    if "wide_foot" in body:
        patch["foot_width"] = "wide"
    elif "narrow_foot" in body:
        patch["foot_width"] = "narrow"

    # 无数字的模糊压价：按当前预算降一档（每档 150），而不是写死 450
    if "budget" not in patch and re.search(r"太贵|便宜点|超预算|钱不够|预算.*(降|减)", text):
        base = float(current_budget) if isinstance(current_budget, (int, float)) else 800.0
        patch["budget"] = max(100, int(base) - 150)
    for pattern, extra in FAST_INTENT_RULES:
        if pattern.search(text):
            patch.update(extra)
    return patch


@app.post("/decisions/{decision_id}/interrupt")
def interrupt_decision(decision_id: str, body: dict) -> JSONResponse:
    """自由文本插话：能抽出约束就 fork 重算；抽不出就诚实说清楚——绝不假装听懂。"""
    dec = DECISIONS.get(decision_id)
    if not dec:
        return JSONResponse({"error": "unknown decision"}, status_code=404)
    text = str(body.get("text") or "").strip()
    if not text or len(text) > 1000:
        return JSONResponse({"error": "插话需为 1—1000 个字符"}, status_code=400)

    allow_network = dec["mode"] == "live_llm"
    # 用原画像里的预算做「太贵了」的降档基准
    base = constraints_with_profile(base_constraints(), dec.get("profile") or {})
    patch = interrupt_patch_from_text(text, allow_network, base.get("budget"))

    if not patch:
        return JSONResponse({
            "action": "clarify",
            "message": "这句我没听出要改什么——我听得懂这些说法：「太贵了」「预算 500」「我穿 41 码」「打室内木地板」「不想磨合」「不戴护踝」「明天就要」。或者直接点上面的卡片改。",
        })

    if "base_size" in patch:
        patch = dict(patch)
        patch.setdefault("snug_size", float(patch["base_size"]) + 0.5)

    new_id = f"d-{uuid.uuid4().hex[:10]}"
    merged_patch = {**(dec.get("patch") or {}), **patch}
    carry_mode = dec["mode"] if dec["mode"] in ("live_llm", "local_recompute") else "local_recompute"
    DECISIONS[new_id] = {
        "mode": carry_mode,
        "events": [],
        "status": "running",
        "input": dec.get("input", GOLDEN_INPUT),
        "forked_from": decision_id,
        "patch": merged_patch,
    }
    threading.Thread(
        target=run_decision_async,
        args=(new_id, carry_mode, merged_patch, dec.get("profile")),
        daemon=True,
    ).start()
    return JSONResponse({
        "action": "recompute",
        "decision_id": new_id,
        "mode": carry_mode,
        "patch_applied": patch,
    })


@app.post("/decisions/{decision_id}/authorize")
def authorize(decision_id: str, body: dict) -> JSONResponse:
    """授权动作：L1 提醒 / L2 清单。全部模拟+审计。"""
    dec = DECISIONS.get(decision_id)
    if not dec:
        return JSONResponse({"error": "unknown decision"}, status_code=404)
    raw_level = body.get("level", 0)
    if (
        not isinstance(raw_level, (int, float))
        or isinstance(raw_level, bool)
        or not math.isfinite(float(raw_level))
        or float(raw_level) != int(raw_level)
    ):
        return JSONResponse({"error": "授权级别必须是 L1/L2 整数"}, status_code=400)
    level = int(raw_level)
    action = body.get("action", "checklist_generate")
    detail = body.get("detail", "")
    evidence_refs = body.get("evidence_refs", [])
    context = body.get("context", {})
    if body.get("confirmed") is not True:
        return JSONResponse({"error": "必须显式确认授权，禁止默认或隐式升级"}, status_code=400)
    if level < 1:
        return JSONResponse({"error": "授权级别不足"}, status_code=403)
    if level >= 3:
        return JSONResponse({"error": "L3 锁单未开放：未接真实交易接口"}, status_code=403)
    if not isinstance(action, str) or not isinstance(detail, str) or len(detail) > 1000:
        return JSONResponse({"error": "action/detail 类型或长度非法"}, status_code=400)
    if not isinstance(evidence_refs, list) or len(evidence_refs) > 20 or any(not isinstance(ref, str) for ref in evidence_refs):
        return JSONResponse({"error": "evidence_refs 必须是至多 20 个字符串"}, status_code=400)
    if not isinstance(context, dict):
        return JSONResponse({"error": "context 必须是对象"}, status_code=400)
    if dec.get("status") in ("created", "running"):
        return JSONResponse({"error": "决策尚未完成，暂不能授权"}, status_code=409)
    expected_action = {1: "alert_create", 2: "checklist_generate"}.get(level)
    if action != expected_action:
        return JSONResponse({"error": f"L{level} 仅允许 {expected_action}"}, status_code=400)
    if any(e.get("event_type") == "authorization_granted" for e in dec["events"]):
        return JSONResponse({"error": "该决策已完成一次模拟授权；如需变更请重新决策"}, status_code=409)

    record = {
        "audit_id": f"audit-{uuid.uuid4().hex[:8]}",
        "decision_id": decision_id,
        "action": action,
        "action_detail": detail,
        "authorization_level": level,
        "user_confirmed": True,
        "simulated": True,
        "evidence_snapshot_refs": evidence_refs,
        "redacted_snapshot": redact_sensitive(context),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "integrity_marker": "SIMULATED_POLICY_DEMO_NO_EXTERNAL_EXECUTION",
    }
    clean_record, _hits = sanitize_payload(record)
    AUDIT_LOG.append(clean_record)

    dec = DECISIONS[decision_id]
    seq = len(dec["events"]) + 1
    new_events = []
    for etype, summary in (
        ("authorization_granted", f"用户确认升级 L{level}（{action}）——模拟动作，不真实执行"),
        ("audit_written", "模拟策略已写入本地审计"),
    ):
        event = {
            "seq_id": seq,
            "decision_id": decision_id,
            "event_type": etype,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "stage_label": "auth",
            "summary_text": summary,
            "payload": clean_record,
            "mode": dec["mode"],
        }
        clean_event = sanitize_event(event)
        dec["events"].append(clean_event)
        new_events.append(clean_event)
        seq += 1
    return JSONResponse({"audit": clean_record, "events": new_events})


@app.get("/evidence/{evidence_id:path}")
def evidence_detail(evidence_id: str) -> JSONResponse:
    try:
        return JSONResponse(resolve_evidence(get_repo(), evidence_id))
    except ValueError:
        return JSONResponse({"error": "unknown evidence_id"}, status_code=404)


@app.get("/demo/manifest")
def demo_manifest() -> JSONResponse:
    repo = get_repo()
    replay_ok, replay_reason = verify_replay_manifest()
    return JSONResponse({
        **repo.meta,
        "replay_valid": replay_ok,
        "replay_status": replay_reason,
        "catalog": {"products": len(repo.products), "skus": len(repo.skus)},
    })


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
