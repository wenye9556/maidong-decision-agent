"""检查 thinking 事件是否进入 SSE 流。"""
import time

import httpx

r = httpx.post(
    "http://127.0.0.1:8100/decisions",
    json={"input": "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋", "mode": "live_llm"},
    timeout=10,
)
did = r.json()["decision_id"]
time.sleep(12)

with httpx.stream("GET", f"http://127.0.0.1:8100/decisions/{did}/events", timeout=15) as resp:
    body = resp.read().decode("utf-8")

types = []
for line in body.splitlines():
    if line.startswith("event:"):
        types.append(line[6:].strip())

print("event types in stream:", types[:12])
print("has thinking:", "thinking" in types)
