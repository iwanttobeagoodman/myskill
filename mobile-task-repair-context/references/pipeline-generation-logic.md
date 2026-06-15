# Pipeline generation logic for atomic_docs and single_tasks

Use this reference when repairing generated MobileWorld / label-agent mobile tasks after rollout feedback. The goal is to preserve the intent of the original `atomic_docs` + `single_tasks` pipeline while fixing concrete failures.

## 1. What `atomic_docs` was trying to build

`gyms/run_pipeline.py` treats `atomic_docs` as a source-code-to-JSON distillation stage. It creates three JSON documents under `<output_root>/atomic_docs/`:

- `atomic_function_points.json`: task-facing atomic features. Each row is a user-triggerable, independently executable write/persist/log operation.
- `verify_atomic_function_points.json`: expected evidence for success, typically SQL/KV checks and allowed values.
- `init_atomic_function_points.json`: reusable reset/seed operations that can put a task into a stable pre-action state.

It also writes intermediate source scans under `<output_root>/.layer_cache/`:

- `layer1.json`: database/entity/DAO schema and low-level writes.
- `layer2.json`: repository/usecase writes and DAO/DataStore calls.
- `layer3.json`: UI/root/navigation/ViewModel entries, stable user-triggerable writes, and internal-only writes.

These cache files are not final task specs; use them as selective evidence when a failed task needs schema, DAO, UI-entry, or internal-only clarification.

## 2. Layer-by-layer intent

### Layer 1: database/entity/DAO scan

Scans Kotlin database-related files such as `data/local`, `data/dao`, `data/entity`, `*Database.kt`. It extracts:

- `tables`: table names and columns.
- `enums`: enum classes and allowed values.
- `dao_writes`: `@Insert`, `@Update`, `@Delete`, and SQL `INSERT/UPDATE/DELETE/UPSERT` methods.

Repair use:

- Validate table/column names before changing SQL.
- Check whether a verify query uses a non-existent column or wrong DB table.
- Understand expected write operation type.

### Layer 2: repository/usecase scan

Scans `*Repository*.kt` and `*UseCase.kt`. It extracts `repository_ops`:

- repository/usecase method
- DAO calls
- DataStore writes
- inferred business operation name
- operation type

Repair use:

- Map UI-facing feature names back to business methods.
- Avoid inventing operations not supported by repository/usecase code.
- Note: some apps may have sparse or empty `layer2.json`; then lean on layer1/layer3/source evidence.

### Layer 3: UI/navigation/root scan

Scans `*ViewModel.kt`, `*UseCase.kt`, `*Screen*.kt`, `*Screens.kt`, `*App.kt`, `*Root.kt`, and similar UI/root files. Large files can be split into chunks. It extracts:

- `ui_ops`: stable user-triggerable writes with `entry_owner`, `entry_callback`, `repo_calls` / `datastore_writes`, `op_name`, `screen_hint`.
- `no_ui_repo_ops`: internal-only seed/migration/bootstrap/background/repair operations.

Repair use:

- Confirm whether the task has a real UI route or is accidentally testing an internal operation.
- Recover function location for `goal` / `relevant_information` when feedback says the GUI agent cannot find the entry.
- Do not create tasks for `no_ui_repo_ops` unless there is now explicit evidence of a stable UI trigger.

### Layer 4: merge into final atomic docs

The pipeline combines layer caches with the atomic-doc skill's principles:

- one atomic feature = one smallest independent UI action/write;
- success should be deterministically checkable from DB/KV/log evidence;
- each task must be independently executable via initialization, not by relying on a previous task result;
- `是否验证=false` only means GUI backfill has not yet confirmed it; it is not a reason to reject the task.

## 3. What `single_tasks` was trying to build

`single_tasks` reads the three atomic JSONs, app runtime facts, and `gyms/mockapps_docs/<AppDisplayName>/README.md`, then processes **one atomic row per agent call**. Each call should write exactly one standalone Python task file under `verify_tasks/single/`.

For each atomic row the pipeline passes to the task author:

- the current `atomic_function_points` row;
- exact-name matched verify rows (`功能名称 == atomic 功能名称`);
- up to 8 init rows selected by feature-name/description/table-key keyword matching;
- app facts: project prefix, package name, display name, DB filename/path, default test account/password, batch timezone/time/epoch;
- the app README as author-only reference;
- existing generated file names to avoid overwrite.

The task generator is told to continue producing a first runnable version even if matched verify/init rows are incomplete. Later rollout/GUI feedback is expected to refine it.

## 4. Hard constraints from the single-task prompt

Preserve these when repairing a task unless feedback proves the pipeline premise is wrong:

- One `.py` file = one task class = one atomic feature.
- Keep `ATOMIC_FEATURE_NAME` equal to the matched atomic row's `功能名称`.
- `goal` and `relevant_information` must be single Python string literal assignments.
- The task must include both `initialize_task_hook()` and `is_successful()`.
- Runtime facts needed by init/verify must be inlined in the file; do not depend on reading atomic docs at runtime.
- Account/password must come from pipeline/app facts or app README, not be invented.
- For list/detail/chat tasks, `goal` must include visible anchors; if missing, initialization should create them.
- For deep or ambiguous entries, write the location/route in `relevant_information`.
- `initialize_task_hook()` should put the app into a stable, not-yet-completed state for this atomic only.
- `is_successful()` should verify the real business result for this atomic only; do not verify unrelated side effects.
- Do not use `task_marker_*`, `prepared`, or similar placeholder state as success evidence.
- Prefer local Python `sqlite3` verification by pulling DB/WAL/SHM from the device. Do not require device-side `sqlite3` as the only path.
- If modifying SQLite in init, the robust fallback is: pull exact DB bundle → modify locally → checkpoint/cleanup WAL as needed → `adb push` temp file → `run-as cp` to exact DB path → force-stop → read back exact DB and verify.
- For multi-account DB apps, use the explicit target account DB path, not a heuristic DB resolver.
- Current pipeline prompt forced atomic single tasks to `simple`: file name `<project>_simple_<id>.py`, class `<Project>Simple<Id>Task`, and tag `difficulty-simple`. Existing older outputs may contain `medium`; when repairing, prefer staying compatible with the file under repair unless renaming is explicitly required by the current run.

## 5. Common rollout failure interpretation

Use feedback as evidence, but diagnose it against the original intent:

- GUI cannot find element/entry: likely `goal` lacks visible anchor or `relevant_information` lacks path. Check layer3 `screen_hint`, app README, and source.
- Init succeeds but app shows old state: check exact DB path, account-specific DB, WAL/SHM handling, force-stop/restart timing.
- Verify false although UI action completed: check SQL table/column names, timestamp filters, enum values, WAL pull, and whether verification is too broad/narrow.
- Verify true before action: initialization failed to clear expected state or verify lacks a task-specific anchor/time/content.
- App crashes after init: seeded rows may violate schema/foreign keys or miss required companion rows. Check layer1 tables/foreign-looking IDs and README sample data.
- Task asks for impossible action: compare atomic row with layer3. It may be internal-only, hidden behind a different entry, or not implemented in current app version.

## 6. What not to do during repair

- Do not change the task into a different atomic feature just to make rollout pass.
- Do not broaden verify until unrelated user actions can pass.
- Do not remove meaningful verify evidence and replace it with a marker/log that the app never writes.
- Do not invent accounts, package names, DB names, enum values, or UI labels without checking README/source/cache.
- Do not make the task depend on files generated by the context collector at runtime; these are repair-time aids only.
