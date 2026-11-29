"""诊断黄金输入完整 schema 抽取的失败点。"""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, "apps/api")

import httpx

from app.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
from app.llm_service import EXTRACT_SYSTEM_PROMPT, validate_extraction

payload = {
    "model": LLM_MODEL,
    "messages": [
        {"role": "system", "content": EXTRACT_SYSTEM_PROMPT},
        {"role": "user", "content": "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋"},
    ],
    "response_format": {"type": "json_object"},
    "temperature": 0.1,
    "max_tokens": 1200,
    "reasoning_effort": "none",
}
t0 = time.time()
r = httpx.post(
    f"{LLM_BASE_URL}/chat/completions",
    headers={"Authorization": f"Bearer {LLM_API_KEY}"},
    json=payload,
    timeout=20,
)
dt = time.time() - t0
print(f"status {r.status_code} in {dt:.1f}s")
content = r.json()["choices"][0]["message"]["content"]
print("len:", len(content), "finish:", r.json()["choices"][0].get("finish_reason"))
try:
    data = json.loads(content)
    print("json OK, validate:", validate_extraction(data))
    if not validate_extraction(data):
        for key in ("scene_intensity", "position", "price_sensitivity", "performance_focus", "hard_constraints"):
            print(f"  {key}:", json.dumps(data.get(key), ensure_ascii=False)[:140])
except Exception as e:
    print("parse fail:", type(e).__name__)
    print(content[:400])
