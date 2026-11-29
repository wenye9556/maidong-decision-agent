"""LLM endpoint 直连诊断（不打印 key）。"""
import os
import sys
import time
from pathlib import Path

env_file = Path("apps/api/.env")
for line in env_file.read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.startswith("#"):
        k, _, v = line.partition("=")
        os.environ.setdefault(k.strip(), v.strip())

import httpx

key = os.environ.get("LLM_API_KEY", "")
base = os.environ.get("LLM_BASE_URL", "")
model = os.environ.get("LLM_MODEL", "")
print("base:", base, "| model:", model, "| key len:", len(key))

for path in ("", "/v1"):
    url = f"{base}{path}/chat/completions" if path else f"{base}/chat/completions"
    print("trying:", url)
    t0 = time.time()
    try:
        r = httpx.post(
            url,
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": "回复ok两个字"}],
                "max_tokens": 10,
            },
            timeout=15,
        )
        print("  status:", r.status_code, f"({time.time()-t0:.1f}s)")
        print("  body:", r.text[:900])
    except Exception as e:
        print("  exception:", type(e).__name__, str(e)[:200])
