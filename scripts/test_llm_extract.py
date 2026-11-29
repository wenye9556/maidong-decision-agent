"""LLM 抽取端到端验证：真实外呼 + 黄金输入 + 非标准输入。"""
import json
import sys
import time

sys.path.insert(0, "apps/api")

from app.llm_service import extract_requirement

GOLDEN = "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋"
NONSTD = "公司联赛我打后卫，膝盖不太好，想要双缓震好的，最好帅一点"

for label, text in (("golden", GOLDEN), ("nonstd", NONSTD)):
    t0 = time.time()
    profile = extract_requirement(text)
    dt = time.time() - t0
    f = profile["fields"]
    print(f"[{label}] {dt:.1f}s fallback={profile.get('fallback_used')}")
    print("  scene:", f["scene_intensity"]["value"], "| focus:", f["performance_focus"]["value"])
    print("  body:", f["body_condition"]["value"], "| time:", f["time_pressure"]["value"])
    print("  hard:", json.dumps(profile.get("hard_constraints", {}), ensure_ascii=False)[:180])
