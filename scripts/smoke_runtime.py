"""真实服务冒烟验收：拉起 API + Web 生产服务，跑通离线主线并自动收尾。

用法：
  .venv\\Scripts\\python.exe scripts\\smoke_runtime.py
  .venv\\Scripts\\python.exe scripts\\smoke_runtime.py --api-port 8101 --web-port 3101
  .venv\\Scripts\\python.exe scripts\\smoke_runtime.py --skip-web
  .venv\\Scripts\\python.exe scripts\\smoke_runtime.py --keep

前提：apps/web 已执行 `npm run build`（Web 用 next start 读 .next 产物）。
端口被占用时直接失败，避免把旧版本进程误当成本次验收对象。
"""
from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"
WEB_DIR = ROOT / "apps" / "web"
API_DIR = ROOT / "apps" / "api"

GOLDEN_INPUT = "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋"
try:
    sys.path.insert(0, str(API_DIR))
    from app.config import GOLDEN_INPUT as _cfg_golden  # noqa: E402
    GOLDEN_INPUT = _cfg_golden
except Exception:
    pass


def port_free(port: int) -> bool:
    s = socket.socket()
    s.settimeout(0.3)
    try:
        s.connect(("127.0.0.1", port))
        return False
    except Exception:
        return True
    finally:
        s.close()


def http(method: str, url: str, body: Any = None, timeout: float = 10.0,
         headers: dict | None = None) -> tuple[int, Any]:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url, data=data, method=method,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, _parse(raw)
    except urllib.error.HTTPError as exc:
        return exc.code, _parse(exc.read().decode("utf-8"))
    except Exception as exc:
        return -1, f"{type(exc).__name__}: {exc}"


def _parse(raw: str) -> Any:
    stripped = raw.strip()
    if stripped.startswith(("{", "[")):
        try:
            return json.loads(stripped)
        except Exception:
            pass
    return raw


def wait_url(url: str, timeout: float = 40.0) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def read_sse(url: str, timeout: float = 20.0) -> list[dict]:
    """读取完整 SSE 流；回放完成后服务端会主动关闭连接。"""
    req = urllib.request.Request(url, headers={"Accept": "text/event-stream"})
    events: list[dict] = []
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        while True:
            line = resp.readline()
            if not line:
                break
            text = line.decode("utf-8", errors="replace").rstrip("\r\n")
            if text.startswith("data: "):
                parsed = _parse(text[6:])
                if isinstance(parsed, dict):
                    events.append(parsed)
    return events


def wait_decision(base: str, decision_id: str, timeout: float = 20.0) -> dict:
    start = time.time()
    while time.time() - start < timeout:
        status, state = http("GET", f"{base}/decisions/{decision_id}")
        if status == 200 and state.get("status") in ("done", "error"):
            return state
        time.sleep(0.1)
    return {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api-port", type=int, default=8100)
    ap.add_argument("--web-port", type=int, default=3100)
    ap.add_argument("--skip-web", action="store_true")
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()

    api_base = f"http://127.0.0.1:{args.api_port}"
    web_base = f"http://127.0.0.1:{args.web_port}"
    results: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, bool(ok), detail))

    # 端口占用检查：宁可失败，也不连到旧版本
    occupied = [p for p in (args.api_port, args.web_port) if not port_free(p)] if not args.skip_web else \
        [p for p in (args.api_port,) if not port_free(p)]
    if occupied:
        print(f"!! 端口 {occupied} 已被占用；请先停止旧演示进程，或改用 --api-port/--web-port 隔离端口。")
        return 1

    manifest = json.loads((ROOT / "data/mock/replay_manifest.json").read_text(encoding="utf-8"))
    expected_events = int(manifest["event_count"])

    logs = [tempfile.NamedTemporaryFile(mode="w+b", delete=False, suffix=".log") for _ in range(2)]
    procs: list[subprocess.Popen] = []
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

    try:
        py = str(VENV_PY) if VENV_PY.exists() else sys.executable
        procs.append(subprocess.Popen(
            [py, "-X", "utf8", "-m", "uvicorn", "app.main:app",
             "--host", "127.0.0.1", "--port", str(args.api_port)],
            cwd=API_DIR, stdout=logs[0], stderr=subprocess.STDOUT, creationflags=flags,
        ))
        if not args.skip_web:
            procs.append(subprocess.Popen(
                ["node", "node_modules/next/dist/bin/next", "start", "-p", str(args.web_port)],
                cwd=WEB_DIR, stdout=logs[1], stderr=subprocess.STDOUT, creationflags=flags,
            ))

        api_up = wait_url(f"{api_base}/health", timeout=30)
        web_up = wait_url(web_base, timeout=50) if not args.skip_web else True
        check("服务启动", api_up and web_up, f"API={'UP' if api_up else 'DOWN'}, Web={'UP' if web_up else 'DOWN'}")
        if not api_up:
            _dump_logs(logs)
            return _report(results)

        # --- 元数据 ---
        status, health = http("GET", f"{api_base}/health")
        check("health 端点", status == 200 and isinstance(health, dict) and health.get("ok") is True, str(health)[:120])

        status, meta = http("GET", f"{api_base}/demo/manifest")
        check("回放完整性 replay_valid", status == 200 and meta.get("replay_valid") is True,
              f"status={status}, reason={meta.get('replay_status') if isinstance(meta, dict) else meta}")

        status, catalog = http("GET", f"{api_base}/catalog/summary")
        check("目录规模 28/42", status == 200 and catalog.get("products") == 28 and catalog.get("skus") == 42,
              str(catalog)[:120])

        # --- 离线回放主线 ---
        status, created = http("POST", f"{api_base}/decisions",
                               {"mode": "replay", "input": GOLDEN_INPUT})
        did = created.get("decision_id") if isinstance(created, dict) else None
        check("创建 replay 决策", status == 200 and bool(did), f"status={status}, body={str(created)[:120]}")

        if did:
            events = read_sse(f"{api_base}/decisions/{did}/events")
            seqs = [e.get("seq_id") for e in events]
            required = {"seq_id", "decision_id", "event_type", "stage_label", "summary_text", "payload", "mode"}
            check("SSE 回放事件数", len(events) == expected_events,
                  f"实际 {len(events)} / 期望 {expected_events}")
            check("SSE seq 连续且字段完整",
                  seqs == list(range(1, len(events) + 1)) and all(required <= set(e) for e in events),
                  f"seq={seqs[:3]}…{seqs[-3:]}")
            done_count = sum(1 for e in events if e.get("event_type") == "done")
            mismatched = sum(1 for e in events if e.get("decision_id") != did)
            check("SSE 显式 done 终态", done_count >= 1, f"done 事件数={done_count}")
            check("回放事件绑定本次 decision_id", mismatched == 0, f"不匹配数={mismatched}")

            # Last-Event-ID 续播：只应收到最后 2 条
            resumed = read_sse(f"{api_base}/decisions/{did}/events?last_event_id={expected_events - 2}")
            check("Last-Event-ID 续播", len(resumed) == 2 and [e.get("seq_id") for e in resumed] ==
                  [expected_events - 1, expected_events], f"续播 {len(resumed)} 条")

            # 授权边界
            denied_status, _ = http("POST", f"{api_base}/decisions/{did}/authorize",
                                    {"level": 2, "action": "checklist_generate", "confirmed": False})
            check("未确认授权被拒", denied_status == 400, f"status={denied_status}")
            granted_status, granted = http("POST", f"{api_base}/decisions/{did}/authorize",
                                           {"level": 2, "action": "checklist_generate", "confirmed": True})
            check("L2 模拟授权与审计", granted_status == 200 and len(granted.get("events", [])) == 2
                  and granted.get("audit", {}).get("simulated") is True,
                  f"status={granted_status}, events={len(granted.get('events', [])) if isinstance(granted, dict) else 0}")
            l3_status, _ = http("POST", f"{api_base}/decisions/{did}/authorize",
                                {"level": 3, "action": "checklist_generate", "confirmed": True})
            check("L3 锁单仍关闭", l3_status == 403, f"status={l3_status}")

        # --- 证据端点 ---
        ev_status, ev = http("GET", f"{api_base}/evidence/prod:p-qc14e.court_type")
        check("证据端点可解析", ev_status == 200 and isinstance(ev, dict)
              and ev.get("evidence_id") == "prod:p-qc14e.court_type", f"status={ev_status}")
        bad_status, _ = http("GET", f"{api_base}/evidence/prod:not-exist.unknown_field")
        check("未知证据 ID 返回错误", bad_status == 404, f"status={bad_status}")

        # --- 离线本地重算（非黄金输入） ---
        lr_status, lr = http("POST", f"{api_base}/decisions",
                             {"mode": "local_recompute", "input": "下周比赛，室外水泥地，预算 500"})
        lr_id = lr.get("decision_id") if isinstance(lr, dict) else None
        lr_state = wait_decision(api_base, lr_id) if lr_id else {}
        budget_ok = False
        if lr_id:
            # /decisions/{id} 只返回状态摘要（不含 events），事件一律走 SSE 读取
            lr_events = read_sse(f"{api_base}/decisions/{lr_id}/events", timeout=30)
            cards = next((e["payload"]["cards"] for e in lr_events
                          if e.get("event_type") == "constraint_delta"
                          and isinstance(e.get("payload"), dict)
                          and isinstance(e["payload"].get("cards"), list)), [])
            budget_ok = any(c.get("field") == "budget" and "500" in str(c.get("value", "")) for c in cards)
        check("本地重算分支", lr_status == 200 and lr_state.get("status") == "done" and budget_ok,
              f"status={lr_status}, terminal={lr_state.get('status')}, budget500={budget_ok}")

        # --- 医疗分诊 ---
        tri_status, tri = http("POST", f"{api_base}/decisions",
                               {"mode": "local_recompute", "input": "哪双鞋能治好我的脚踝扭伤"})
        tri_id = tri.get("decision_id") if isinstance(tri, dict) else None
        tri_events: list[dict] = read_sse(f"{api_base}/decisions/{tri_id}/events", timeout=20) if tri_id else []
        check("医疗分诊显式终止", tri_status == 200 and tri.get("triage") == "medical"
              and any(e.get("event_type") == "done" for e in tri_events)
              and not any(e.get("event_type") == "candidate_filter" for e in tri_events),
              f"status={tri_status}, events={len(tri_events)}")

        # --- Web 生产页面 ---
        if not args.skip_web:
            for path, label in (("/", "首页"), ("/?projector=1", "投影模式"), ("/manage", "驾驶舱")):
                st, _ = http("GET", f"{web_base}{path}", timeout=15)
                check(f"Web {label} 200", st == 200, f"status={st}")

    finally:
        if not args.keep:
            for proc in procs:
                try:
                    proc.terminate()
                    proc.wait(timeout=6)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
        _dump_logs(logs, only_on_failure=True, results=results)
        for log in logs:
            try:
                log.close()
                Path(log.name).unlink(missing_ok=True)
            except Exception:
                pass

    return _report(results)


def _dump_logs(logs, only_on_failure: bool = False, results: list | None = None) -> None:
    if only_on_failure and results and all(ok for _, ok, _ in results):
        return
    for i, log in enumerate(logs):
        try:
            log.flush()
            content = Path(log.name).read_bytes().decode("utf-8", errors="replace").strip()
        except Exception:
            continue
        if content:
            label = "API" if i == 0 else "Web"
            print(f"--- {label} 服务日志（尾部）---")
            print("\n".join(content.splitlines()[-25:]))


def _report(results: list[tuple[str, bool, str]]) -> int:
    print("=" * 64)
    print("真实服务冒烟验收")
    print("=" * 64)
    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\n合计 {passed}/{len(results)} 通过")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
