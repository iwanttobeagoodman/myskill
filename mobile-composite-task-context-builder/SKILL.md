---
name: mobile-composite-task-context-builder
description: Build or refresh compact graph_context.json / graph_content action catalogs for Android mobile composite task synthesis from verified simple tasks, atomic docs, _base.py, layer cache, app source, seed DB/assets, and fixture evidence. Use when graph_context generation feels too heavy for orchestration, when preparing action/content catalogs before graph-builder work, or when auditing UI-visible facts, high-cardinality visible corpora, THINK/SELECT evidence, and subagent handoff context.
---

# Mobile Composite Task Context Builder

Use this skill to build the shared `graph_context.json` artifact consumed by mobile composite graph design and graph-to-task implementation.

This skill owns graph-context generation only. It does **not** design final graph JSONs or Python task files.

## Inputs

Collect paths when available:

- verified simple task definitions, usually `.../tasks/definitions/<app>/simple`;
- atomic docs, if present;
- app `_base.py` and task utilities;
- layer cache and prior verification outputs;
- app source, seed database, seed assets, fixtures, and README/spec files;
- desired `<graph_output_dir>/graph_context.json` destination.

If some paths are unknown, infer them from the repository layout and record uncertainty in `evidence_entry_points` or `risks` rather than blocking.

## Output contract

Produce three artifacts when possible:

1. `database_snapshot.json` using `schema_version: "database_snapshot/v1"` for full/fine-grained DB, seed, fixture, generated-data, ID, and foreign-key grounding;
2. `source_evidence_export.json` using `schema_version: "source_evidence_export/v1"` for broader source evidence;
3. `graph_context.json` using `schema_version: "action_catalog/v1"` as the compact planning index.

Read `references/database_snapshot.md` before exporting DB/seed snapshots. Read `references/source_evidence_export.md` before exporting source evidence. Read `references/graph_context_schema.md` before writing or substantially changing graph context.

`graph_context.json` is an action/content catalog, not a graph-local variable pool. It should help downstream agents answer:

- Which verified actions exist?
- Which action slots, outputs, and consumed objects are valid?
- Which app entities and observable history currently exist?
- Which UI-visible facts may support THINK/SELECT reasoning?
- Where should downstream agents inspect evidence if they need stronger grounding?

It must not decide final graph-local `V_*` bindings, exact THINK questions, SELECT winners, or final task parameters.

## Build workflow

0. **Export database and source evidence first**
   - Run `scripts/export_database_snapshot.py <source_root> <graph_output_dir>/database_snapshot.json` for full DB/seed/fixture/generated-data grounding. Use no row limit by default so ID fields, foreign keys, and generated fixture records are preserved.
   - Run `scripts/export_source_evidence.py <source_root> <graph_output_dir>/source_evidence_export.json` for broader source/resource evidence.
   - Prefer a source root that includes seed assets, fixtures, SQL files, bundled SQLite DBs, resources, generated data files, and app code.
   - Use `database_snapshot.json` as the primary parameter grounding layer for later graph/task generation. Do not ask downstream agents to infer database IDs or generated values from code structure alone.
   - If only source code/resources are available and no seed data exists, mark exported values as source-derived candidates, not guaranteed runtime DB rows.

1. **Index verified actions**
   - Read simple task classes and docs.
   - Extract action intent, slots, output object/state, consumed object/state, preconditions, storage/UI checks, and verified task refs.
   - Generalize beyond example parameters: treat verified task values as examples, not the complete candidate universe.

2. **Map action slots to exported evidence and app data**
   - Inspect `_base.py`, task utilities, source models, repositories, DB schema, seed files, fixtures, `database_snapshot.json`, and `source_evidence_export.json`.
   - For each slot, identify likely source fields/tables/files and whether values are UI-actionable.
   - For ID-like slots (`id`, `*_id`, UUID/GUID, token, key, slug, code, foreign key, relation target), link candidate sources to exact `database_snapshot.json` entries (`path`, `table`, `row_index`, `id_fields`, `json_path`, or SQL `line`).
   - Keep exact candidate lists short in `graph_context.json`; put full/fine-grained rows and IDs in `database_snapshot.json`, and broader source evidence in `source_evidence_export.json`.

3. **Classify current content facts**
   - Summarize current database/content categories that may support natural THINK/SELECT design.
   - Classify every clue-bearing fact as one of:
     - `ui_verified`: verified by UI/task evidence showing the value is rendered;
     - `ui_visible`: source/rendering evidence strongly indicates the value is rendered;
     - `internal_only`: stored or logged but not proven user-visible.
   - Only `ui_verified` and `ui_visible` facts may be suggested for user-facing THINK clues.

4. **Find visible information-anchor surfaces**
   - Identify safe surfaces where graph-local initialization may insert or adjust user-facing content to support harder THINK reasoning.
   - Accept a surface only when visibility is proven by UI/atomic-task/source-rendering evidence, not by schema names alone.
   - Reject log/event-only writes as THINK anchors unless the app visibly renders that log/event content to the user.
   - Record setup safety, cleanup scope, idempotency, and how the solver can see the clue before taking the target action.

5. **Prioritize high-cardinality visible corpora**
   - Prefer large UI-visible collections (records/items/history/messages/etc.) over small top-level lists for deep THINK design.
   - For each useful corpus, record visible record count or estimate, rendered clue fields, access path, join path from clue-bearing record to actionable slot target, and partial-match distractor strategy.
   - Keep this app-agnostic: discover the largest visible content collections for the current app rather than assuming a domain.

6. **Write compact shared guidance**
   - Include relation semantics for `and`, `chain`, `select`, and `think`.
   - Include `subagent_guidance` that states what is shared versus graph-local.
   - Include `evidence_entry_points` so downstream agents can verify details without rediscovering the entire app.
   - Include `database_snapshot.json` and `source_evidence_export.json` paths in `source_roots` or `evidence_entry_points`.
   - Do not include large top-level `parameters` or `variables` arrays unless compatibility explicitly requires them; if present, mark them as hints only.

## Database/source grounding rules

- Treat `database_snapshot.json` as the full/fine-grained grounding cache for concrete IDs, foreign keys, generated fixture values, and DB-like parameters.
- Treat `source_evidence_export.json` as the broader source/resource discovery cache and `graph_context.json` as the compact planning index.
- Prefer exported SQLite rows, JSON/CSV fixture records, and SQL inserts over model-invented values.
- Require downstream agents to cite `database_snapshot.json` before using any ID-like/database-like parameter not present in a verified task.
- If no database snapshot ref exists for an ID-like parameter, mark it as newly initialized graph-local data or reject it as unsupported.
- Never infer IDs from visible labels, code symbol names, enum order, or common patterns.
- Never present DB/source-only values as UI-visible until rendering/UI evidence proves visibility.

## JSON authoring rules

- Keep `graph_context.json` small enough to pass to subagents; use `database_snapshot.json` for full rows/IDs and the source export for larger source evidence.
- Prefer references, counts, and representative examples over exhaustive raw data dumps.
- Use stable action IDs and evidence refs.
- Put uncertainty in explicit fields such as `confidence`, `visibility`, `evidence`, or `risks`.
- Never use internal-only facts in user-facing THINK examples.
- Never leak the resolved target directly in a suggested THINK clue.
- Avoid task-index-looking generated content such as “第17轮/第17组/17号线索” unless it is genuine seed content visible to users.

## Validation checklist

- `database_snapshot.json` exists when DB/seed/fixture/generated data are available, or absence is explained.
- `source_evidence_export.json` exists when source/fixtures are available, or absence is explained.
- `graph_context.json` links to the database snapshot and source evidence export.
- ID-like slots have exact database snapshot refs or are explicitly graph-local-created.
- `schema_version` is `action_catalog/v1`.
- Actions include slots, outputs/consumes, and verified refs.
- Current content summaries classify UI visibility.
- UI-visibility proof names proof type, reachable UI surface, access path, field/content, and reference when available.
- High-cardinality visible corpora include record count/estimate, clue fields, target join path, and distractor strategy.
- Visible information-anchor surfaces document visibility, safety, idempotency, cleanup scope, uniqueness support, and solver access path.
- No large global reusable parameter/variable library is present.
- Verified simple task parameters are examples, not a whitelist.

## Final report

Report:

- generated/updated `database_snapshot.json` path, if produced;
- generated/updated `source_evidence_export.json` path, if produced;
- generated/updated `graph_context.json` path;
- number of actions indexed;
- main content categories and high-cardinality visible corpora indexed;
- notable visible anchor surfaces;
- risks, especially weak UI-visibility evidence or over-reliance on verified-task examples;
- recommended next consumer, usually `$mobile-composite-task-orchestrator` or `$mobile-composite-task-graph-builder`.
