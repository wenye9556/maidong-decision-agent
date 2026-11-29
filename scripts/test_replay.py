"""回放模式回归验证。"""
import time

import httpx

r = httpx.post(
    "http://127.0.0.1:8100/decisions",
    json={"input": "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋", "mode": "replay"},
    timeout=8,
)
d = r.json()
print("created:", d.get("decision_id"), "err:", d.get("error"))
if d.get("decision_id"):
    time.sleep(2)
    st = httpx.get(f"http://127.0.0.1:8100/decisions/{d['decision_id']}", timeout=5).json()
    print("replay events:", st.get("event_count"), "status:", st.get("status"))
