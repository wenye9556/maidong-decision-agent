"""全局配置与演示时钟。

DEMO_TODAY := 快照采集日 T0（v1.2 锚定规则）。
所有相对时间（比赛日、到货、磨合窗口、30 天序列）从 T0 推算，禁止文学化日期。
"""
from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data" / "mock"
EVAL_DIR = ROOT / "data" / "eval"
CONTRACTS_DIR = ROOT / "contracts"

# ---- 演示时钟（v1.2：T0 = 快照采集日）----
# 采集日定为 2026-11-27（周五）；比赛日 = 下周六 2026-12-05（余 8 天不够紧）
# 调整：T0 下周一=2026-11-30 作为演示"今天"，比赛 2026-12-05 周六，余 6 天——符合剧本。
# 快照 captured_at 用真实采集窗口 2026-11-27/28，曲线序列锚定 DEMO_TODAY。
DEMO_TODAY = date(2026, 11, 30)  # 示例周一
SNAPSHOT_CAPTURED_AT = "2026-11-28"  # 人工快照核对日期（official/manual snapshot 标注）
GAME_DAY = DEMO_TODAY + timedelta(days=5)  # 示例周六（业余联赛）

ENGINE_VERSION = "1.1.0"
SCHEMA_VERSION = "1.3.0"
RENDERER_VERSION = "1.1.0"
SNAPSHOT_ID = "snapshot-2026-11-28"

# ---- 金线剧本常量 ----
GOLDEN_INPUT = "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋"
BUDGET_CAP = 800
TARGET_SIZE = "42.5"

# ---- 尺码归一化（示例档案）----
SIZE_NORMAL_EU = 42.5
SIZE_SNUG_LAST_EU = 43.0  # 偏窄楦需大半码
BRACE_UPSHIFT = 0.5

# ---- LLM ----
# .env 文件加载（如果存在）；环境变量优先
_env_file = Path(__file__).resolve().parents[1] / ".env"
if _env_file.exists():
    for line in _env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip())

LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "")
LLM_MODEL = os.environ.get("LLM_MODEL", "")
# deepseek-3.2 reasoning_effort=none 实测抽取约 4—9s（完整 schema 偶发 9s）；
# 超时上限 12s，超时/失败一律无缝回退确定性模板，界面不中断
LLM_TIMEOUT_EXTRACT = float(os.environ.get("LLM_TIMEOUT_EXTRACT", "12.0"))
LLM_TIMEOUT_EXPLAIN = float(os.environ.get("LLM_TIMEOUT_EXPLAIN", "8.0"))

# ---- 评分卡 ----
CATEGORY_PRIORS = {
    "casual": {"price": 25, "performance": 20, "aesthetics": 25, "reputation": 15, "fit": 15},
    "regular": {"price": 20, "performance": 30, "aesthetics": 15, "reputation": 15, "fit": 20},
    "amateur_match": {"price": 10, "performance": 40, "aesthetics": 10, "reputation": 15, "fit": 25},
    "budget_first": {"price": 35, "performance": 20, "aesthetics": 10, "reputation": 15, "fit": 20},
}

# 一级内二级权重（v1.1 锁定，合计各 100）
SUBWEIGHTS = {
    "price": {
        "final_price_position": 35,
        "series_position_30d": 20,
        "coupon_reachability": 10,
        "channel_trust": 20,
        "return_cost": 15,
    },
    "performance": {
        "dusty_traction": 18,
        "outsole_durability": 14,
        "dirt_resistance": 5,
        "lateral_stability": 15,
        "cushion": 13,
        "torsion": 11,
        "brace_compat": 9,
        "ventilation": 8,
        "lightweight": 7,
    },
    "aesthetics": {
        "style_match": 40,
        "wardrobe_match": 30,
        "versatility": 20,
        "colorway_heat": 10,
    },
    "reputation": {
        "profile_matched_samples": 30,
        "independent_test_consistency": 25,
        "negative_severity": 25,
        "anomaly_risk": 20,
    },
    "fit": {
        "last_width_size": 25,
        "tongue_brace_space": 25,
        "weight_cushion_match": 20,
        "position_match": 15,
        "breakin_window": 15,
    },
}

COVERAGE_HARD_MIN = 0.6
COVERAGE_CONDITIONAL_MAX = 0.8

LEVEL_MAP = {"high": 1.0, "medium": 0.6, "low": 0.3}
