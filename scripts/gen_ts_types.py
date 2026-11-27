"""从 contracts/*.json 生成 TypeScript 类型到 apps/web/src/types/contracts.ts。

生成器是简化实现（覆盖本项目用到的 schema 特性），保证单向事实源：
contracts/*.json → TS 类型。禁止手改生成文件。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTRACTS = ROOT / "contracts"
OUT = ROOT / "apps" / "web" / "src" / "types" / "contracts.ts"

REF_MAP = {
    "provenance.json": "Provenance",
    "fit_report.json": "FitReport",
    "price_quote.json": "PriceQuote",
}


def ts_type(schema: dict, name_hint: str, defs_out: list, depth: int = 0, owner: str = "") -> str:
    if "$ref" in schema:
        ref = schema["$ref"]
        if ref.startswith("#/definitions/"):
            return pascal(owner + "_" + ref.split("/")[-1])
        return REF_MAP.get(ref, "unknown")
    if "const" in schema:
        return json.dumps(schema["const"])
    if "enum" in schema:
        return " | ".join(json.dumps(v) for v in schema["enum"])
    t = schema.get("type")
    if isinstance(t, list):
        parts = [ts_type({**schema, "type": x}, name_hint, defs_out, depth, owner) for x in t if x != "null"]
        base = " | ".join(parts) if parts else "unknown"
        return f"({base}) | null" if "null" in t else base
    if t == "string":
        return "string"
    if t in ("integer", "number"):
        return "number"
    if t == "boolean":
        return "boolean"
    if t == "array":
        inner = ts_type(schema.get("items", {}), name_hint + "Item", defs_out, depth + 1, owner)
        return f"{inner}[]" if re.match(r"^[\w\[\] |()'\"-]+$", inner) and "{" not in inner else f"Array<{inner}>"
    if t == "object" or "properties" in schema:
        props = schema.get("properties", {})
        req = set(schema.get("required", []))
        lines = ["{"]
        for key, sub in props.items():
            opt = "" if key in req else "?"
            comment = sub.get("description", "") if isinstance(sub, dict) else ""
            if comment:
                lines.append(f"  /** {comment} */")
            key_str = key if re.match(r"^[A-Za-z_]\w*$", key) else json.dumps(key)
            lines.append(f"  {key_str}{opt}: {ts_type(sub, key, defs_out, depth + 1, owner)};")
        add = schema.get("additionalProperties")
        if isinstance(add, dict) and add:
            lines.append(f"  [key: string]: {ts_type(add, name_hint + 'Extra', defs_out, depth + 1, owner)};")
        lines.append("}")
        return "\n".join(lines)
    return "unknown"


def pascal(name: str) -> str:
    acro = {"sse": "SSE", "sku": "SKU", "id": "Id", "url": "URL", "llm": "LLM", "ts": "TS"}
    return "".join(acro.get(part.lower(), part.capitalize() or "_") for part in re.split(r"[_\-.]", name))


def emit_schema(stem: str, schema: dict) -> str:
    name = pascal(stem)
    chunks = []
    defs = schema.get("definitions", {})
    for def_name, def_schema in defs.items():
        tn = ts_type(def_schema, def_name, [], 0, stem)
        chunks.append(f"export type {pascal(stem + '_' + def_name)} = {tn};\n")
    body = ts_type(schema, name, [], 0, stem)
    if body.startswith("{"):
        chunks.append(f"export type {name} = {body};\n")
    else:
        chunks.append(f"export type {name} = {body};\n")
    return "\n".join(chunks)


def main() -> None:
    parts = [
        "/* eslint-disable */",
        "// GENERATED FILE — 由 scripts/gen_ts_types.py 从 contracts/*.json 生成，禁止手改",
        "",
    ]
    for path in sorted(CONTRACTS.glob("*.json")):
        schema = json.loads(path.read_text(encoding="utf-8"))
        desc = schema.get("description", "")
        if desc:
            parts.append(f"/** {desc} */")
        parts.append(emit_schema(path.stem, schema))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(parts), encoding="utf-8")
    print(f"generated -> {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
