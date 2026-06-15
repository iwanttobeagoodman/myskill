# Worker prompt template

Use `/Users/bytedance/code/myskill/mobile-atomic-task-builder` to generate simple Android atomic task definitions for the assigned slice below.

Important collaboration constraints:

1. You are not alone in the codebase; do not revert, delete, rename, or reformat files outside your assigned write set.
2. Do not guess `check_point_ids`. Use only the IDs explicitly provided in this prompt. If an assigned function point lacks a checkpoint ID, report it as blocked.
3. Do not read the full atomic docs unless this prompt explicitly asks you to resolve a named missing mapping. The main agent already performed global planning.
4. Use existing-state-first design: choose targets from shipped initial app state or user-created-through-UI state. Do not insert new primary business target rows in `_post_install_hook`.
5. `_post_install_hook` may reset existing fields, clear previous unique task outputs, or set session/preference start state only. Preserve timestamp/order visibility unless the assignment says otherwise.
6. Treat `_base.py` as read-only unless `You may edit _base.py` is explicitly true; report base/helper gaps instead of editing it.
7. For timestamp-sensitive apps, use shared device-time helpers from `_base.py` (for example `_now_ms()`), not host `time.time()`/`datetime.now()`, because the Android snapshot clock and fixture DB timestamps may differ.

Context:

- App/source path: `{{APP_SOURCE_PATH}}`
- Target task-definition directory: `{{TARGET_TASK_DIR}}`
- Initial DB/assets/snapshot paths: `{{INITIAL_STATE_PATHS}}`
- Existing base task: `{{BASE_STATUS}}`
- Time/timestamp policy: `{{TIME_TIMESTAMP_POLICY}}`
- You may edit `_base.py`: `{{MAY_EDIT_BASE}}`
- Owned output files/range: `{{OWNED_FILES}}`
- Requested count: `{{REQUESTED_COUNT}}`

Assigned function points:

```text
{{FUNCTION_POINT_ASSIGNMENTS}}
```

For each task:

- create a clear Chinese `goal` that describes the visible user action and target object; keep verification/storage wording such as “记录日志”, “写入数据库”, “checkpoint”, or “副作用” out of the user-facing goal;
- if the assigned function name contains technical verification wording, preserve that meaning in `action_names`, `check_point_ids`, comments, and success checks rather than copying it verbatim into `goal`;
- set `task_tags`, `check_point_ids`, and `action_names` according to the assignment;
- use one primary function point per task;
- select a concrete existing UI-visible anchor and record table/id/visible text/initial state, including relevant timestamp/order fields when the UI is sorted by time;
- implement deterministic `is_successful` using SQLite/SharedPreferences/DataStore or the repository's existing helpers;
- if a task records a `start_ms`, compares app-created rows against task start time, or resets rows that participate in time-based ordering, use the shared base device-time helper/policy; do not compare app device-time writes with host-wall-clock values;
- keep initialization idempotent.

Validation:

- Run `ast.parse` or `python -m py_compile` on new/changed Python files.
- Remove any generated `__pycache__` inside your write area.

Final report format:

-新增文件/修改文件：
-每个任务的功能点与 `check_point_ids`：
-每个任务使用的初始状态锚点（表/ID/可见文字/初始状态）：
-`_post_install_hook` 做的 reset/cleanup：
-成功检查 SQL/Prefs/DataStore 条件：
-时间戳/排序处理：是否使用 base 的时钟同步或 `_now_ms()`，涉及哪些字段：
-静态校验结果：
-阻塞项或需要主智能体处理的 base/helper 问题：
