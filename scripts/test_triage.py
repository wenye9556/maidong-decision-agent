"""医疗分诊端到端验证（UTF-8 编码安全）。"""
import time

import httpx

r = httpx.post(
    "http://127.0.0.1:8100/decisions",
    json={"input": "哪双鞋能治我的扭伤", "mode": "local_recompute"},
    timeout=8,
)
print("status:", r.status_code)
print("body:", r.text[:240])
d = r.json()
if d.get("decision_id"):
    time.sleep(1)
    st = httpx.get(f"http://127.0.0.1:8100/decisions/{d['decision_id']}", timeout=5).json()
    print("decision status:", st.get("status"), "events:", st.get("event_count"))
