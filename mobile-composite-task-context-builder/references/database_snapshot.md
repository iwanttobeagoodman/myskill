# database_snapshot.json

`database_snapshot.json` is the detailed grounding artifact for IDs, foreign keys, full seed rows, code-generated fixture data, and database-like parameters.

Generate it whenever database/seed/fixture correctness matters:

```bash
python3 scripts/export_database_snapshot.py <source_root> <graph_output_dir>/database_snapshot.json
```

By default the exporter tries to take all rows from discovered SQLite DB files and all records from JSON/JSONL/CSV/TSV/SQL seed files. Use limits only when files are too large:

```bash
python3 scripts/export_database_snapshot.py <source_root> <graph_output_dir>/database_snapshot.json \
  --max-rows-per-table 5000 \
  --max-cell-chars 4000
```

## What it contains

- SQLite databases (`.db`, `.sqlite`, `.sqlite3`):
  - table schema SQL;
  - columns and primary-key info;
  - foreign keys;
  - indexes;
  - row count;
  - exported rows, including detected `id_fields`.
- JSON/JSONL seed or generated data:
  - all scalar record fields;
  - JSON path for each record;
  - detected ID-like fields.
- CSV/TSV seed data:
  - columns;
  - row index;
  - detected ID-like fields;
  - full scalar row values.
- SQL seed files:
  - `CREATE TABLE` blocks;
  - `INSERT` statements with table, columns, raw values, and line numbers.

## Mandatory downstream rule

For any database-like parameter, especially `id`, `*_id`, UUID/GUID, token, key, slug, code, foreign key, relation target, or generated fixture value:

1. cite `database_snapshot.json` with exact `path` + `table` + `row_index` / `json_path` / `line`; or
2. cite verified simple-task evidence; or
3. create it explicitly in graph-local initialization.

If none of these is possible, reject the parameter as unsupported. Do not infer or invent IDs from source code names, UI labels, or common patterns.

## Relationship to other artifacts

- `database_snapshot.json`: full/fine-grained data and IDs. Use this for concrete parameters.
- `source_evidence_export.json`: broader source evidence and useful strings. Use this for discovery and additional references.
- `graph_context.json`: compact action/content index. Link to the snapshot; do not duplicate all rows there.

UI visibility is separate: database snapshot proves source/seed existence, not that the solver can see a value. THINK still requires UI-visible/UI-verified proof.
