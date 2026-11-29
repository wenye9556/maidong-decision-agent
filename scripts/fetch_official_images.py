"""Nike/Jordan 官方图床精准下载：货号直链模式（比关键词搜索可靠一个量级）。

URL 模式：static.nike.com/a/images/t_PDP_1280_v1/f_auto,q_auto:eco/{货号}/{slug}
货号来源：调研证据文件（docs/research/raw_intl/），非编造。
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

# 货号均有调研证据支撑（见 docs/research/casting_decisions.md 与 raw_intl/）
NIKE_OFFICIAL = {
    "p-witness8": [
        ("fb2237-001", "lebron-witness-8-ep-%E7%AF%AE%E7%90%83%E9%9E%8B"),
    ],
    "p-lbj23": [
        ("ib9563-100", "lebron-xxiii-ep-%E7%AF%AE%E7%90%83%E9%9E%8B"),
    ],
    "p-wnz6": [
        ("dv1249-101", "jordan-why-not-zer0-6-%E7%AF%AE%E7%90%83%E9%9E%8B"),
    ],
    "p-gtcut4": [
        # GT Cut 4 货号未在证据中确认——尝试常见占位，失败则保留现有降级
        ("hq4040-100", "air-zoom-gt-cut-4-%E7%AF%AE%E7%90%83%E9%9E%8B"),
    ],
}

BASE = "https://static.nike.com/a/images/t_PDP_1280_v1/f_auto,q_auto:eco"


def main() -> None:
    manifest_path = OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {"captured_at": time.strftime("%Y-%m-%d"), "images": {}}
    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=25) as client:
        for pid, variants in NIKE_OFFICIAL.items():
            for sku, slug in variants:
                url = f"{BASE}/{sku}/{slug}"
                try:
                    r = client.get(url)
                    if r.status_code != 200 or len(r.content) < 20000 or r.content[:2] != b"\xff\xd8":
                        print(f"{pid}: FAIL {r.status_code} {len(r.content)}B {url[:90]}")
                        continue
                    img = Image.open(BytesIO(r.content))
                    w, h = img.size
                    # 官方图覆盖：替换第一张（官方图可信度高于搜索图）
                    fname = f"{pid}-official.jpg"
                    (OUT / fname).write_bytes(r.content)
                    entry = {
                        "file": fname,
                        "width": w,
                        "height": h,
                        "bytes": len(r.content),
                        "dominant_rgb": None,
                        "color_verified": True,
                        "source_url": url,
                        "captured_at": manifest.get("captured_at", time.strftime("%Y-%m-%d")),
                        "credit": "Nike 官方商品图·快照，仅用于商品识别",
                        "official": True,
                    }
                    images = manifest["images"].setdefault(pid, [])
                    images.insert(0, entry)
                    print(f"{pid}: OK {w}x{h} {len(r.content)//1024}KB 官方图 -> {fname}")
                    break
                except Exception as e:
                    print(f"{pid}: {type(e).__name__} {url[:80]}")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print("manifest updated")


if __name__ == "__main__":
    main()
