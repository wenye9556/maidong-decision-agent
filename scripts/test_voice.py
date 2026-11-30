"""voice 解说之声端到端验证。"""
import time

import httpx

r = httpx.post(
    "http://127.0.0.1:8100/decisions",
    json={"input": "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋", "mode": "live_llm"},
    timeout=10,
)
did = r.json()["decision_id"]
print("decision:", did)
st = {}
for i in range(10):
    time.sleep(3)
    st = httpx.get(f"http://127.0.0.1:8100/decisions/{did}", timeout=5).json()
    if st.get("status") == "done":
        break
print("status:", st.get("status"), "events:", st.get("event_count"))

# 从 SSE journal 拉 golden_answer 的 voice 字段（通过事件快照接口）
import json

events_resp = httpx.get(f"http://127.0.0.1:8100/decisions/{did}", timeout=5).json()
print("funnel:", events_resp.get("result_summary"))
