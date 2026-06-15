#!/usr/bin/env python3
"""Export detailed database / seed-data snapshots for mobile task generation.

Goal: prevent hallucinated IDs and generated-data parameter mistakes.

The output is intentionally more detailed than graph_context.json. Downstream
agents should look here whenever they need concrete IDs, foreign keys, seed
records, generated fixture values, or DB-like task parameters.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any

DB_EXTS = {".db", ".sqlite", ".sqlite3"}
DATA_EXTS = {".json", ".jsonl", ".csv", ".tsv", ".sql"}
SKIP_DIRS = {
    ".git", ".gradle", ".idea", ".dart_tool", "build", "dist", "node_modules",
    "__pycache__", ".venv", "venv", "Pods", "DerivedData",
}
ID_KEY_RE = re.compile(r"(^id$|_id$|Id$|ID$|uuid|guid|key$|token$|slug$|code$|foreign|ref)")
CREATE_TABLE_RE = re.compile(r'create\s+table\s+(?:if\s+not\s+exists\s+)?[`"\[]?(?P<table>[\w.]+)[`"\]]?\s*\((?P<body>.*?)\);', re.I | re.S)
INSERT_RE = re.compile(r'insert\s+(?:or\s+\w+\s+)?into\s+[`"\[]?(?P<table>[\w.]+)[`"\]]?\s*(?:\((?P<cols>[^)]*)\))?\s*values\s*(?P<values>.+?);', re.I | re.S)


def rel(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def iter_candidate_files(root: Path, max_file_bytes: int | None):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            path = Path(dirpath) / name
            suffix = path.suffix.lower()
            if suffix not in DB_EXTS and suffix not in DATA_EXTS:
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if max_file_bytes is not None and size > max_file_bytes:
                continue
            yield path


def json_safe_value(v: Any, max_cell_chars: int) -> Any:
    if isinstance(v, bytes):
        return {"__bytes_len__": len(v), "preview_hex": v[:32].hex()}
    if isinstance(v, str) and len(v) > max_cell_chars:
        return {"__truncated__": True, "len": len(v), "preview": v[:max_cell_chars]}
    return v


def detect_id_fields_from_row(row: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in row.items() if ID_KEY_RE.search(str(k))}


def line_no(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def export_sqlite(path: Path, root: Path, max_rows_per_table: int | None, max_cell_chars: int) -> dict[str, Any] | None:
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    except Exception as exc:
        return {"path": rel(path, root), "kind": "sqlite_db", "open_error": str(exc)}

    try:
        conn.row_factory = sqlite3.Row
        db: dict[str, Any] = {
            "path": rel(path, root),
            "kind": "sqlite_db",
            "tables": [],
        }
        table_rows = conn.execute(
            "select name, sql from sqlite_master where type='table' and name not like 'sqlite_%' order by name"
        ).fetchall()
        for t in table_rows:
            name = t["name"]
            table: dict[str, Any] = {
                "table": name,
                "schema_sql": t["sql"],
                "columns": [],
                "foreign_keys": [],
                "indexes": [],
                "row_count": None,
                "id_columns": [],
                "rows": [],
            }
            try:
                cols = conn.execute(f"pragma table_info({name!r})").fetchall()
                table["columns"] = [dict(c) for c in cols]
                table["id_columns"] = [c["name"] for c in cols if c["pk"] or ID_KEY_RE.search(c["name"])]
            except Exception as exc:
                table["columns_error"] = str(exc)
            try:
                table["foreign_keys"] = [dict(r) for r in conn.execute(f"pragma foreign_key_list({name!r})").fetchall()]
            except Exception as exc:
                table["foreign_keys_error"] = str(exc)
            try:
                table["indexes"] = [dict(r) for r in conn.execute(f"pragma index_list({name!r})").fetchall()]
            except Exception as exc:
                table["indexes_error"] = str(exc)
            try:
                table["row_count"] = conn.execute(f"select count(*) from {name!r}").fetchone()[0]
                query = f"select * from {name!r}"
                if max_rows_per_table is not None:
                    query += f" limit {int(max_rows_per_table)}"
                rows = conn.execute(query).fetchall()
                for idx, row in enumerate(rows):
                    obj = {k: json_safe_value(row[k], max_cell_chars) for k in row.keys()}
                    table["rows"].append({
                        "row_index": idx,
                        "id_fields": detect_id_fields_from_row(obj),
                        "values": obj,
                    })
                if max_rows_per_table is not None and table["row_count"] and table["row_count"] > max_rows_per_table:
                    table["truncated_rows"] = True
                    table["row_export_limit"] = max_rows_per_table
            except Exception as exc:
                table["rows_error"] = str(exc)
            db["tables"].append(table)
        return db
    finally:
        conn.close()


def walk_json_records(obj: Any, path: str = "$", records: list[dict[str, Any]] | None = None, max_cell_chars: int = 1000):
    if records is None:
        records = []
    if isinstance(obj, dict):
        scalar_fields = {
            k: json_safe_value(v, max_cell_chars)
            for k, v in obj.items()
            if isinstance(v, (str, int, float, bool)) or v is None
        }
        if scalar_fields:
            records.append({
                "json_path": path,
                "id_fields": detect_id_fields_from_row(scalar_fields),
                "fields": scalar_fields,
            })
        for k, v in obj.items():
            child = f"{path}.{k}" if path != "$" else f"$.{k}"
            walk_json_records(v, child, records, max_cell_chars)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            walk_json_records(v, f"{path}[{i}]", records, max_cell_chars)
    return records


def export_json(path: Path, root: Path, max_cell_chars: int) -> dict[str, Any]:
    item = {"path": rel(path, root), "kind": "json_records", "records": []}
    try:
        text = path.read_text(errors="ignore")
        if path.suffix.lower() == ".jsonl":
            for i, line in enumerate(text.splitlines(), start=1):
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                    recs = walk_json_records(obj, f"$line[{i}]", max_cell_chars=max_cell_chars)
                    for r in recs:
                        r["line"] = i
                    item["records"].extend(recs)
                except Exception as exc:
                    item.setdefault("parse_errors", []).append({"line": i, "error": str(exc)})
        else:
            item["records"] = walk_json_records(json.loads(text), max_cell_chars=max_cell_chars)
    except Exception as exc:
        item["parse_error"] = str(exc)
    return item


def export_csv_file(path: Path, root: Path, max_cell_chars: int) -> dict[str, Any]:
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    item = {"path": rel(path, root), "kind": "delimited_records", "delimiter": delimiter, "rows": []}
    try:
        with path.open(newline="", errors="ignore") as f:
            reader = csv.DictReader(f, delimiter=delimiter)
            item["columns"] = reader.fieldnames or []
            for idx, row in enumerate(reader):
                values = {k: json_safe_value(v, max_cell_chars) for k, v in row.items()}
                item["rows"].append({"row_index": idx, "id_fields": detect_id_fields_from_row(values), "values": values})
    except Exception as exc:
        item["parse_error"] = str(exc)
    return item


def export_sql_file(path: Path, root: Path) -> dict[str, Any]:
    item = {"path": rel(path, root), "kind": "sql_seed", "tables": [], "inserts": []}
    try:
        text = path.read_text(errors="ignore")
    except Exception as exc:
        item["parse_error"] = str(exc)
        return item
    for m in CREATE_TABLE_RE.finditer(text):
        item["tables"].append({
            "table": m.group("table"),
            "line": line_no(text, m.start()),
            "body": re.sub(r"\s+", " ", m.group("body")).strip(),
        })
    for m in INSERT_RE.finditer(text):
        cols = m.group("cols") or ""
        item["inserts"].append({
            "table": m.group("table"),
            "line": line_no(text, m.start()),
            "columns": [c.strip().strip('`"[]') for c in cols.split(",") if c.strip()],
            "values_raw": re.sub(r"\s+", " ", m.group("values")).strip(),
        })
    return item


def main() -> int:
    ap = argparse.ArgumentParser(description="Export full DB/seed-data snapshot with IDs and rows")
    ap.add_argument("source_root", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--max-file-bytes", type=int, default=0, help="0 means no limit")
    ap.add_argument("--max-rows-per-table", type=int, default=0, help="0 means export all rows")
    ap.add_argument("--max-cell-chars", type=int, default=4000)
    args = ap.parse_args()

    root = args.source_root.resolve()
    max_file_bytes = None if args.max_file_bytes == 0 else args.max_file_bytes
    max_rows = None if args.max_rows_per_table == 0 else args.max_rows_per_table

    databases = []
    seed_files = []
    for path in iter_candidate_files(root, max_file_bytes):
        suffix = path.suffix.lower()
        if suffix in DB_EXTS:
            databases.append(export_sqlite(path, root, max_rows, args.max_cell_chars))
        elif suffix in {".json", ".jsonl"}:
            seed_files.append(export_json(path, root, args.max_cell_chars))
        elif suffix in {".csv", ".tsv"}:
            seed_files.append(export_csv_file(path, root, args.max_cell_chars))
        elif suffix == ".sql":
            seed_files.append(export_sql_file(path, root))

    out = {
        "schema_version": "database_snapshot/v1",
        "source_root": str(root),
        "generation_note": "Detailed DB/seed snapshot for concrete IDs, foreign keys, generated fixture data, and task parameters. Prefer this over inference from source code.",
        "limits": {
            "max_file_bytes": args.max_file_bytes,
            "max_rows_per_table": args.max_rows_per_table,
            "max_cell_chars": args.max_cell_chars,
        },
        "databases": databases,
        "seed_files": seed_files,
        "grounding_rules": [
            "Use exact id_fields/foreign_keys/rows from this file for DB-like parameters.",
            "If a needed ID is absent here and not created by graph-local initialization, do not invent it.",
            "For code-generated seed data, cite the seed file path plus json_path/row_index/line.",
            "This proves data existence in source/seed artifacts; UI visibility still requires UI/rendering evidence."
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out, ensure_ascii=False, indent=2))
    db_count = len([d for d in databases if d])
    print(f"wrote {args.output} with {db_count} sqlite dbs and {len(seed_files)} seed/data files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
