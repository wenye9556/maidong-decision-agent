"""LLM 解说之声（live 模式增强）：把确定性决策讲成人话。

设计铁律（与 LLM 边界一致）：
- 决策已经由确定性引擎完成——voice 只做表达，绝不允许改变结论
- 输入给 LLM 的不是开放问题，而是已完成的决策事实（漏斗计数/拒绝理由/价格判断）
- 输出过 sanitizer + 必须包含关键事实锚点（价格/计数），否则剥离回退模板
- 单决策最多 1 次调用（成本控制）；超时/失败一律使用模板，体验无差别降级
"""
from __future__ import annotations

import time
from typing import Any

from .config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, LLM_TIMEOUT_EXPLAIN
from .sanitizer import sanitize_text

VOICE_SYSTEM = """你「买得明白」，一个懂球的购物参谋，说话像一起打球的老哥：直接、有料、不端着。
把给你的决策事实讲给用户听，规则：
1. 严格只讲给你的事实，不准加任何数字、型号、价格、结论之外的信息
2. 控制在 3-4 句，口语化，可以用"说人话"的比喻但不许夸张
3. 禁止"防受伤/治疗/保护脚踝"类医疗承诺
4. 必须保留这些关键锚点：具体价格数字、漏斗计数、被拒绝的鞋名
5. 不要喊口号，不要" AI 助手"自称"""


def voice_for_golden_answer(facts: dict[str, Any]) -> str | None:
    """为黄金答案生成口语化解说。失败返回 None（调用方用模板）。

    facts: {funnel_counts, rejected: [{name, reason, bonus}], plan: {name, price, position}, uncertain}
    """
    if not LLM_API_KEY:
        return None
    try:
        import httpx

        rejected_txt = "；".join(
            f"{r['name']}（{r['reason']}{'，偏好+' + str(r['bonus']) + '分仍拒' if r.get('bonus') else ''}）"
            for r in facts.get("rejected", [])[:3]
        )
        counts = facts.get("funnel_counts", [])
        user_content = (
            f"用户情况：下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，比赛必戴硬质护踝。\n"
            f"决策事实：28 双鞋过滤到 {counts[-1] if counts else 3} 双（{'→'.join(map(str, counts))}）。\n"
            f"拒绝的关键鞋：{rejected_txt}。\n"
            f"推荐：{facts['plan']['name']}，到手 ¥{facts['plan']['price']}（{facts['plan']['position']}），"
            f"赛前缓冲 {facts['plan']['buffer']} 天。成本均摊 {facts['plan']['cost_note']}。\n"
            f"保留项：{facts.get('uncertain', '鞋舌与护踝兼容性不确定，建议到货试穿核验')}。\n"
            f"讲给用户听。"
        )
        payload = {
            "model": LLM_MODEL,
            "messages": [
                {"role": "system", "content": VOICE_SYSTEM},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.7,
            "max_tokens": 400,
            "reasoning_effort": "none",
        }
        with httpx.Client(timeout=LLM_TIMEOUT_EXPLAIN) as client:
            resp = client.post(
                f"{LLM_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {LLM_API_KEY}"},
                json=payload,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"].strip()
        # 校验：必须含价格锚点，否则视为不合格输出
        price_anchor = str(facts["plan"]["price"])
        if price_anchor not in content:
            return None
        # sanitizer 双保险
        clean, _ = sanitize_text(content)
        return clean
    except Exception:
        return None


def voice_for_rejection(product_name: str, reasons: list[str], bonus: int, price_note: int | None) -> str | None:
    """为关键拒绝生成一句话解说（球星时刻重点）。失败返回 None。"""
    if not LLM_API_KEY:
        return None
    try:
        import httpx

        payload = {
            "model": LLM_MODEL,
            "messages": [
                {"role": "system", "content": VOICE_SYSTEM},
                {
                    "role": "user",
                    "content": (
                        f"这双鞋被拒绝了：{product_name}。理由：{'、'.join(reasons[:2])}。"
                        f"{'用户是它粉丝，系统给了 +' + str(bonus) + ' 分偏爱加成但还是拒了。' if bonus else ''}"
                        f"{'价格 ¥' + str(price_note) + ' 卡着预算线。' if price_note else ''}"
                        f"用 2 句话讲给用户听，强调'加成透明、但适不适合不因喜欢改变'。"
                    ),
                },
            ],
            "temperature": 0.7,
            "max_tokens": 220,
            "reasoning_effort": "none",
        }
        with httpx.Client(timeout=LLM_TIMEOUT_EXPLAIN) as client:
            resp = client.post(
                f"{LLM_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {LLM_API_KEY}"},
                json=payload,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"].strip()
        if product_name.split()[-1] not in content and product_name not in content:
            return None
        clean, _ = sanitize_text(content)
        return clean
    except Exception:
        return None
