"""Bing 图片异步接口侦察：抓高清商品图 URL。"""
import json
import re

import httpx

QUERIES = {
    "p-qc14e": "李宁 全城14 ENCORE 篮球鞋",
    "p-kai1": "安踏 KAI1 欧文一代 篮球鞋",
    "p-wow11": "李宁 韦德之道11 篮球鞋",
    "p-gtcut4": "Nike GT Cut 4 篮球鞋",
    "p-lbj23": "Nike LeBron 23 篮球鞋",
    "p-wnz6": "Jordan Why Not Zer0.6",
    "p-witness8": "Nike LeBron Witness 8",
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
}

with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=20) as client:
    for pid, q in QUERIES.items():
        try:
            r = client.get(
                "https://cn.bing.com/images/async",
                params={"q": q, "first": 1, "count": 10, "mmasync": 1},
            )
            # murl":"..." 高清原图地址
            murls = re.findall(r'murl&quot;:&quot;(.*?)&quot;', r.text)
            if not murls:
                murls = re.findall(r'"murl"\s*:\s*"(.*?)"', r.text)
            print(f"{pid}: {len(murls)} candidates, status {r.status_code}")
            for u in murls[:2]:
                print("   ", u[:110])
        except Exception as e:
            print(f"{pid}: {type(e).__name__}")
