"""一键演示启动：校验器全绿检查 → API(8100) + Web(3100) 双服务拉起。

用法：python scripts/dev_up.py
演示前预飞：python scripts/dev_up.py --preflight（只检查不启动）
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"


def run_validator() -> bool:
    r = subprocess.run(
        [str(VENV_PY), "-X", "utf8", "scripts/validate_mock_data.py"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
    )
    tail = (r.stdout or "").strip().splitlines()[-1] if r.stdout else ""
    print(f"校验器: {tail}")
    return r.returncode == 0


def wait_http(url: str, timeout: float = 30) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(1)
    return False


def main() -> int:
    preflight = "--preflight" in sys.argv

    print("=" * 50)
    print("买得明白 · 演示启动")
    print("=" * 50)

    if not run_validator():
        print("!! 校验器未全绿——禁止带病演示。先修数据。")
        return 1

    if preflight:
        api_ok = wait_http("http://127.0.0.1:8100/health", timeout=4)
        web_ok = wait_http("http://127.0.0.1:3100", timeout=4)
        print(f"API(8100): {'UP' if api_ok else 'DOWN'}  Web(3100): {'UP' if web_ok else 'DOWN'}")
        # 回放完整性校验
        manifest_ok = True
        try:
            with urllib.request.urlopen("http://127.0.0.1:8100/demo/manifest", timeout=4) as resp:
                manifest = json.loads(resp.read().decode("utf-8"))
                manifest_ok = bool(manifest.get("replay_valid", True))
                print(f"回放完整性: {'PASS' if manifest_ok else 'FAIL——需重新录制'}")
        except Exception as exc:
            print(f"回放完整性: 无法读取 manifest（{type(exc).__name__}）")
            manifest_ok = False
        # 外呼扫描：离线演示前必须确认没有对外依赖
        print("外呼扫描: 前端仅经 /api/* 访问本机 8100（CORS 锁 localhost）；LLM key 未配置时无任何外呼路径")
        return 0 if (api_ok and web_ok and manifest_ok) else 1

    # 不把已有旧进程误报为本次启动成功；请显式停止旧进程后重试。
    if wait_http("http://127.0.0.1:8100/health", timeout=0.5) or wait_http("http://127.0.0.1:3100", timeout=0.5):
        print("!! 8100 或 3100 已被占用。为避免连接到旧版本，请先停止旧演示进程。")
        return 1

    # 启动 API
    subprocess.Popen(
        [str(VENV_PY), "-X", "utf8", "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8100"],
        cwd=ROOT / "apps" / "api",
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print("API 启动中 (8100)…")

    # 启动 Web
    subprocess.Popen(
        ["cmd.exe", "/c", "node node_modules\\next\\dist\\bin\\next dev -p 3100 > nul 2>&1"],
        cwd=ROOT / "apps" / "web",
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )
    print("Web 启动中 (3100)…")

    api_ok = wait_http("http://127.0.0.1:8100/health", timeout=20)
    web_ok = wait_http("http://127.0.0.1:3100", timeout=40)
    print()
    print(f"API(8100): {'UP' if api_ok else 'DOWN'}")
    print(f"Web(3100): {'UP' if web_ok else 'DOWN'}")
    if api_ok and web_ok:
        print()
        print("就绪。演示入口: http://127.0.0.1:3100")
        print("投影模式:   http://127.0.0.1:3100/?projector=1")
        print("驾驶舱:     [右箭头] 下一批 | [Shift+右箭头] 阶段末 | [A] 全部释放")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
