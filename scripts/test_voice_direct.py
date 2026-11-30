"""直接测试 voice_for_golden_answer，看真实失败原因。"""
import sys

sys.path.insert(0, "apps/api")

from app.voice import voice_for_golden_answer

facts = {
    "funnel_counts": [28, 12, 9, 6, 3],
    "rejected": [
        {"name": "Nike LeBron 23", "reason": "鞋内空间与硬质护踝冲突", "bonus": 13},
        {"name": "Nike GT Cut 4", "reason": "非室外水泥地设计（室内取向）", "bonus": 0},
    ],
    "plan": {
        "name": "李宁 韦德全城14 ENCORE",
        "price": 440,
        "position": "在该演示序列内最低",
        "buffer": 2,
        "cost_note": "按每周 2 场穿 18 个月 ≈ 每场 ¥3.1",
    },
    "uncertain": "鞋舌与护踝兼容性不确定，建议到货试穿核验",
}

result = voice_for_golden_answer(facts)
print("voice:", repr(result) if result else "None — fell back")

# 如果是 None，手动跑一次看错误
if not result:
    import httpx
    import os
    from pathlib import Path

    for line in Path("apps/api/.env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip())
    from app.voice import VOICE_SYSTEM

    payload = {
        "model": os.environ["LLM_MODEL"],
        "messages": [
            {"role": "system", "content": VOICE_SYSTEM},
            {"role": "user", "content": "测试：回复包含 440 的一句话"},
        ],
        "temperature": 0.7,
        "max_tokens": 100,
        "reasoning_effort": "none",
    }
    try:
        r = httpx.post(
            f"{os.environ['LLM_BASE_URL']}/chat/completions",
            headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
            json=payload,
            timeout=15,
        )
        print("direct call status:", r.status_code)
        print("body:", r.text[:300])
    except Exception as e:
        print("direct call error:", type(e).__name__, str(e)[:200])
