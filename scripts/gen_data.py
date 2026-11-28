"""数据铸造器：8 份 JSON（28 鞋型/42 SKU）+ golden 画像。

注意：会覆盖人工整理的数据文件；仅用于重建演示数据。运行后必须执行校验器并重新录制黄金轨迹。

闸数推演（黄金画像下漏斗必须精确 [28,12,9,6,3]）：
- 28 = 14 户外 + 14 非户外
- G1 死 16：非户外 14 + 户外软底 2（precision7/renew）→ 12 存活
- G2 死 3：witness8（42.5 无货）+ fanwu6（43 无货）+ ag7（物流 7 天）→ 9
- G3 死 3：wow12(1199) + yushuai20(849) + luka4(919) → 6
- G4 死 3：lbj23（护踝冲突+重心）+ wnz6（无防侧翻）+ son14（稳定 medium）→ 3 存活（三方案）
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "mock"
OUT.mkdir(parents=True, exist_ok=True)

CAPTURED = "2026-11-28"
EA = "expert_assessment"
MS = "manual_snapshot"
OS = "official_snapshot"


def P(
    pid, brand, model, courts, traction, durability, stability, torsion,
    brace, breakin, width, length, instep, weight, role,
    *,
    generation=None, signature=None, positions=("all",), weight_class="medium",
    cushion_level="medium", cushion_feel="balanced", cushion_setup=None,
    heel_lockdown=7, outrigger=True, vent="average", dirt=6,
    heat=None, vers=None, style=None, msrp=None, themes=None, urls=None,
    durability_risks=None, sock="any", upper=None,
):
    attribute_provenance = {
        "dusty_court_traction": EA,
        "outsole_durability": EA,
        "lateral_stability": EA,
        "heel_lockdown": EA,
        "torsion_support": OS,
        "outrigger": EA,
        "cushion_setup": OS,
        "cushion_level": EA,
        "breakin_sessions_required": EA,
        "ankle_brace_compatible": EA,
        "fit_width_bias": EA,
        "fit_length_bias": EA,
        "instep_pressure_risk": EA,
        "weight_grams": MS,
        "ventilation_rep": EA,
    }
    return {
        "product_id": pid,
        "brand": brand,
        "model": model,
        "generation": generation,
        "signature_line": signature,
        "name_usage_note": "名称仅用于商品识别，不表示合作或背书",
        "position_tags": list(positions),
        "play_style_tags": [],
        "weight_class": weight_class,
        "court_type": courts,
        "dusty_court_traction": traction,
        "outsole_durability": durability,
        "dirt_resistance": dirt,
        "lateral_stability": stability,
        "heel_lockdown": heel_lockdown,
        "torsion_support": torsion,
        "outrigger": outrigger,
        "cushion_setup": cushion_setup,
        "cushion_feel": cushion_feel,
        "cushion_level": cushion_level,
        "breakin_sessions_required": breakin,
        "ankle_brace_compatible": brace,
        "instep_pressure_risk": instep,
        "fit_length_bias": length,
        "fit_width_bias": width,
        "sock_thickness_bias": sock,
        "weight_grams": weight,
        "upper_material": upper,
        "ventilation_rep": vent,
        "durability_risks": durability_risks or [],
        "real_review_themes": themes or [],
        "attribute_provenance": attribute_provenance,
        "msrp_cny": msrp,
        "snapshot_urls": urls or [],
        "narrative_role": role,
        "colorway_heat": heat,
        "versatility": vers,
        "style_match_score": style,
    }


OUTDOOR = ["outdoor_concrete", "outdoor_plastic", "indoor"]
INDOOR_ONLY = ["indoor"]

products = [
    # ============ 三方案（深采） ============
    P("p-qc14e", "李宁", "韦德全城14 ENCORE", OUTDOOR, 9, 8, "high", True, True, 1,
      "true", "long", "medium", 350, "hero_main",
      generation="ENCORE 2026", signature="wade", positions=("guard", "wing", "all"), weight_class="light",
      cushion_level="high", cushion_feel="balanced", cushion_setup="全掌超䨻 + Lightfoam Ultra + EURO PLATE TPU",
      heel_lockdown=8, vent="average", dirt=7, heat=7.5, vers=8.5, style=8.0, msrp=699,
      themes=[
          "缓震软弹适中、启动响应快",
          "包裹锁固感扎实、安全感强",
          "外场耐磨抓地可靠、外底纹路深",
          "后跟鞋帮初期磨脚踝、换厚袜磨合两场缓解",
          "大体重后掌缓震衰减明显",
          "内侧 TPU 异物感、力线内扣争议",
          "皮质版适合瘦脚、编织版适合宽脚",
      ],
      urls=["https://www.shihuo.cn/page/pcGoodsDetail?goodsId=9218907&styleId=1077212250",
            "https://post.smzdm.com/p/al40weqg/"],
      durability_risks=["大体重（85kg+）后掌缓震衰减风险"],
      upper="合成革+织物复合"),

    P("p-kai1", "安踏", "KAI1 欧文一代", OUTDOOR, 7, 6, "high", True, True, 0,
      "true", "true", "low", 390, "hero_easy",
      generation="2024 首发·在售大货", signature="irving", positions=("guard", "all"), weight_class="medium",
      cushion_level="medium", cushion_feel="balanced", cushion_setup="全掌氮科技",
      heel_lockdown=9, vent="good", dirt=6, heat=8.0, vers=9.0, style=8.5, msrp=899,
      themes=[
          "任何脚型脚背都适配、正码正选",
          "中后段锁定完美且可调节",
          "适配广的实战好鞋、舒服脚感类型",
          "配置低但好穿",
          "重心略高包裹一般的少数派评价",
      ],
      urls=["https://www.bilibili.com/video/BV1Ax42117B4",
            "https://www.bilibili.com/video/BV12Y4h6NEd8"],
      durability_risks=["水晶底配色版本外场防滑存疑，建议选橡胶底配色"],
      upper="编织鞋面"),

    P("p-wow11", "李宁", "韦德之道11", OUTDOOR, 8, 5, "high", True, True, 1,
      "narrow", "true", "low", 400, "hero_star",
      generation="WOW11", signature="wade", positions=("guard", "wing", "all"), weight_class="medium",
      cushion_level="high", cushion_feel="balanced", cushion_setup="全掌䨻",
      heel_lockdown=9, vent="average", dirt=5, heat=9.0, vers=8.5, style=9.0, msrp=1399,
      themes=[
          "实战性能 T0 级、适配人群极广",
          "外观配色热度高",
          "外底耐磨橡皮擦质疑",
          "偏窄、高脚背不友好",
          "降价慢、首发价高",
      ],
      urls=["https://www.bilibili.com/video/BV16k3xe8Ea5"],
      durability_risks=["外底耐磨口碑两极（橡皮擦质疑）"],
      upper="编织+热熔"),

    # ============ 焦点拒绝（深采） ============
    P("p-gtcut4", "Nike", "GT Cut 4", INDOOR_ONLY, 9, 3, "high", True, False, 2,
      "narrow", "true", "high", 330, "reject_indoor_flagship",
      generation="GT Cut 4", positions=("guard",), weight_class="light",
      cushion_level="high", cushion_feel="soft", cushion_setup="全掌 ZoomX + Cushlon 框架",
      heel_lockdown=8, vent="good", dirt=4, heat=9.0, vers=7.0, style=8.5, msrp=1399,
      themes=[
          "室内抓地顶级、速度型后卫神鞋",
          "水晶外底、水泥地磨损极快",
          "鞋楦偏窄、高脚背压迫",
          "价格高",
      ],
      durability_risks=["泡棉外底/水晶底室外磨损极快"],
      upper="轻质网面"),

    P("p-lbj23", "Nike", "LeBron 23", OUTDOOR, 7, 5, "medium", True, False, 3,
      "true", "true", "high", 460, "reject_star",
      generation="LEBRON XXIII", signature="lebron", positions=("wing", "big"), weight_class="heavy",
      cushion_level="high", cushion_feel="soft", cushion_setup="全掌可拆卸 ZoomX 中底 + 碳板 + 皇冠稳定系统",
      heel_lockdown=8, vent="average", dirt=5, heat=9.5, vers=7.5, style=8.0, msrp=1399,
      themes=[
          "2025 得物年度鞋王话题度高",
          "全掌 ZoomX 泡棉外底直接触地、水泥地磨损成本高",
          "重心高、对脚踝力量要求高",
          "五折促销、价格跳水快",
          "速度型后卫驾驭困难",
      ],
      urls=["docs/research/raw_intl/tt_lb23.txt"],
      durability_risks=["泡棉外底室外磨损成本高", "重心偏高"],
      upper="复合鞋面"),

    P("p-wnz6", "Jordan", "Why Not Zer0.6", OUTDOOR, 7, 8, "low", False, True, 2,
      "wide", "long", "low", 426, "reject_clearance",
      generation="Zer0.6 (2022)", signature="westbrook", positions=("guard", "wing"), weight_class="heavy",
      cushion_level="medium", cushion_feel="firm", cushion_setup="前掌 Zoom Air",
      heel_lockdown=6, vent="average", dirt=7, heat=4.0, vers=5.0, style=4.5, msrp=899,
      themes=[
          "外底硬度计 75、耐磨出色",
          "尺码偏大明显",
          "中底衰减、脚感偏硬",
          "2022 老款清仓",
      ],
      urls=["docs/research/raw_intl/tt_wnz6.txt"],
      durability_risks=["中底材料年代衰减", "无现代防侧翻结构"],
      upper="多材质拼接"),

    P("p-witness8", "Nike", "LeBron Witness 8 EP", OUTDOOR, 8, 9, "medium", True, True, 1,
      "true", "true", "medium", 380, "reject_oos",
      generation="Witness 8 EP", signature="lebron", positions=("wing", "big", "all"), weight_class="medium",
      cushion_level="medium", cushion_feel="balanced", cushion_setup="后跟 Max Air + 前掌 Phylon",
      heel_lockdown=7, vent="average", dirt=8, heat=5.5, vers=7.5, style=6.5, msrp=799,
      themes=[
          "EP 版厚实耐磨橡胶大底、适合室外水泥高强度",
          "网面鞋面初期包裹一般、穿几次贴合",
          "外场性价比之选",
          "侧向支撑中等",
      ],
      urls=["docs/research/raw_intl/sg_w8r.txt"],
      durability_risks=[],
      upper="网面+合成革"),

    # ============ G3 牺牲品（户外合格但超预算） ============
    P("p-wow12", "李宁", "韦德之道12", OUTDOOR, 9, 7, "high", True, True, 2,
      "narrow", "true", "high", 410, "filler",
      generation="WOW12 2025", signature="wade", positions=("guard", "wing", "all"), weight_class="medium",
      cushion_level="high", cushion_feel="balanced", cushion_setup="旗舰缓震配置",
      heel_lockdown=9, vent="average", dirt=5, heat=9.5, msrp=1399,
      themes=["实战 T0 水桶鞋", "高脚背基本穿不了、偏窄", "价格高降价慢", "库里上脚话题"], durability_risks=["偏窄楦高脚背不友好", "部分配色做工翻车争议"],
      upper="编织"),

    P("p-yushuai20", "李宁", "驭帅20", OUTDOOR, 9, 6, "high", True, True, 2,
      "narrow", "true", "medium", 400, "filler",
      generation="驭帅20 造极", positions=("wing", "guard"), weight_class="medium",
      cushion_level="high", cushion_feel="balanced", cushion_setup="疾䨻科技",
      heel_lockdown=8, vent="average", dirt=6, heat=7.0, msrp=999,
      themes=[
          "抓地力与缓震体验顶级",
          "包裹支撑好、贴地感强",
          "耐磨长期口碑未验证",
          "力线内扣质疑的少数派声音",
      ],
      urls=["https://www.bilibili.com/video/BV1gf6KBBEnS"],
      durability_risks=["耐磨未验证（新品）"], upper="编织"),

    P("p-luka4", "Jordan", "Luka 4", OUTDOOR, 8, 6, "high", True, True, 5,
      "true", "true", "medium", 380, "filler",
      generation="Luka 4", signature="luka", positions=("guard", "wing"), weight_class="medium",
      cushion_level="high", cushion_feel="soft", cushion_setup="全掌 Formula 23 + Cushlon",
      heel_lockdown=8, vent="average", dirt=5, msrp=1099,
      themes=["节奏型打法神器", "需要较长时间磨合踩开", "外底耐磨一般"], durability_risks=["磨合期长"], upper="编织"),

    # ============ G2 牺牲品 ============
    P("p-fanwu6", "李宁", "反伍6", OUTDOOR, 9, 8, "medium", True, True, 1,
      "narrow", "true", "high", 380, "budget_sub",
      generation="反伍6 2026", positions=("guard", "wing"), weight_class="medium",
      cushion_level="medium", cushion_feel="balanced", cushion_setup="全掌超䨻",
      heel_lockdown=7, vent="good", dirt=7, heat=7.0, vers=7.5, style=7.5, msrp=599,
      themes=[
          "抓地吸盘级、外场防滑强",
          "鞋楦偏窄、压脚背",
          "全掌超䨻脚感澎湃",
          "降价慢、发售价坚挺",
      ],
      urls=["https://www.bilibili.com/video/BV1QjNs6KEou"],
      durability_risks=["鞋面耐久一般"], upper="织物"),

    P("p-ag7", "361°", "AG7 阿隆戈登7代", OUTDOOR, 7, 8, "high", True, True, 1,
      "wide", "true", "low", 420, "filler",
      generation="AG7 2026", signature="aaron_gordon", positions=("wing", "big"), weight_class="heavy",
      cushion_level="medium", cushion_feel="balanced", cushion_setup="缓震（锯齿异形外底）",
      heel_lockdown=8, vent="average", dirt=8, heat=5.0, msrp=539,
      themes=["鞋楦宽容宽脚福音", "锋线攻防兼备", "外观争议大", "被外观耽误的性能鞋"],
      urls=["https://www.smzdm.com/p/182601167/"], durability_risks=["重量偏大、后卫不友好"], upper="复合"),

    # ============ G4 牺牲品 ============
    P("p-son14", "李宁", "音速14", OUTDOOR, 7, 5, "medium", True, True, 0,
      "wide", "long", "low", 330, "filler",
      generation="音速14 2026", positions=("guard",), weight_class="light",
      cushion_level="medium", cushion_feel="balanced", cushion_setup="䨻科技（薄底快靴）",
      heel_lockdown=7, vent="good", dirt=5, heat=6.0, msrp=599,
      themes=["滚动感推进感极强", "宽脚后卫爽鞋", "大底纹路偏浅抓地耐磨存疑", "有崴脚案例报告", "上市即低价"],
      durability_risks=["纹路浅耐磨存疑"], upper="网面"),

    # ============ 户外软底易耗（G1 炮灰） ============
    P("p-precision7", "Nike", "Precision 7", OUTDOOR, 6, 4, "medium", False, True, 1, "true", "true", "low", 320, "filler",
      generation="7", cushion_level="low", msrp=499, themes=["入门款", "外底软易磨平"], durability_risks=["软底易耗"], upper="网面"),
    P("p-renew", "Nike", "Renew Elevate 3", OUTDOOR, 6, 3, "low", False, True, 1, "wide", "true", "low", 350, "filler",
      generation="3", cushion_level="low", msrp=549, themes=["入门", "耐磨差"], durability_risks=["软底易耗"], upper="网面"),

    # ============ 非户外 14 双 ============
    P("p-hustle3", "Nike", "GT Hustle 3", INDOOR_ONLY, 8, 4, "medium", True, False, 2, "true", "true", "high", 400, "filler",
      generation="GT Hustle 3", cushion_level="high", msrp=1299,
      themes=["高重心、速度型后卫难驾驭", "脚步平稳对抗型内线向"], durability_risks=["高重心"], upper="网面"),
    P("p-kd19", "Nike", "KD19", INDOOR_ONLY, 9, 3, "high", True, False, 2, "true", "true", "medium", 340, "filler",
      generation="KD19", signature="kd", cushion_level="high", msrp=1299,
      themes=["室内全能"], durability_risks=["水晶底"], upper="网面"),
    P("p-kobe8", "Nike", "Kobe 8 Protro", INDOOR_ONLY, 9, 3, "medium", True, False, 1, "narrow", "true", "medium", 310, "filler",
      generation="Protro", signature="kobe", cushion_level="medium", msrp=1399,
      themes=["情怀溢价高"], durability_risks=["外底薄"], upper="工程网面"),
    P("p-curry12", "Under Armour", "Curry 12", INDOOR_ONLY, 9, 2, "medium", True, False, 0, "true", "true", "low", 320, "filler",
      generation="Curry 12", signature="curry", cushion_level="medium", msrp=1299,
      themes=["FLOW 外底室内抓地顶级", "FLOW 无橡胶外底、水泥地极不耐磨"], durability_risks=["FLOW 外底室外禁用级"], upper="编织"),
    P("p-ja3", "Nike", "JA 3", INDOOR_ONLY, 8, 4, "medium", True, False, 1, "narrow", "true", "medium", 330, "filler",
      generation="JA3", signature="ja", cushion_level="medium", msrp=899, themes=["爆发型后卫"], durability_risks=["耐磨一般"], upper="网面"),
    P("p-harden9", "adidas", "Harden Vol.9", INDOOR_ONLY, 8, 4, "high", True, True, 2, "true", "true", "low", 390, "filler",
      generation="Vol.9", signature="harden", cushion_level="high", msrp=1199, themes=["节奏型"], durability_risks=["水晶底"], upper="复合"),
    P("p-dame10", "adidas", "Dame 10", INDOOR_ONLY, 8, 4, "medium", True, True, 1, "true", "true", "low", 350, "filler",
      generation="Dame 10", signature="dame", cushion_level="medium", msrp=899, themes=["射手后卫"], durability_risks=["耐磨一般"], upper="织物"),
    P("p-trae4", "adidas", "Trae Young 4", INDOOR_ONLY, 8, 3, "medium", False, False, 1, "narrow", "true", "medium", 320, "filler",
      generation="Trae 4", signature="trae", cushion_level="medium", msrp=899, themes=["小快灵"], durability_risks=["无抗扭"], upper="网面"),
    P("p-mb04", "PUMA", "MB.04", INDOOR_ONLY, 8, 3, "medium", True, False, 1, "true", "true", "medium", 360, "filler",
      generation="MB.04", signature="lamelo", cushion_level="medium", msrp=999, themes=["颜值即正义"], durability_risks=["水晶底"], upper="复合"),
    P("p-zoomsep", "Nike", "Zoom Separate 2", INDOOR_ONLY, 7, 4, "medium", True, True, 1, "true", "true", "low", 340, "filler",
      generation="2", cushion_level="medium", msrp=699, themes=["团队款"], durability_risks=["水晶底配色耐磨一般"], upper="网面"),
    P("p-af1", "Nike", "Air Force 1 '07", INDOOR_ONLY, 5, 8, "low", False, False, 0, "true", "true", "low", 400, "filler",
      cushion_level="low", msrp=799, themes=["潮流百搭不是实战鞋"], durability_risks=["非实战鞋"], upper="皮革"),
    P("p-dunk", "Nike", "Dunk Low Retro", INDOOR_ONLY, 5, 7, "low", False, False, 0, "true", "true", "low", 380, "filler",
      cushion_level="low", msrp=749, themes=["潮流款"], durability_risks=["非实战鞋"], upper="皮革"),
    P("p-aj1low", "Jordan", "Air Jordan 1 Low", INDOOR_ONLY, 5, 7, "low", False, False, 0, "true", "true", "low", 390, "filler",
      cushion_level="low", msrp=849, themes=["潮流款"], durability_risks=["非实战鞋"], upper="皮革"),
]

assert len(products) == 28, f"products must be 28, got {len(products)}"
_outdoor = [p for p in products if "outdoor_concrete" in p["court_type"]]
assert len(_outdoor) == 14, f"outdoor must be 14, got {len(_outdoor)}"
_g1_pass = [p for p in _outdoor if p["outsole_durability"] >= 5]
assert len(_g1_pass) == 12, f"G1 pass must be 12, got {len(_g1_pass)}"


def write(name: str, obj) -> None:
    path = OUT / name
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {name} ({path.stat().st_size} bytes)")


write("products.json", {
    "meta": {
        "snapshot_id": "snapshot-2026-11-28",
        "captured_at": CAPTURED,
        "note": "真实品牌型号（D25=B），名称仅用于商品识别不表示合作或背书；性能评级=人工研判（expert_assessment），依据见 real_review_themes",
    },
    "products": products,
})
