---
name: mobile-task-repair-context
description: Reconstruct the generation context and intent for label-agent-mobile_task_agent pipeline tasks before repairing failed rollout tasks. Use when Codex needs to modify or debug generated MobileWorld/mobile task files under verify_tasks/single or pipeline_output*/atomic_docs, especially after remote rollout feedback, and must consult atomic_docs, single_tasks prompt logic, .layer_cache, mockapps_docs, and task-authoring constraints before editing.
---

# Mobile Task Repair Context

Use this skill before editing a generated task from `label-agent-mobile_task_agent`, especially files like `gyms/<app>/pipeline_output*/verify_tasks/single/*.py` that failed remote rollout.

## Goal

Recover enough original context to repair the task without drifting away from the atomic feature it was generated for. Treat rollout feedback as a symptom; diagnose it against the original `atomic_docs` + `single_tasks` intent before changing code.

## Required workflow

1. **Identify the task and output root.**
   - Task file: usually `<output_root>/verify_tasks/single/<project>_<difficulty>_<id>.py`.
   - Output root: the nearest ancestor containing `atomic_docs/` and `verify_tasks/`.
   - Extract `ATOMIC_FEATURE_NAME`, `APP_DISPLAY_NAME`, `PACKAGE_NAME`, DB constants, `goal`, and `relevant_information` from the task file.

2. **Collect context.** Prefer the bundled script:

   ```bash
   python /Users/bytedance/code/myskill/mobile-task-repair-context/scripts/collect_repair_context.py \
     --repo /Users/bytedance/code/label-agent-mobile_task_agent_dev-lcy \
     --task /absolute/path/to/failed_task.py
   ```

   If no task file exists, use:

   ```bash
   python /Users/bytedance/code/myskill/mobile-task-repair-context/scripts/collect_repair_context.py \
     --repo /Users/bytedance/code/label-agent-mobile_task_agent_dev-lcy \
     --output-root /absolute/path/to/pipeline_output_v1 \
     --feature '功能名称'
   ```

3. **Read selectively, not blindly.** From the collector output, inspect:
   - the failed task file;
   - matching row in `atomic_docs/atomic_function_points.json`;
   - exact matching rows in `verify_atomic_function_points.json`;
   - relevant rows in `init_atomic_function_points.json`;
   - relevant hits in `.layer_cache/layer1.json`, `layer2.json`, `layer3.json`;
   - `gyms/mockapps_docs/<APP_DISPLAY_NAME>/README.md` for login, UI, DB, and app behavior facts.

4. **Load generation rules if the repair is non-trivial.** Read `references/pipeline-generation-logic.md` in this skill. If needed, also inspect the repo files:
   - `gyms/RUN_PIPELINE_USAGE.md` sections for `atomic_docs` and `single_tasks`;
   - `gyms/run_pipeline.py` around `generate_single_tasks()` and `_build_single_atomic_prompt()`;
   - `skills/public/task-authoring/SKILL.md`;
   - `skills/public/atomic-feature-gen/SKILL.md`.

5. **State a short repair diagnosis before editing.** Include:
   - original atomic feature;
   - intended UI action and visible anchor;
   - intended init state;
   - intended success evidence;
   - which feedback symptom maps to which likely cause.

6. **Edit only to restore intent.** Keep the repaired task aligned with the same atomic row unless the user explicitly asks to re-scope it.

## Repair decision checklist

Before changing the task, answer these from context:

- Is `ATOMIC_FEATURE_NAME` exactly present in `atomic_function_points.json`?
- Does `goal` tell the GUI agent a concrete page/action/object/result using visible anchors?
- If the entry is deep or ambiguous, does `relevant_information` explain where to go?
- Does init create a stable pre-action state, including target rows and visible anchors?
- Does init clear or avoid pre-existing success evidence so verify cannot pass before action?
- Does verify match the atomic row's `影响表`, `影响字段 / 键`, and `变更说明`?
- Are SQL table/column names and enum/string values supported by layer1/cache/source/README?
- Are exact DB path, account-specific DB, WAL/SHM, force-stop, and read-back checks handled robustly?
- Is the task still one file, one class, one atomic feature, with no runtime dependency on generated docs?

## High-signal files and how to use them

- `atomic_docs/atomic_function_points.json`: source of truth for feature name, category, affected table/keys, change description, code evidence, and GUI-backfill status.
- `atomic_docs/verify_atomic_function_points.json`: source of truth for expected SQL/KV checks and constraints.
- `atomic_docs/init_atomic_function_points.json`: source of reusable seed/reset facts; not all rows are relevant, so match by feature, description, or affected table/key.
- `.layer_cache/layer1.json`: schema/DAO facts. Use when SQL fails or seeded rows violate schema.
- `.layer_cache/layer2.json`: repository/usecase business writes. Use when mapping from feature to data operation.
- `.layer_cache/layer3.json`: UI entry and internal-only classification. Use when GUI cannot find the operation or task may be testing non-user-triggered behavior.
- `mockapps_docs/<App>/README.md`: app-specific login credentials, UI concepts, and DB/runtime notes used during generation.
- `run.log` under the output root: can reveal the original per-atomic generation thread, generated filename, and prompt-time errors.

## Preserve these invariants

- Do not replace a real business verify with `task_marker_*`, `prepared`, or any placeholder state.
- Do not invent accounts, DB names, package names, enum values, UI labels, or table columns.
- Do not broaden verification to unrelated side effects just to pass one rollout.
- Do not silently change the task to a different atomic feature.
- Do not make runtime code read `atomic_docs` or `.layer_cache`; those are repair-time context only.
- Prefer deterministic local SQLite verification with exact DB bundle pull (`db`, `db-wal`, `db-shm`) and explicit target DB path.

## Reference

For the summarized generation philosophy and common failure mapping, read:

- `references/pipeline-generation-logic.md`
