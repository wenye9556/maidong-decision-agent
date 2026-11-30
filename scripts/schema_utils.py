"""契约加载与校验工具。

JSON Schema 文件（contracts/*.json）是前后端共享的单一事实源。
- Python 侧用 jsonschema 校验实例（跨文件 $ref 通过 registry 解析）
- TS 类型由 gen_ts_types.py 从同一批 schema 生成
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import jsonschema
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT7

CONTRACTS_DIR = Path(__file__).resolve().parent.parent / "contracts"


def load_schemas() -> dict[str, dict]:
    schemas = {}
    for path in sorted(CONTRACTS_DIR.glob("*.json")):
        schemas[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return schemas


def build_registry(schemas: dict[str, dict]) -> tuple[Registry, dict[str, Resource]]:
    resources = {}
    for name, schema in schemas.items():
        uri = schema.get("$id", f"{name}.json")
        res = Resource.from_contents(schema, default_specification=DRAFT7)
        resources[uri] = res
    registry = Registry()
    for uri, res in resources.items():
        registry = registry.with_resource(uri, res)
    return registry, resources


def validator_for(name: str, schemas: dict | None = None, registry: Registry | None = None):
    """返回一个 validate(instance) 函数，失败抛 jsonschema.ValidationError。"""
    if schemas is None:
        schemas = load_schemas()
    if registry is None:
        registry, _ = build_registry(schemas)
    schema = schemas[name]

    def validate(instance: Any) -> None:
        jsonschema.validate(instance=instance, schema=schema, registry=registry)

    return validate


def validate_instance(name: str, instance: Any) -> list[str]:
    """校验实例，返回错误列表（空=通过）。"""
    schemas = load_schemas()
    registry, _ = build_registry(schemas)
    v = jsonschema.validators.validator_for(schemas[name])(schemas[name], registry=registry)
    errors = []
    for err in sorted(v.iter_errors(instance), key=lambda e: tuple(str(p) for p in e.path)):
        path = ".".join(str(p) for p in err.path) or "(root)"
        errors.append(f"{path}: {err.message}")
    return errors
