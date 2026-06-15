#!/usr/bin/env python3
"""Export source-derived evidence for mobile task generation.

This script intentionally does not infer runtime DB contents. It scans source,
resource, fixture, and seed files and emits compact evidence with exact file refs
so downstream agents can ground parameters in source-visible facts instead of
hallucinating database values.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any

TEXT_EXTS = {
    ".kt", ".java", ".py", ".js", ".jsx", ".ts", ".tsx", ".dart", ".swift",
    ".xml", ".json", ".jsonl", ".yaml", ".yml", ".toml", ".sql", ".csv",
    ".md", ".txt", ".properties", ".gradle", ".graphql",
}
DB_EXTS = {".db", ".sqlite", ".sqlite3"}
SKIP_DIRS = {
    ".git", ".gradle", ".idea", ".dart_tool", "build", "dist", "node_modules",
    "__pycache__", ".venv", "venv", "Pods", "DerivedData",
}
STRING_RE = re.compile(r'(?P<quote>"""|\'\'\'|"|\')(?P<value>(?:\\.|(?!\1).)*?)(?P=quote)', re.S)
XML_STRING_RE = re.compile(r'<string\s+name=["\'](?P<name>[^"\']+)["\'][^>]*>(?P<value>.*?)</string>', re.S)
SQL_INSERT_RE = re.compile(r'insert\s+into\s+(?P<table>[\w.]+)\s*(?:\((?P<cols>[^)]*)\))?\s*values\s*(?P<values>.+?);', re.I | re.S)
CREATE_TABLE_RE = re.compile(r'create\s+table\s+(?:if\s+not\s+exists\s+)?(?P<table>[\w.]+)\s*\((?P<body>.*?)\);', re.I | re.S)


def is_probably_text(path: Path) -> bool:
    return path.suffix.lower() in TEXT_EXTS or path.name.lower() in {"strings.xml", "androidmanifest.xml"}


def iter_files(root: Path, max_file_bytes: int):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            path = Path(dirpath) / name
            try:
                if path.stat().st_size > max_file_bytes:
                    continue
            except OSError:
                continue
            if is_probably_text(path) or path.suffix.lower() in DB_EXTS:
                yield path


def rel(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def line_no(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def clean_text(value: str) -> str:
    value = re.sub(r"<[^>]+>", "", value)
    value = value.replace("\\n", " ").replace("\n", " ")
    value = re.sub(r"\s+", " ", value).strip()
    return value


def useful_string(value: str) -> bool:
    if not value or len(value) < 2 or len(value) > 160:
        return False
    if re.fullmatch(r"[{}()\[\].,;:+\-*/_=<>!|&%$#@~`\\]+", value):
        return False
    if value.startswith(("http://", "https://")) and len(value) > 80:
        return False
    return any(ch.isalpha() or "\u4e00" <= ch <= "\u9fff" for ch in value)


def parse_json_records(obj: Any, prefix: str = "") -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if isinstance(obj, dict):
        scalar = {k: v for k, v in obj.items() if isinstance(v, (str, int, float, bool)) or v is None}
        if len(scalar) >= 2:
            records.append({"path": prefix or "$", "fields": scalar})
        for k, v in obj.items():
            records.extend(parse_json_records(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list):
        for i, item in enumerate(obj[:200]):
            records.extend(parse_json_records(item, f"{prefix}[{i}]"))
    return records


def parse_text_file(path: Path, root: Path, max_strings_per_file: int) -> dict[str, Any] | None:
    try:
        text = path.read_text(errors="ignore")
    except Exception:
        return None

    item: dict[str, Any] = {
        "path": rel(path, root),
        "kind": "source_text",
        "size_bytes": path.stat().st_size,
    }

    suffix = path.suffix.lower()
    strings = []

    if suffix == ".xml" or path.name.lower() == "strings.xml":
        resource_strings = []
        for m in XML_STRING_RE.finditer(text):
            val = clean_text(m.group("value"))
            if useful_string(val):
                resource_strings.append({
                    "name": m.group("name"),
                    "value": val,
                    "line": line_no(text, m.start()),
                })
        if resource_strings:
            item["resource_strings"] = resource_strings[:max_strings_per_file]

    if suffix in {".json", ".jsonl"}:
        try:
            if suffix == ".jsonl":
                rows = [json.loads(line) for line in text.splitlines()[:200] if line.strip()]
                records = parse_json_records(rows)
            else:
                records = parse_json_records(json.loads(text))
            if records:
                item["structured_records"] = records[:80]
        except Exception as exc:
            item["json_parse_error"] = str(exc)[:120]

    if suffix == ".sql":
        tables = []
        inserts = []
        for m in CREATE_TABLE_RE.finditer(text):
            tables.append({"table": m.group("table"), "body": clean_text(m.group("body"))[:500], "line": line_no(text, m.start())})
        for m in SQL_INSERT_RE.finditer(text):
            inserts.append({
                "table": m.group("table"),
                "columns": clean_text(m.group("cols") or ""),
                "values_preview": clean_text(m.group("values"))[:500],
                "line": line_no(text, m.start()),
            })
        if tables:
            item["sql_tables"] = tables[:50]
        if inserts:
            item["sql_inserts"] = inserts[:80]

    for m in STRING_RE.finditer(text):
        val = clean_text(m.group("value"))
        if useful_string(val):
            strings.append({"value": val, "line": line_no(text, m.start())})
            if len(strings) >= max_strings_per_file:
                break
    if strings:
        item["string_literals"] = strings

    if any(k in item for k in ("resource_strings", "structured_records", "sql_tables", "sql_inserts", "string_literals")):
        return item
    return None


def parse_sqlite_file(path: Path, root: Path, max_rows_per_table: int) -> dict[str, Any] | None:
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    except Exception:
        return None
    try:
        conn.row_factory = sqlite3.Row
        tables = []
        for row in conn.execute("select name, sql from sqlite_master where type='table' and name not like 'sqlite_%' order by name"):
            name = row["name"]
            cols = [dict(r) for r in conn.execute(f"pragma table_info({name!r})")]
            count = None
            sample = []
            try:
                count = conn.execute(f"select count(*) from {name!r}").fetchone()[0]
                sample_rows = conn.execute(f"select * from {name!r} limit ?", (max_rows_per_table,)).fetchall()
                for sr in sample_rows:
                    sample.append({k: sr[k] for k in sr.keys() if isinstance(sr[k], (str, int, float, type(None)))})
            except Exception:
                pass
            tables.append({"table": name, "schema": row["sql"], "columns": cols, "row_count": count, "sample_rows": sample})
        return {"path": rel(path, root), "kind": "sqlite_db", "tables": tables} if tables else None
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser(description="Export compact source-derived evidence for mobile task generation")
    ap.add_argument("source_root", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--max-file-bytes", type=int, default=512_000)
    ap.add_argument("--max-files", type=int, default=2000)
    ap.add_argument("--max-strings-per-file", type=int, default=80)
    ap.add_argument("--max-rows-per-table", type=int, default=20)
    args = ap.parse_args()

    root = args.source_root.resolve()
    evidence = []
    for idx, path in enumerate(iter_files(root, args.max_file_bytes)):
        if idx >= args.max_files:
            break
        if path.suffix.lower() in DB_EXTS:
            item = parse_sqlite_file(path, root, args.max_rows_per_table)
        else:
            item = parse_text_file(path, root, args.max_strings_per_file)
        if item:
            evidence.append(item)

    out = {
        "schema_version": "source_evidence_export/v1",
        "source_root": str(root),
        "generation_note": "Source-derived facts only. Treat as evidence pointers/candidates, not runtime DB truth unless exported from an actual seed sqlite file.",
        "limits": {
            "max_file_bytes": args.max_file_bytes,
            "max_files": args.max_files,
            "max_strings_per_file": args.max_strings_per_file,
            "max_rows_per_table": args.max_rows_per_table,
        },
        "evidence_count": len(evidence),
        "evidence": evidence,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out, ensure_ascii=False, indent=2))
    print(f"wrote {args.output} with {len(evidence)} evidence entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
