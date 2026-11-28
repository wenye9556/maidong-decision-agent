"""数据铸造器第二部分：skus / inventory / coupon_rules / price_history / reviews /
wardrobe_items / user_profile / golden_requirement_profile。

注意：会覆盖同名快照文件；仅用于重建演示数据。运行后必须重新执行校验器与 record_golden.py。

经济学设计（全部快照口径 2026-11-28）：
- qc14e：天猫官旗 490−30(平台品类)−20(店铺)=440 为最优合规 SKU；
  得物 389 与淘宝 C 店 310 更便宜但 42.5 均缺码（折扣渠道小码先断，真实规律）→ 多平台价差成为叙事而非干扰
- lbj23：得物 799 卡预算线——"就算卡着预算线，结构不适配照样拒"
- yushuai20：849 差 49 元过线——预算闸的"近在咫尺"案例
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "mock"
CAPTURED = "2026-11-28"
MS = "manual_snapshot"


def write(name: str, obj) -> None:
    path = OUT / name
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {name} ({path.stat().st_size} bytes)")


# ============ coupon_rules.json ============
coupons = [
    {
        "rule_id": "c-tmall-cat30",
        "label": "天猫平台品类券",
        "scope": "platform",
        "platform": "tmall",
        "categories": ["basketball_shoes"],
        "amount": 30,
        "threshold": 399,
        "stackable": True,
        "condition": "运动户外品类满 399 可用",
    },
    {
        "rule_id": "c-lining-store20",
        "label": "李宁官旗店铺券",
        "scope": "store",
        "store_id": "lining-flagship-tmall",
        "amount": 20,
        "threshold": 299,
        "stackable": True,
        "condition": "加入店铺会员可领",
    },
    {
        "rule_id": "c-anta-store30",
        "label": "安踏官旗店铺券",
        "scope": "store",
        "store_id": "anta-flagship-tmall",
        "amount": 30,
        "threshold": 399,
        "stackable": True,
        "condition": None,
    },
    {
        "rule_id": "c-jd-sports80",
        "label": "京东运动品类券",
        "scope": "platform",
        "platform": "jd",
        "categories": ["basketball_shoes"],
        "amount": 80,
        "threshold": 599,
        "stackable": True,
        "condition": "京东运动户外满 599 可用",
    },
]
write("coupon_rules.json", {"coupons": coupons})


# ============ skus.json ============
def sku(sid, pid, colorway, platform, channel, list_price, coupon_ids, ret_days=7,
        indoor_tryon=True, free_return=True, hexes=None, eligibility="verified",
        conditions=None, store=None, url=None):
    return {
        "sku_id": sid,
        "product_id": pid,
        "colorway": colorway,
        "colorway_hex": hexes,
        "platform": platform,
        "channel_type": channel,
        "store_id": store,
        "category": "basketball_shoes",
        "msrp": None,
        "list_price": list_price,
        "coupon_rule_ids": coupon_ids,
        "final_price": 0,  # 由校验器/引擎按券重算并断言一致
        "coupon_eligibility": eligibility,
        "price_conditions": conditions,
        "return_policy": {"days": ret_days, "indoor_tryon_only": indoor_tryon, "free_return_shipping": free_return},
        "captured_at": CAPTURED,
        "source_url": url,
        "region": "cn",
        "provenance": MS,
    }


skus = [
    # ---- qc14e 三平台 ----
    sku("s-qc14e-tmall", "p-qc14e", "白蹄乌（皮质版）", "tmall", "brand_flagship", 490,
        ["c-tmall-cat30", "c-lining-store20"], hexes=["#e8e4d8", "#1a3a6e"], store="lining-flagship-tmall",
        url="https://www.shihuo.cn/page/pcGoodsDetail?goodsId=9218907&styleId=1077212250"),
    sku("s-qc14e-dewu", "p-qc14e", "白蹄乌（皮质版）", "dewu", "authorized_dealer", 389, [],
        ret_days=7, indoor_tryon=True, free_return=False, hexes=["#e8e4d8", "#1a3a6e"],
        conditions="得物鉴别查验流程，部分商品不支持无理由退换"),
    sku("s-qc14e-tb", "p-qc14e", "白蹄乌（皮质版）", "taobao", "authorized_dealer", 310, [],
        ret_days=7, indoor_tryon=True, free_return=False, hexes=["#e8e4d8", "#1a3a6e"],
        conditions="淘宝第三方店，价格显著低于官旗，渠道信誉需自行判断"),
    # ---- kai1 ----
    sku("s-kai1-tmall", "p-kai1", "黑武士（编织版橡胶底）", "tmall", "brand_flagship", 519,
        ["c-tmall-cat30", "c-anta-store30"], hexes=["#1c1c1e", "#3a3a3e"], store="anta-flagship-tmall"),
    sku("s-kai1-jd", "p-kai1", "黑武士（编织版橡胶底）", "jd", "platform_self", 519,
        ["c-jd-sports80"], hexes=["#1c1c1e", "#3a3a3e"]),
    # ---- wow11 ----
    sku("s-wow11-tmall", "p-wow11", "甜橙", "tmall", "brand_flagship", 649,
        ["c-tmall-cat30", "c-lining-store20"], hexes=["#d43a2f", "#f5e6d0"], store="lining-flagship-tmall"),
    sku("s-wow11-jd", "p-wow11", "甜橙", "jd", "platform_self", 669, ["c-jd-sports80"], hexes=["#d43a2f", "#f5e6d0"]),
    # ---- 焦点拒绝 ----
    sku("s-gtcut4-tmall", "p-gtcut4", "首发白蓝", "tmall", "brand_flagship", 1199, ["c-tmall-cat30"], hexes=["#f0f4ff", "#82b4ff"], store="nike-flagship-tmall"),
    sku("s-gtcut4-dewu", "p-gtcut4", "首发白蓝", "dewu", "authorized_dealer", 1099, [], free_return=False),
    sku("s-lbj23-dewu", "p-lbj23", "Stocking Stuffer 红绿", "dewu", "authorized_dealer", 799, [],
        free_return=False, hexes=["#c22f2f", "#2f7a3d"], url="docs/research/raw_intl/tt_lb23.txt",
        conditions="得物渠道价；发售 ¥1399，2026-01 起价格跳水"),
    sku("s-lbj23-jd", "p-lbj23", "惊艳首秀白", "jd", "brand_flagship", 1399, [], hexes=["#f0f0f0", "#d4af37"]),
    sku("s-wnz6-tmall", "p-wnz6", "清仓灰黑", "tmall", "authorized_dealer", 599, ["c-tmall-cat30"], hexes=["#4a4a4a", "#1c1c1e"]),
    sku("s-witness8-tb", "p-witness8", "黑紫湖人", "taobao", "authorized_dealer", 439, [], hexes=["#1c1c1e", "#5b2d8e"]),
    sku("s-witness8-dewu", "p-witness8", "黑紫湖人", "dewu", "authorized_dealer", 440, [], free_return=False),
    # ---- G3 牺牲品 ----
    sku("s-wow12-tmall", "p-wow12", "马年", "tmall", "brand_flagship", 1299, ["c-tmall-cat30", "c-lining-store20"], hexes=["#c22f2f", "#d4af37"], store="lining-flagship-tmall"),
    sku("s-yushuai20-tmall", "p-yushuai20", "白蹄乌致敬", "tmall", "brand_flagship", 899, ["c-tmall-cat30", "c-lining-store20"], hexes=["#e8e4d8", "#26344a"], store="lining-flagship-tmall"),
    sku("s-luka4-jd", "p-luka4", "首发黑紫", "jd", "platform_self", 999, ["c-jd-sports80"], hexes=["#1c1c1e", "#5b2d8e"]),
    sku("s-luka4-tmall", "p-luka4", "首发黑紫", "tmall", "brand_flagship", 999, ["c-tmall-cat30"], store="jordan-flagship-tmall"),
    # ---- G2 牺牲品 ----
    sku("s-fanwu6-tmall", "p-fanwu6", "川石灰", "tmall", "brand_flagship", 449, ["c-tmall-cat30", "c-lining-store20"], hexes=["#9a9a9a", "#e8e4d8"], store="lining-flagship-tmall"),
    sku("s-ag7-tmall", "p-ag7", "红酒", "tmall", "brand_flagship", 500, ["c-tmall-cat30"], hexes=["#6e1a2e", "#1c1c1e"], conditions="新品预售，付款后 7 天内发货"),
    # ---- G4 牺牲品 ----
    sku("s-son14-tmall", "p-son14", "标准白", "tmall", "brand_flagship", 399, [], hexes=["#f0f0f0", "#82b4ff"], store="lining-flagship-tmall"),
    # ---- 户外软底 ----
    sku("s-precision7-tb", "p-precision7", "黑白", "taobao", "authorized_dealer", 299, []),
    sku("s-renew-tb", "p-renew", "灰白", "taobao", "authorized_dealer", 279, []),
    # ---- 非户外（各 1 SKU，G1 炮灰） ----
    sku("s-hustle3-tb", "p-hustle3", "灰蓝粉", "taobao", "authorized_dealer", 969, []),
    sku("s-kd19-tmall", "p-kd19", "首发橙", "tmall", "brand_flagship", 999, ["c-tmall-cat30"], store="nike-flagship-tmall"),
    sku("s-kobe8-tmall", "p-kobe8", "纯白", "tmall", "brand_flagship", 1299, [], store="nike-flagship-tmall"),
    sku("s-curry12-tmall", "p-curry12", "主场蓝", "tmall", "brand_flagship", 1049, ["c-tmall-cat30"], store="ua-flagship-tmall"),
    sku("s-ja3-tmall", "p-ja3", "暗夜黑", "tmall", "brand_flagship", 649, ["c-tmall-cat30"], store="nike-flagship-tmall"),
    sku("s-harden9-tmall", "p-harden9", "红黑", "tmall", "brand_flagship", 899, ["c-tmall-cat30"], store="adidas-flagship-tmall"),
    sku("s-dame10-tmall", "p-dame10", "白黑", "tmall", "brand_flagship", 699, ["c-tmall-cat30"], store="adidas-flagship-tmall"),
    sku("s-trae4-tmall", "p-trae4", "冰蓝", "tmall", "brand_flagship", 649, ["c-tmall-cat30"], store="adidas-flagship-tmall"),
    sku("s-mb04-tmall", "p-mb04", "银河", "tmall", "brand_flagship", 899, ["c-tmall-cat30"], store="puma-flagship-tmall"),
    sku("s-zoomsep-tb", "p-zoomsep", "黑白", "taobao", "authorized_dealer", 549, []),
    sku("s-af1-tmall", "p-af1", "纯白", "tmall", "brand_flagship", 649, [], store="nike-flagship-tmall"),
    sku("s-dunk-tmall", "p-dunk", "熊猫", "tmall", "brand_flagship", 599, [], store="nike-flagship-tmall"),
    sku("s-aj1low-tmall", "p-aj1low", "黑红", "tmall", "brand_flagship", 699, [], store="jordan-flagship-tmall"),
]

# 补齐到 42 SKU：hero 与焦点拒绝的补充配色/渠道
extras = [
    sku("s-qc14e-tmall-b", "p-qc14e", "玄武黑（皮质版）", "tmall", "brand_flagship", 490,
        ["c-tmall-cat30", "c-lining-store20"], hexes=["#1c1c1e", "#3a3a3e"], store="lining-flagship-tmall"),
    sku("s-kai1-tmall-b", "p-kai1", "白幽灵（编织版）", "tmall", "brand_flagship", 519,
        ["c-tmall-cat30", "c-anta-store30"], hexes=["#f0f0f0", "#d4af37"], store="anta-flagship-tmall"),
    sku("s-wow11-tmall-b", "p-wow11", "白热", "tmall", "brand_flagship", 649,
        ["c-tmall-cat30", "c-lining-store20"], hexes=["#f0f0f0", "#c22f2f"], store="lining-flagship-tmall"),
    sku("s-lbj23-tb", "p-lbj23", "惊艳首秀白（滔搏）", "taobao", "authorized_dealer", 828, [],
        hexes=["#f0f0f0", "#d4af37"], conditions="滔搏运动，直降促销价"),
    sku("s-witness8-tb-b", "p-witness8", "白金", "taobao", "authorized_dealer", 429, []),
    sku("s-gtcut4-tmall-b", "p-gtcut4", "暗夜黑", "tmall", "brand_flagship", 1199, ["c-tmall-cat30"], store="nike-flagship-tmall"),
]
skus.extend(extras)
assert len(skus) == 42, f"skus must be 42, got {len(skus)}"

# final_price 必须由券引擎计算（v1.2 券一致性：理论最低到手价）
import sys
sys.path.insert(0, str(ROOT / "apps" / "api"))
from app.coupons import best_final_price  # noqa: E402

for s in skus:
    final, used = best_final_price(s, coupons)
    s["final_price"] = final
    s["_computed_with"] = [c["rule_id"] for c in used]
write("skus.json", {"skus": skus})


# ============ inventory.json（库存唯一事实源） ============
FULL = {"40": 4, "41": 6, "42": 5, "42.5": 5, "43": 6, "44": 4, "45": 2}
def inv(sid, stock, shipping, fee=0):
    return {"sku_id": sid, "stock_by_size": stock, "shipping_days": shipping, "shipping_fee": fee}

def stock_with(**overrides):
    base = dict(FULL)
    for k, v in overrides.items():
        base[k] = v
    return base

inventory = []
for s in skus:
    sid = s["sku_id"]
    pid = s["product_id"]
    if pid == "p-qc14e":
        if sid == "s-qc14e-tmall":
            inventory.append(inv(sid, stock_with(**{"42.5": 2, "42": 3, "43": 4}), 2))
        elif sid == "s-qc14e-tmall-b":
            inventory.append(inv(sid, stock_with(**{"42.5": 3}), 2))
        elif sid == "s-qc14e-dewu":
            inventory.append(inv(sid, stock_with(**{"42.5": 0, "42": 1, "43": 2}), 3))
        else:  # taobao C 店：小码先断
            inventory.append(inv(sid, stock_with(**{"42.5": 0, "42": 0, "43": 1, "44": 2}), 3))
    elif pid == "p-kai1":
        inventory.append(inv(sid, stock_with(**{"42.5": 9}), 1 if "tmall" in sid or "jd" in sid else 2))
    elif pid == "p-wow11":
        inventory.append(inv(sid, stock_with(**{"42.5": 4}), 2))
    elif pid == "p-witness8":
        # 全渠道 42.5 零库存（焦点拒绝④）
        inventory.append(inv(sid, stock_with(**{"42.5": 0, "42": 2, "43": 3}), 3))
    elif pid == "p-fanwu6":
        # 偏窄楦需 43，43 零库存（42.5 有货但穿不了）
        inventory.append(inv(sid, stock_with(**{"43": 0, "42.5": 6, "42": 4}), 2))
    elif pid == "p-ag7":
        inventory.append(inv(sid, stock_with(**{"42.5": 8}), 7))  # 预售 7 天
    elif pid == "p-lbj23":
        inventory.append(inv(sid, stock_with(**{"42.5": 6}), 2))
    elif pid == "p-wnz6":
        inventory.append(inv(sid, stock_with(**{"42.5": 1, "42": 0, "43": 2}), 3))  # 清仓断码但物流正常
    elif pid == "p-son14":
        inventory.append(inv(sid, stock_with(**{"42.5": 7}), 2))
    elif pid == "p-gtcut4":
        inventory.append(inv(sid, stock_with(**{"42.5": 5}), 2))
    else:
        inventory.append(inv(sid, stock_with(), 3))
assert len(inventory) == 42
write("inventory.json", {"inventory": inventory})


# ============ price_history.json（演示构造序列，分段常量） ============
def series(points):
    """points: [(day_offset, final)] → 30 天完整序列（分段常量前向填充）"""
    out = []
    for offset in range(-29, 1):
        applicable = [p for p in points if p[0] <= offset]
        price = applicable[-1][1] if applicable else points[0][1]
        entry = {"day_offset": offset, "final_price": price}
        if offset in (-20,):
            entry["promo_label"] = "双11 返场窗口"
        out.append(entry)
    return out

price_series = {
    # qc14e 天猫到手价轨迹：缓慢侵蚀 + 双11 返场小跳水，当前 440 = 序列最低
    "s-qc14e-tmall": series([(-29, 489), (-21, 479), (-18, 449), (-12, 459), (-3, 440)]),
    # kai1：稳定 489（券后），近 5 天促销到 459
    "s-kai1-tmall": series([(-29, 489), (-5, 459)]),
    # wow11：高位缓降，599 当前最低
    "s-wow11-tmall": series([(-29, 649), (-20, 629), (-14, 619), (-6, 599)]),
    # lbj23：著名跳水曲线（1099 → 799）
    "s-lbj23-dewu": series([(-29, 1099), (-22, 999), (-15, 899), (-9, 828), (-4, 799)]),
    # wnz6：清仓缓降
    "s-wnz6-tmall": series([(-29, 599), (-16, 579), (-7, 569)]),
    # witness8：平稳
    "s-witness8-tb": series([(-29, 459), (-10, 439)]),
    # yushuai20：新品坚挺
    "s-yushuai20-tmall": series([(-29, 849), (-2, 849)]),
}
write("price_history.json", {
    "meta": {
        "series_kind": "synthetic_series",
        "note": "30 天序列为演示构造序列（非真实逐日历史）；文案口径必须用「在该演示序列内」。分段常量+活动窗口，贴近真实电商价格形态。",
    },
    "series_provenance": {k: "synthetic_series" for k in price_series},
    "series": price_series,
})


# ============ reviews.json（synthetic_review；主题蒸馏自 real_review_themes） ============
def rev(rid, pid, source, sentiment, text, *, sponsored=False, hours=None, profile_match=False,
        neg=None, pos=None, platform=None, burst=False):
    return {
        "review_id": rid,
        "product_id": pid,
        "source": source,
        "sponsored": sponsored,
        "platform": platform,
        "sentiment": sentiment,
        "text": text,
        "test_hours": hours,
        "profile_match": profile_match,
        "positive_tags": pos or [],
        "negative_tags": neg or [],
        "suspicious_burst_flag": burst,
        "provenance": "synthetic_review",
        "note": "模拟评价（聚合摘要，主题蒸馏自快照期真实评价主题；非真实用户原话）",
    }


reviews = []
def add(pid, entries):
    for i, e in enumerate(entries):
        kw = e[3] if len(e) > 3 else {}
        reviews.append(rev(f"rev-{pid}-{i+1:02d}", pid, e[0], e[1], e[2], **kw))


# ---- qc14e：≥2 博主 + ≥8 网友 + 官方 1 + 冲突对（官方透气升级 vs 用户闷脚） ----
add("p-qc14e", [
    ("blogger", "positive", "【模拟博主 CourtLab·水泥地 3 场实测】外底纹路深且耐磨，灰场抓地维持得不错；缓震软弹适中，启动不拖沓。皮质版包裹对瘦脚友好。", dict(sponsored=False, hours=9, pos=[{"tag": "灰尘抓地好", "severity": "low"}], platform="bilibili")),
    ("blogger", "positive", "【模拟博主 鞋测局·赞助披露】李宁本季配置良心：全掌超䨻+TPU 稳定片，外场能打的均衡鞋。", dict(sponsored=True, hours=3, platform="douyin")),
    ("blogger", "mixed", "【模拟博主 老猫测评】大体重慎入：85kg 以上后掌衰减明显；中型体重后卫锋线很适合。", dict(sponsored=False, hours=12, neg=[{"tag": "大体重缓震衰减", "severity": "medium"}], pos=[{"tag": "中型体重适配好", "severity": "low"}], platform="bilibili")),
    ("user", "positive", "【模拟网友·72kg 后卫·水泥地·8 小时】抓地确实稳，灰大的场子也没怎么擦鞋底。", dict(hours=8, profile_match=True, pos=[{"tag": "灰尘抓地好", "severity": "low"}])),
    ("user", "positive", "【模拟网友·窄脚·5 小时】皮质版包裹扎实，瘦脚终于不晃了。", dict(hours=5, profile_match=True, pos=[{"tag": "窄脚包裹好", "severity": "low"}])),
    ("user", "negative", "【模拟网友·78kg 锋线·10 小时】后跟帮面前两场磨脚踝，换厚袜第三场才好。", dict(hours=10, profile_match=True, neg=[{"tag": "初期磨脚踝", "severity": "medium"}])),
    ("user", "negative", "【模拟网友·90kg 内线·6 小时】后掌打两场就有点塌，大体重别冲。", dict(hours=6, neg=[{"tag": "大体重缓震衰减", "severity": "high"}])),
    ("user", "negative", "【模拟网友·水泥地·45 分钟连续实战】官方说透气升级，实际 45 分钟后明显闷脚。", dict(hours=1, profile_match=True, neg=[{"tag": "闷脚", "severity": "low"}])),
    ("user", "mixed", "【模拟网友·11 小时】内侧 TPU 有时候有异物感，力线问题见仁见智。", dict(hours=11, neg=[{"tag": "内侧异物感", "severity": "low"}])),
    ("user", "positive", "【模拟网友·学生党·20 小时】这个价位外场能打成这样，值。", dict(hours=20, profile_match=True, pos=[{"tag": "性价比", "severity": "low"}])),
    ("user", "positive", "【模拟网友·3 小时】尺码偏长一丢丢，瘦脚建议厚袜。", dict(hours=3, profile_match=True, pos=[{"tag": "尺码参考", "severity": "low"}])),
    ("official", "neutral", "官方页面（快照）：全掌超䨻轻弹科技 + EURO PLATE 稳定片；宣称「透气升级」「适用室外水泥地」。", dict(platform="official")),
])

# ---- kai1 ----
add("p-kai1", [
    ("blogger", "positive", "【模拟博主 鞋测局】适配广的实战好鞋：任何脚型脚背都能穿，中后段锁定完美。", dict(sponsored=False, hours=10, pos=[{"tag": "适配广", "severity": "low"}], platform="bilibili")),
    ("blogger", "mixed", "【模拟博主 老猫测评】舒服脚感型，不是极致快靴；配置党别期待堆料。", dict(sponsored=False, hours=8, neg=[{"tag": "配置平平", "severity": "low"}], platform="bilibili")),
    ("user", "positive", "【模拟网友·70kg 后卫·12 小时】即插即用，第一场就不用磨合。", dict(hours=12, profile_match=True, pos=[{"tag": "零磨合", "severity": "low"}])),
    ("user", "positive", "【模拟网友·窄脚低脚背·6 小时】正码正选，锁定很舒服。", dict(hours=6, profile_match=True)),
    ("user", "positive", "【模拟网友·宽脚·9 小时】宽脚也能穿，难得。", dict(hours=9)),
    ("user", "negative", "【模拟网友·水泥地·7 小时】橡胶底版本耐磨还行，但别买水晶底配色打外场。", dict(hours=7, profile_match=True, neg=[{"tag": "配色版本差异", "severity": "medium"}])),
    ("user", "positive", "【模拟网友·15 小时】透气不错，夏天不闷。", dict(hours=15, pos=[{"tag": "透气好", "severity": "low"}])),
    ("user", "mixed", "【模拟网友·4 小时】重心比想象中高一点，但习惯了还好。", dict(hours=4, neg=[{"tag": "重心略高", "severity": "low"}])),
    ("user", "positive", "【模拟网友·联赛场景·8 小时】打完全场膝盖无压力，缓震够用。", dict(hours=8, profile_match=True)),
    ("user", "positive", "【模拟网友·11 小时】可调节鞋带系统好评，包裹随脚型调。", dict(hours=11, pos=[{"tag": "锁定可调", "severity": "low"}])),
    ("official", "neutral", "官方页面（快照）：全掌氮科技中底；欧文签名系列。", dict(platform="official")),
])

# ---- wow11：冲突对（赞助博主耐磨没问题 vs 独立网友橡皮擦） ----
add("p-wow11", [
    ("blogger", "positive", "【模拟博主 鞋测局·赞助披露】韦德正代水桶旗舰，耐磨没问题，放心冲。", dict(sponsored=True, hours=4, pos=[{"tag": "耐磨（赞助宣称）", "severity": "low"}], platform="douyin")),
    ("blogger", "mixed", "【模拟博主 CourtLab·无赞助】性能确实 T0 级，但外底在水泥地 3 场后纹路明显变浅——橡皮擦质疑不是空穴来风。", dict(sponsored=False, hours=9, neg=[{"tag": "外底磨损快", "severity": "high"}], platform="bilibili")),
    ("blogger", "positive", "【模拟博主 老猫测评】室内木地板神器：抓地缓震都是顶级。", dict(sponsored=False, hours=6, pos=[{"tag": "室内性能顶级", "severity": "low"}], platform="bilibili")),
    ("user", "positive", "【模拟网友·75kg 后卫·木地板·10 小时】室内神鞋，没有之一。", dict(hours=10, pos=[{"tag": "室内性能顶级", "severity": "low"}])),
    ("user", "negative", "【模拟网友·水泥地·8 小时】外场两场就感觉纹路变浅，耐磨真不行。", dict(hours=8, profile_match=True, neg=[{"tag": "外底磨损快", "severity": "high"}])),
    ("user", "negative", "【模拟网友·高脚背·2 小时】偏窄压脚背，高脚背慎入。", dict(hours=2, neg=[{"tag": "偏窄压脚背", "severity": "medium"}])),
    ("user", "positive", "【模拟网友·颜值党】配色确实帅，上脚回头率高。", dict(hours=3, pos=[{"tag": "颜值高", "severity": "low"}])),
    ("user", "positive", "【模拟网友·窄脚·7 小时】窄脚福音，包裹顶级。", dict(hours=7, profile_match=True, pos=[{"tag": "窄脚包裹好", "severity": "low"}])),
    ("user", "negative", "【模拟网友·价格敏感】首发 1399 买的，现在跳水心疼。", dict(hours=20, neg=[{"tag": "价格跳水", "severity": "low"}])),
    ("user", "mixed", "【模拟网友·12 小时】性能没话说，就是外场耐磨让人纠结。", dict(hours=12, profile_match=True, neg=[{"tag": "外底磨损快", "severity": "high"}])),
    ("user", "positive", "【模拟网友·6 小时】缓震极限高，大体重也够用。", dict(hours=6)),
    ("official", "neutral", "官方页面（快照）：韦德之道正代旗舰，全掌䨻科技。", dict(platform="official")),
])

# ---- 焦点拒绝 4 双（精简覆盖） ----
add("p-gtcut4", [
    ("blogger", "positive", "【模拟博主 老猫测评】室内速度型后卫的天花板之一。", dict(sponsored=False, hours=8, platform="bilibili")),
    ("blogger", "mixed", "【模拟博主 CourtLab】千万别拿去干水泥：水晶底+泡棉外露，磨一次心疼一次。", dict(sponsored=False, hours=5, neg=[{"tag": "室外磨损极快", "severity": "high"}], platform="bilibili")),
    ("user", "negative", "【模拟网友·水泥地·1 小时】打了一次外场，外底直接起皮。", dict(hours=1, neg=[{"tag": "室外磨损极快", "severity": "high"}])),
    ("user", "negative", "【模拟网友·高脚背】鞋楦窄，压脚背。", dict(hours=2, neg=[{"tag": "偏窄压脚背", "severity": "medium"}])),
    ("user", "positive", "【模拟网友·木地板·10 小时】室内无敌。", dict(hours=10)),
    ("official", "neutral", "官方页面（快照）：GT Cut 系列速度型旗舰。", dict(platform="official")),
])
add("p-lbj23", [
    ("blogger", "mixed", "【模拟博主 老猫测评】ZoomX 泡棉直接做外底触点，水泥地磨损成本高得离谱；重心也高，后卫别想了。", dict(sponsored=False, hours=6, neg=[{"tag": "室外磨损成本高", "severity": "high"}, {"tag": "重心高", "severity": "high"}], platform="bilibili")),
    ("blogger", "positive", "【模拟博主 鞋测局·赞助披露】年度鞋王，配置拉满。", dict(sponsored=True, hours=3, platform="douyin")),
    ("user", "negative", "【模拟网友·水泥地·4 小时】泡棉外底打外场就是烧钱。", dict(hours=4, neg=[{"tag": "室外磨损成本高", "severity": "high"}])),
    ("user", "negative", "【模拟网友·后卫·5 小时】重心高，变向心里没底。", dict(hours=5, profile_match=True, neg=[{"tag": "重心高", "severity": "high"}])),
    ("user", "positive", "【模拟网友·大体重锋线·9 小时】大体重福音，缓震无敌。", dict(hours=9, pos=[{"tag": "大体重缓震好", "severity": "low"}])),
    ("user", "mixed", "【模拟网友】鞋是好鞋，但它是给勒布朗准备的，不是给你我准备的。", dict(hours=7)),
    ("official", "neutral", "官方页面（快照）：全掌可拆卸 ZoomX 中底+碳板+皇冠稳定系统；发售 ¥1399。", dict(platform="official")),
])
add("p-wnz6", [
    ("blogger", "mixed", "【模拟博主 老猫测评】2022 年的鞋了，耐磨确实好，但防侧翻结构是上一个时代的东西。", dict(sponsored=False, hours=5, neg=[{"tag": "防侧翻落后", "severity": "high"}], platform="bilibili")),
    ("blogger", "positive", "【模拟博主 鞋测局】预算有限的外场党可以考虑，尺码记得买小。", dict(sponsored=False, hours=4, platform="bilibili")),
    ("user", "negative", "【模拟网友·窄脚·3 小时】偏大太多，窄脚在里面游泳。", dict(hours=3, profile_match=True, neg=[{"tag": "严重偏大", "severity": "high"}])),
    ("user", "negative", "【模拟网友·9 小时】中底已经衰减了，脚感又硬又死。", dict(hours=9, neg=[{"tag": "中底衰减", "severity": "high"}])),
    ("user", "positive", "【模拟网友·水泥地·15 小时】耐磨是真的好，水泥克星。", dict(hours=15, pos=[{"tag": "耐磨出色", "severity": "low"}])),
    ("official", "neutral", "官方页面（快照，2022）：Why Not Zer0.6，前掌 Zoom Air。", dict(platform="official")),
])
add("p-witness8", [
    ("blogger", "positive", "【模拟博主 老猫测评】EP 版大底就是给外场准备的，这个价位耐磨没对手。", dict(sponsored=False, hours=8, pos=[{"tag": "外场耐磨", "severity": "low"}], platform="bilibili")),
    ("blogger", "mixed", "【模拟博主 CourtLab】支撑和缓震都是及格线水平，别指望太多。", dict(sponsored=False, hours=6, neg=[{"tag": "支撑平平", "severity": "medium"}], platform="bilibili")),
    ("user", "positive", "【模拟网友·水泥地·12 小时】外场口粮鞋，磨不心疼。", dict(hours=12, profile_match=True, pos=[{"tag": "外场耐磨", "severity": "low"}])),
    ("user", "negative", "【模拟网友·6 小时】网面前几场包裹一般，要穿几次才贴合。", dict(hours=6, neg=[{"tag": "初期包裹一般", "severity": "low"}])),
    ("user", "negative", "【模拟网友】42.5 全网断货，气死。", dict(hours=0, profile_match=True, neg=[{"tag": "热门尺码断货", "severity": "medium"}])),
    ("official", "neutral", "官方页面（快照）：LeBron Witness 8 EP，后跟 Max Air+前掌 Phylon。", dict(platform="official")),
])

# 干扰款刷评标记：son14 上市初期零小时五星爆发 vs 真实使用差评
add("p-son14", [
    ("blogger", "mixed", "【模拟博主 老猫测评】滚动感是真的爽，但大底纹路浅，外场长期耐磨我打个问号。", dict(sponsored=False, hours=5, neg=[{"tag": "纹路浅耐磨存疑", "severity": "medium"}], platform="bilibili")),
    ("blogger", "positive", "【模拟博主 鞋测局】宽脚后卫爽鞋，推进感极强。", dict(sponsored=False, hours=4, platform="bilibili")),
    ("user", "positive", "【模拟网友·0.5 小时】五星！开箱就爱了！", dict(hours=0, burst=True, pos=[{"tag": "开箱好评", "severity": "low"}])),
    ("user", "positive", "【模拟网友·0.5 小时】五星好评，性价比无敌！", dict(hours=0, burst=True)),
    ("user", "positive", "【模拟网友·1 小时】冲冲冲，不亏！", dict(hours=1, burst=True)),
    ("user", "negative", "【模拟网友·真实 10 小时】变向时打滑了一次差点崴脚，稳定一般。", dict(hours=10, profile_match=True, neg=[{"tag": "侧向稳定不足", "severity": "high"}])),
    ("user", "negative", "【模拟网友·8 小时】纹路浅，水泥地两周就磨平一块。", dict(hours=8, profile_match=True, neg=[{"tag": "耐磨差", "severity": "medium"}])),
    ("official", "neutral", "官方页面（快照）：音速14，䨻科技薄底快靴。", dict(platform="official")),
])

write("reviews.json", {
    "meta": {
        "note": "全部为模拟评价（synthetic_review）：聚合摘要，主题蒸馏自快照期真实评价主题，非真实用户原话；博主身份虚构并标注赞助状态。",
    },
    "reviews": reviews,
})


# ============ wardrobe_items.json ============
wardrobe = [
    {
        "item_id": "w-jersey-1",
        "category": "jersey",
        "name": "业余联赛队服（主）",
        "color_hex": "#1a3a6e",
        "color_name": "海军蓝",
        "condition": "good",
        "provenance": "user_input",
    },
    {
        "item_id": "w-jersey-2",
        "category": "jersey",
        "name": "业余联赛队服（客）",
        "color_hex": "#e8e4d8",
        "color_name": "米白",
        "condition": "good",
        "provenance": "user_input",
    },
    {
        "item_id": "w-brace-1",
        "category": "ankle_brace",
        "name": "硬质绑带护踝（右脚）",
        "brace_type": "rigid_strap",
        "side": "right",
        "thickness": "thick",
        "must_wear": True,
        "condition": "good",
        "provenance": "user_input",
    },
    {
        "item_id": "w-socks-1",
        "category": "socks",
        "name": "厚款实战球袜 ×3",
        "thickness": "thick",
        "condition": "good",
        "provenance": "user_input",
    },
    {
        "item_id": "w-shoe-old",
        "category": "basketball_shoes",
        "name": "旧实战鞋（2023 年购入）",
        "outsole_tread_remaining_pct": 15,
        "wearing_feel": "worn_out",
        "note": "外底前掌纹路基本磨平，水泥地抓地明显下降",
        "provenance": "user_input",
    },
]
write("wardrobe_items.json", {"items": wardrobe})


# ============ user_profile.json ============
profile = {
    "meta": {"kind": "示例档案", "note": "演示用示例数据（user_input 模拟）；非真实用户"},
    "profile": {
        "height_cm": 178,
        "weight_kg": 78,
        "position": "guard",
        "play_style": "突投结合，每周 2—3 场",
        "foot_width": "narrow",
        "instep": "normal",
        "sizing": {
            "foot_length_mm": 270,
            "normal_eu": 42.5,
            "snug_last_eu": 43,
            "brace_upshift": 0.5,
            "reference_shoes": [
                {"brand_model": "李宁 全城12", "size": "42.5", "feel": "正好"},
                {"brand_model": "Nike 通用款", "size": "43", "feel": "前掌略空"},
            ],
        },
        "injuries": [
            {"type": "ankle_sprain", "side": "right", "status": "past_injury", "note": "既往扭伤史，比赛必戴硬质护踝"},
        ],
        "star_preferences": [
            {"player": "lebron", "display": "勒布朗·詹姆斯", "affinity": 0.8},
            {"player": "wade", "display": "德怀恩·韦德", "affinity": 0.5},
        ],
        "budget": {"hard_cap": 800, "cooling_off_hours": 24},
        "authorization_level": 0,
        "scene_habits": {"usual_court": "outdoor_concrete", "frequency_per_week": 2},
    },
}
write("user_profile.json", profile)


# ============ golden_requirement_profile.json（离线模式画像） ============
def pf(value, conf, quote):
    return {"value": value, "confidence": conf, "evidence_quote": quote, "source": "llm_extract", "user_edited": False}

golden_profile = {
    "fields": {
        "scene_intensity": pf("amateur_match", 0.95, "业余联赛"),
        "position": pf("guard", 0.6, None),
        "price_sensitivity": pf("medium", 0.7, "预算 800"),
        "aesthetics_pull": pf("mild", 0.4, None),
        "performance_focus": pf(["court_grip", "durability", "ankle_support"], 0.9, "室外水泥地……右脚踝旧伤"),
        "body_condition": pf(["ankle_injury"], 0.95, "右脚踝旧伤"),
        "time_pressure": pf("deadline", 0.97, "下周六"),
        "emotional_driver": pf("star_fan", 0.6, "示例档案"),
        "buy_motive": pf("self", 0.95, "帮我看看"),
        "experience_level": pf("veteran", 0.55, None),
    },
    "overall_confidence": 0.86,
    "source_input": "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋",
    "fallback_used": False,
    "weight_prior": "amateur_match",
    "hard_constraints": {
        "budget": 800,
        "court": "outdoor_concrete",
        "deadline_days": 6,
        "brace_required": True,
        "star_player": "lebron",
        "size_hint": None,
    },
}
write("golden_requirement_profile.json", golden_profile)

print("all data files written")
