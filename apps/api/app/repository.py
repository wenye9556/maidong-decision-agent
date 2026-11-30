"""仓储层：JSON 文件 → 内存领域对象。

设计原则：
- inventory.json 是库存/物流的唯一事实源，skus.json 不重复存 stock（契约一致性）
- 加载时合并 inventory → sku，引擎只看到合并后的视图
- 同一实例内缓存只读 JSON，避免全矩阵评分反复读盘
- 一切读取只读；运行时状态（decision）存内存 journal
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from .config import DATA_DIR


def _load(name: str) -> Any:
    path = DATA_DIR / name
    return json.loads(path.read_text(encoding="utf-8"))


class Repository:
    def __init__(self, data_dir: Path | None = None):
        self.data_dir = data_dir or DATA_DIR

    @lru_cache(maxsize=32)
    def _read(self, name: str) -> Any:
        return json.loads((self.data_dir / name).read_text(encoding="utf-8"))

    @property
    def products(self) -> list[dict]:
        return self._read("products.json")["products"]

    @property
    def products_meta(self) -> dict:
        return self._read("products.json").get("meta", {})

    @property
    def coupons(self) -> list[dict]:
        return self._read("coupon_rules.json")["coupons"]

    @property
    def skus(self) -> list[dict]:
        """SKU 合并 inventory（库存唯一事实源在 inventory.json）。"""
        inv = {row["sku_id"]: row for row in self._read("inventory.json")["inventory"]}
        merged = []
        for sku in self._read("skus.json")["skus"]:
            row = dict(sku)
            inv_row = inv.get(sku["sku_id"])
            if inv_row:
                row["stock_by_size"] = inv_row["stock_by_size"]
                row["shipping_days"] = inv_row["shipping_days"]
                row["shipping_fee"] = inv_row.get("shipping_fee", 0)
            merged.append(row)
        return merged

    @property
    def price_history(self) -> dict:
        return self._read("price_history.json")

    @property
    def reviews(self) -> list[dict]:
        return self._read("reviews.json")["reviews"]

    @property
    def wardrobe(self) -> list[dict]:
        return self._read("wardrobe_items.json")["items"]

    @property
    def profile(self) -> dict:
        return self._read("user_profile.json")

    @property
    def meta(self) -> dict:
        return self._read("meta.json")

    def product_by_id(self, pid: str) -> dict | None:
        for p in self.products:
            if p["product_id"] == pid:
                return p
        return None

    def skus_for_product(self, pid: str) -> list[dict]:
        return [s for s in self.skus if s["product_id"] == pid]

    def reviews_for_product(self, pid: str) -> list[dict]:
        return [r for r in self.reviews if r["product_id"] == pid]

    def resolve_price_series(self, sku_id: str) -> tuple[list[dict], str, str | None, bool]:
        """返回 (序列, provenance, 实际来源 SKU, 是否做了同商品渠道回退)。

        渠道级价格序列缺失时，允许使用同一商品另一渠道的演示序列，但始终保持
        `synthetic_series` 诚信标注，并保留来源 SKU 供诊断，不把渠道差异伪装成历史事实。
        """
        history = self.price_history
        series_map = history.get("series", {})
        provenance_map = history.get("series_provenance", {})
        exact = series_map.get(sku_id)
        if exact:
            return exact, provenance_map.get(sku_id, "synthetic_series"), sku_id, False

        sku = next((s for s in self.skus if s.get("sku_id") == sku_id), None)
        product_id = (sku or {}).get("product_id")
        token = product_id[2:] if isinstance(product_id, str) and product_id.startswith("p-") else product_id
        if token:
            for source_sku, series in series_map.items():
                if source_sku.startswith(f"s-{token}-") and series:
                    return series, provenance_map.get(source_sku, "synthetic_series"), source_sku, True
        return [], "synthetic_series", None, False

    def price_series_for_sku(self, sku_id: str) -> list[dict]:
        series, _provenance, _source, _fallback = self.resolve_price_series(sku_id)
        return series


@lru_cache(maxsize=1)
def get_repo() -> Repository:
    return Repository()
