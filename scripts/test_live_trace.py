"""追踪 live_llm 决策全流程，定位卡点。"""
import time

import httpx

r = httpx.post(
    "http://127.0.0.1:8100/decisions",
    json={"input": "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋", "mode": "live_llm"},
    timeout=8,
)
d = r.json()
did = d.get("decision_id")
print("created:", did, "err:", d.get("error"), "triage:", d.get("triage"))
for i in range(12):
    time.sleep(3)
    st = httpx.get(f"http://127.0.0.1:8100/decisions/{did}", timeout=5).json()
    print(f"t+{(i+1)*3}s status={st.get('status')} events={st.get('event_count')}")
    if st.get("status") in ("done", "error"):
        break
print("final summary:", st.get("result_summary"))
