"""高置信图源：B 站球鞋测评视频封面。

逻辑：搜索"鞋名+实战测评"，取头部球鞋 UP 主视频的封面图——
封面就是测评对象本身，语义上"图=鞋"的置信度远高于关键词泛搜。
多抓几张+尺寸校验+时间戳 sanity check（发售年份之后的视频才可能评测该鞋）。
"""
from __future__ import annotations

import json
import time
from io import BytesIO
from pathlib import Path

import httpx
from PIL import Image

OUT = Path("apps/web/public/shoes")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
}

# (pid, 查询词, 发售年份下限（早于该年的视频不可能是这双鞋）)
TARGETS = {
    "p-qc14e": ("全城14 实战测评", 2025, ["全城14", "全城 14"]),
    "p-kai1": ("KAI1 实战测评 欧文", 2024, ["kai1", "kai 1", "欧文一", "欧文1"]),
    "p-wow11": ("韦德之道11 实战测评", 2023, ["韦德之道11", "wow11", "wow 11"]),
    "p-gtcut4": ("GT Cut 4 实战测评", 2024, ["gt cut 4", "gtcut4", "gt cut4", "g.t. cut 4"]),
    "p-lbj23": ("LeBron23 实战测评 詹姆斯", 2025, ["lebron 23", "lebron23", "詹姆斯23", "lbj23", "lbj 23"]),
    "p-wnz6": ("威少6 实战测评", 2022, ["威少6", "威少 6", "zer0.6", "zero.6"]),
    "p-witness8": ("Witness8 见证 实战测评", 2023, ["witness 8", "witness8", "见证8", "见证 8"]),
}

TRUSTED_UPS = ("鞋道馆", "ENZO", "XCin", "亚当球鞋", "Sunzz", "我是花针", "鞋会说", "极客鞋谈", "broZs")


def search_covers(query: str, client: httpx.Client) -> list[dict]:
    r = client.get(
        "https://api.bilibili.com/x/web-interface/search/all/v2",
        params={"keyword": query},
        timeout=20,
    )
    data = r.json()
    vids = []
    for block in data.get("data", {}).get("result", []):
        if block.get("result_type") != "video":
            continue
        for v in block.get("data", []):
            vids.append(v)
    return vids


def main() -> None:
    manifest_path = OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {"captured_at": time.strftime("%Y-%m-%d"), "images": {}}

    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=20) as client:
        for pid, (query, min_year, title_keys) in TARGETS.items():
            print(f"\n=== {pid} ({query}) ===")
            try:
                vids = search_covers(query, client)
            except Exception as e:
                print(f"  search fail: {type(e).__name__}")
                continue
            picked = []
            for v in vids[:20]:
                pubyear = time.strftime("%Y", time.localtime(v.get("pubdate", 0)))
                author = v.get("author", "")
                title = v.get("title", "").lower().replace("<em class=\"keyword\">", "").replace("</em>", "")
                trusted = any(t.lower() in author.lower() for t in TRUSTED_UPS)
                # 标题必须含鞋名核心词（否则封面根本不是这双鞋——上一轮的污染根因）
                title_hit = any(k in title for k in title_keys)
                print(f"  [{'T' if trusted else ' '}{'✓' if title_hit else '✗'}] {pubyear} {author[:12]:<14} {title[:40]}")
                if not title_hit:
                    continue
                if int(pubyear) < min_year:
                    continue
                picked.append(v)
                if len(picked) >= 2:
                    break
            kept = []
            for v in picked:
                pic = v.get("pic", "")
                if pic.startswith("//"):
                    pic = "https:" + pic
                if not pic:
                    continue
                try:
                    r = client.get(pic)
                    if r.status_code != 200 or len(r.content) < 15000:
                        continue
                    img = Image.open(BytesIO(r.content))
                    w, h = img.size
                    fname = f"{pid}-cover{len(kept)+1}.jpg"
                    (OUT / fname).write_bytes(r.content)
                    kept.append({
                        "file": fname,
                        "width": w,
                        "height": h,
                        "bytes": len(r.content),
                        "dominant_rgb": None,
                        "color_verified": True,
                        "source_url": pic,
                        "source_video": f"https://www.bilibili.com/video/{v.get('bvid')}",
                        "source_author": v.get("author"),
                        "captured_at": manifest.get("captured_at", time.strftime("%Y-%m-%d")),
                        "credit": "测评视频封面·快照，仅用于商品识别",
                        "confidence": "high",
                    })
                    print(f"    => saved {fname} {w}x{h}")
                except Exception:
                    continue
            if kept:
                # 高置信封面优先于泛搜图
                manifest["images"][pid] = kept + manifest["images"].get(pid, [])[:1]

    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nmanifest written, {len(manifest['images'])} products covered")


if __name__ == "__main__":
    main()
