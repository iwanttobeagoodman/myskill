---
name: mobile-atomic-task-builder
description: Build stable simple atomic Android mobile-app task definitions from app source, atomic docs, and initial app state using reusable code templates. Use when creating or fixing MobileWorld/Android task-definition packages; emphasizes existing-state task design, deterministic SQLite/Prefs/DataStore checks, and minimal framework research.
---

# Mobile Atomic Task Builder

## Purpose

Generate stable **simple atomic Android task definitions** while minimizing repeated framework research. Use the bundled templates as the default implementation shape, then spend attention on choosing valid function points and existing UI-visible targets.

## Input contract for task-generation workers

This skill is optimized for **worker/subagent execution**. The caller should provide a narrow assignment; the worker should not spend context reading all atomic-doc tables.

The prompt to the worker should include:

1. app source path and target task-definition directory;
2. app spec/package/database/session facts if already known;
3. the exact function points assigned to this worker;
4. for each function point: expected `check_point_ids`, action name guidance, affected storage, and success-check intent;
5. file naming range/prefix owned by this worker;
6. whether `_base.py` already exists and whether this worker may edit it.

Worker rule: treat the caller-provided function-point/check-point mapping as authoritative. Do **not** read entire `atomic_function_points.json` or `verify_atomic_function_points.json` unless the caller explicitly asks you to resolve missing mapping. Do **not** guess `check_point_ids`; if the prompt lacks a check point, stop and ask/report that the assignment is underspecified.

Avoid re-reading unrelated example apps unless the local repository rejects the template or has a clearly different task API.

## Parallel write ownership

When multiple workers generate tasks in the same app directory, avoid shared-file conflicts:

- Only one worker should own creating or editing `<app>/_base.py` and package `__init__.py` files.
- Other workers must treat `_base.py` as read-only and only add their assigned task files.
- The caller should reserve disjoint filenames/ranges for each worker, e.g. `um_chat_001-010`, `um_channel_001-010`.
- Workers must not rename, delete, reformat, or regenerate files outside their assigned write set.
- If a needed helper is missing from `_base.py`, a non-owner worker should either inline a local helper in its task file or report the required base change; it should not race-edit `_base.py`.

## Use the templates first

Start from these files:

- `references/templates/base_task_template.py` for the app-specific `_base.py`.
- `references/templates/simple_task_template.py` for each simple task file.
- `references/templates/inventory_notes_template.md` for a compact initial-state inventory.

Copy the templates into the target task-definition package and replace placeholders. Keep the shape unless the target repository requires a different method name or base class.

## Design rules

### Existing-state first

Do **not** create new business target rows in `_post_install_hook` by default. Prefer existing app data that is already visible under normal startup.

Good initialization:

- reset a field on an existing row, e.g. `is_pinned=0` before a pin task;
- delete prior task output by unique text;
- set login/session preferences;
- wait for schema and force-stop before checks.

Bad initialization:

- insert a new contact/conversation/order/channel and expect it to appear in UI;
- create partial relationship graphs;
- rely on rows inserted before Room migrations/asset DB copy/startup seed repair.

If existing data cannot support the function point, prefer a task where **the user action creates the row through UI**. Only seed new business rows after proving startup, WAL, relationships, and UI query filters are safe.

### Simple atomic criteria

A generated simple task must have:

- one user goal;
- one primary function point/check point;
- one stable target anchor visible in initial state or created by the user action;
- deterministic success check based on source-observed writes;
- no multi-condition reasoning, aggregation, or long cross-page workflow.

### User-facing goal wording

Write `goal` as a natural instruction a phone user would give: name the visible action and, when useful, the visible target. Keep verification mechanics out of the goal. For example, prefer “切换到通话标签页” over “切换到通话标签并记录标签选择日志”, and prefer “打开 BBC News 频道” over “打开频道详情并记录频道打开日志”.

If the atomic function name includes implementation or verification wording such as “记录日志”, “写入查看记录”, “更新数据库”, or “checkpoint”, keep that meaning in `action_names`, comments, and `is_successful`; do not mirror it into the user-facing goal unless it is also a real user-visible outcome.

### Initial-state inventory

Before selecting tasks, create a compact inventory in your working notes, not necessarily in the repo:

- table/entity;
- candidate row id;
- UI label/text;
- current state;
- why it is visible;
- reset SQL if needed;
- success SQL if used.

Use SQL against shipped DB/assets where possible. For SQLite apps:

```bash
sqlite3 path/to/initial.db ".tables"
sqlite3 -header -column path/to/initial.db "SELECT id, name, ... FROM target_table LIMIT 30;"
```

### Success checks

Use the app's real persistence side effect:

- SQLite field update: query exact field and row.
- SQLite insert: query unique content plus owner/type/foreign key.
- soft delete vs hard delete: follow DAO/source behavior.
- SharedPreferences/DataStore: read exact key or documented helper.

Failure messages should report the observed value/count.

## Build workflow

1. If assigned base ownership, create app package directory with `__init__.py`, `_base.py`, and `simple/__init__.py`; otherwise read the existing base only.
2. Copy `base_task_template.py` only when you own `_base.py`; replace app constants and readiness probe table.
3. For assigned function points, inventory only the relevant initial-state tables and pick targets.
4. For each simple function point, copy `simple_task_template.py` and fill placeholders using the caller-provided check-point mapping.
5. Keep `_post_install_hook` limited to field resets and cleanup of prior task outputs.
6. Run static validation: `python -m py_compile` or `ast.parse` over new files.
7. Clean generated `__pycache__` in your write area.
8. If runtime deps are unavailable, report static validation and the missing dependency.

## Minimal task quality checklist

Before finalizing:

- target row exists before task starts;
- target is likely visible under source UI query/filter;
- goal uses human-visible label/text and reads like a user request, not a verification statement;
- init does not invent the target business object;
- success query matches source column names;
- repeated init is idempotent;
- task class/file naming matches repository conventions.
