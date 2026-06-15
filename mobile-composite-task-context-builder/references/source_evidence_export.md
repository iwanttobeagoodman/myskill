# source_evidence_export.json

`source_evidence_export.json` is a broad source-grounding cache used to reduce parameter hallucination when downstream agents cannot access or are not given the live database.

Generate it before or while creating `graph_context.json`:

```bash
python3 scripts/export_source_evidence.py <source_root> <graph_output_dir>/source_evidence_export.json
```

## What it contains

The exporter scans source/resource/fixture/seed files and emits exact evidence refs:

- Android/resources XML string values with file and line;
- JSON/JSONL structured records with object paths and scalar fields;
- SQL table declarations and insert previews;
- bundled SQLite schemas, row counts, and limited sample rows;
- useful source-code string literals with file and line.

The artifact uses:

```json
{
  "schema_version": "source_evidence_export/v1",
  "source_root": "...",
  "generation_note": "...",
  "evidence_count": 0,
  "evidence": []
}
```

## How downstream agents should use it

- Use it as the first place to find source-backed candidate parameters.
- Cite exact refs (`path`, `line`, `table`, JSON `path`, or sample row) when selecting any database-like parameter not already proven by a verified task.
- Treat SQLite sample rows and SQL inserts as stronger candidate evidence than generic string literals.
- Treat source literals/resources as candidates only; do not assume they exist in runtime DB unless the source shows seeding or the value is from an actual seed DB/exported fixture.
- Do not treat a value as UI-visible solely because it appears in the export. UI visibility still needs rendering evidence, verified task evidence, or manual UI evidence.
- If no export-backed or verified-task-backed value exists, either create graph-local initialization for that value or reject the parameter as unsupported.

## Recommended graph_context links

In `graph_context.json`, include the export path in `source_roots` or `evidence_entry_points`, for example:

```json
{
  "source_roots": {
    "source_evidence_export": ".../source_evidence_export.json"
  },
  "evidence_entry_points": [
    {
      "ref_id": "source_evidence_export",
      "kind": "source_evidence_export",
      "path": ".../source_evidence_export.json",
      "why_useful": "Ground source-derived candidate parameters and seed content without hallucinating DB values."
    }
  ]
}
```
