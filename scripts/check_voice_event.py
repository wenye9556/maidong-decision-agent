"""检查 golden_answer 事件的 voice 字段是否真实生成。"""
import httpx

# 通过 SSE 流读完整事件（journal 重放）
r = httpx.post(
    "http://127.0.0.1:8100/decisions",
    json={"input": "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋", "mode": "live_llm"},
    timeout=10,
)
did = r.json()["decision_id"]

import time

time.sleep(12)

# 直接读 events endpoint 一次性拉完（非流式也可用 httpx stream 模拟）
with httpx.stream("GET", f"http://127.0.0.1:8100/decisions/{did}/events", timeout=15) as resp:
    body = resp.read().decode("utf-8")

voice_found = None
for line in body.splitlines():
    if line.startswith("data:") and "golden_answer" in line:
        import json

        data = json.loads(line[5:].strip())
        voice_found = data.get("payload", {}).get("voice")
        break

if voice_found:
    print("VOICE GENERATED:")
    print(voice_found[:500])
else:
    print("voice is None — 使用了模板兜底（检查 LLM 调用或锚点校验）")
