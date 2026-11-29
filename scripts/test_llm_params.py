"""测试 deepseek-3.2 推理控制参数，找最短可行延迟。"""
import json
import os
import time
from pathlib import Path

import httpx

for line in Path("apps/api/.env").read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.startswith("#"):
        k, _, v = line.partition("=")
        os.environ.setdefault(k.strip(), v.strip())

key = os.environ["LLM_API_KEY"]
base = os.environ["LLM_BASE_URL"]
model = os.environ["LLM_MODEL"]

SIMPLE_PROMPT = """抽取用户信息为 JSON。只输出 JSON，不要其他内容。
字段: scene_intensity(casual/regular/amateur_match/league/null), position(guard/wing/big/null),
price_sensitivity(low/medium/high/null), budget(数字/null), court(indoor/outdoor_concrete/null),
brace_required(true/false/null), ankle_injury(true/false/null)
每个字段带 confidence(0-1)。"""

variants = [
    ("baseline_json_object", {"response_format": {"type": "json_object"}}),
    ("no_response_format", {}),
    ("reasoning_low", {"reasoning_effort": "low"}),
    ("reasoning_none", {"reasoning_effort": "none"}),
    ("thinking_off", {"thinking": {"type": "disabled"}}),
]

user_input = "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，帮我看看买不买新鞋"

for name, extra in variants:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SIMPLE_PROMPT},
            {"role": "user", "content": user_input},
        ],
        "temperature": 0.1,
        "max_tokens": 900,
        **extra,
    }
    t0 = time.time()
    try:
        r = httpx.post(
            f"{base}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json=payload,
            timeout=30,
        )
        dt = time.time() - t0
        if r.status_code == 200:
            content = r.json()["choices"][0]["message"]["content"]
            is_json = content.strip().startswith("{")
            print(f"[{name}] {dt:.1f}s json={is_json} len={len(content)}")
            if is_json:
                print("  ", content[:150].replace("\n", " "))
        else:
            print(f"[{name}] {dt:.1f}s HTTP {r.status_code}: {r.text[:120]}")
    except Exception as e:
        print(f"[{name}] timeout/err: {type(e).__name__}")
