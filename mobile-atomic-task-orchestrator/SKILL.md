---
name: mobile-atomic-task-orchestrator
description: Orchestrate multiple subagents to generate stable simple Android mobile-app atomic tasks. Use when a main agent must read atomic function-point docs once, map checkpoint IDs, split work into batches, assign disjoint files, prevent shared _base.py conflicts, and prompt worker agents that use mobile-atomic-task-builder.
---

# Mobile Atomic Task Orchestrator

## Purpose

Use this skill as the **main-agent planner** for batch creation of simple Android atomic task definitions. It keeps expensive global research in the main thread, then gives each worker/subagent a narrow implementation assignment.

Pair with `/Users/bytedance/code/myskill/mobile-atomic-task-builder` for worker execution.

## Division of responsibility

Main agent owns:

- reading source acceptance docs and atomic docs once;
- extracting function points suitable for simple tasks;
- mapping each assigned function point to authoritative `check_point_ids`;
- auditing app time/timestamp semantics and deciding whether shared base clock synchronization is required;
- batching independent work for subagents;
- reserving file names/ranges;
- choosing the single owner, if any, for `_base.py` and package init files;
- reviewing worker outputs for checkpoint correctness, existing-state stability, and write conflicts.

Worker/subagent owns:

- using the provided function-point/checkpoint assignment;
- selecting concrete existing-state UI anchors for its assigned points;
- using shared device-time helpers for timestamp-sensitive setup/checks instead of host-wall-clock time;
- writing only assigned task files, and `_base.py` only if explicitly owned;
- static validation and a concise final report.

Do not make every worker read the whole `atomic_function_points.json`; pass the relevant slice from the main agent.

## Main-agent workflow

1. **Collect paths and constraints**
   - app source path;
   - source acceptance/design doc path;
   - atomic docs directory;
   - target task-definition package path;
   - requested count/difficulty/prefix;
   - whether existing files may be modified.

2. **Load only global planning docs**
   - `atomic_function_points.json`: feature/function inventory;
   - `verify_atomic_function_points.json`: checkpoint IDs and verification intent;
   - optional init docs or layer cache only for resolving ambiguity.

3. **Audit time/timestamp semantics before batching**

   Many sandbox/evaluator devices start from a fixed snapshot date that may be earlier than the app's shipped fixture data. If the app writes `created_at`, `updated_at`, `timestamp`, `last_seen`, log times, order times, message times, or other sortable temporal fields from the Android system clock, new rows/updates can sort before existing fixture rows and make UI/eval flaky. Before workers create task files, the main agent must inspect the relevant app source/schema/initial DB or docs and decide:

   - which persistence tables/fields contain epoch timestamps or sortable date strings;
   - whether the app uses **device time** (`System.currentTimeMillis`, `Date`, `Instant.now`, Room defaults, SQLite defaults, etc.) or host/test code time for new side effects;
   - whether initial fixture timestamps are ahead of the sandbox's default clock;
   - whether `_base.py` needs a shared clock sync hook before any task `_post_install_hook`;
   - which SQL expression should define the sync watermark, e.g. `SELECT MAX(created_at) FROM messages` or a `MAX()` across multiple business/log tables.

   If timestamp ordering affects UI or success checks, make `_base.py` ownership explicit and implement/apply the base-level mitigation before parallel workers write timestamp-sensitive tasks. Do not leave each worker to solve clock drift differently.

4. **Build an assignment table**

   Keep this compact table in the main thread:

   | function_id/name | simple-suitable action | authoritative check_point_ids | storage side effect | timestamp/order sensitivity | candidate UI surface | notes |
   | --- | --- | --- | --- | --- | --- | --- |

   `check_point_ids` must come from verification docs or an already validated mapping. Never let workers guess them. Include a user-facing goal hint when the function name contains verification wording such as “record log”, “write row”, or “checkpoint”, so workers do not copy implementation details into the task goal.

5. **Filter for simple atomic tasks**

   Prefer function points with:

   - one user-visible action;
   - one clear persistence side effect;
   - existing initial-state anchors likely visible in UI;
   - deterministic SQLite/SharedPreferences/DataStore checks.

   When enough candidates are available, prefer broad coverage before repeating near-duplicates: rotate across function categories, UI surfaces, storage side effects, and checkpoint families. Pure logging or shared-checkpoint tasks are valid, but avoid over-concentrating on them when similarly stable business-state tasks are available.

   Avoid first-pass assignments that need synthetic seed data, long multi-page workflows, aggregation, or unclear verification mapping.

6. **Plan parallel writes**

   Before spawning workers:

   - reserve disjoint file names, e.g. `um_simple_017.py`-`um_simple_021.py` or worker-specific prefixes;
   - assign non-overlapping function-point batches;
   - prepare `_base.py` in the main thread when workers should share it; use `references/templates/base_task_template.py` as a starting point if no reliable base exists;
   - if timestamp-sensitive persistence exists, ensure the base has a single shared time policy: a pre-hook device-clock synchronization point and a `_now_ms()`/device-time helper that reads Android device time;
   - tell all workers `_base.py` is read-only unless one worker is explicitly granted ownership;
   - if base helpers are missing, either run a small base-owner task first or ask non-owners to inline local helpers/report needs.

7. **Spawn worker agents**

   Each worker prompt must include:

   - explicit instruction to use `mobile-atomic-task-builder`;
   - source path, target directory, and relevant DB/assets path if known;
   - exact assigned function points and `check_point_ids`;
   - timestamp/order sensitivity for each assigned point and the base time helper policy to follow;
   - file names/range owned by that worker;
   - `_base.py` ownership status;
   - existing-state-first rule;
   - no full atomic-doc reading unless resolving a named missing field;
   - final report schema.

   Use `references/worker_prompt_template.md` as the starting prompt.

8. **Review and integrate**

   For every returned file:

   - `check_point_ids` exactly match main assignment table;
   - task goal and action names match the assigned function point;
   - `_post_install_hook` does not insert new target contacts/conversations/messages/channels/statuses/orders/etc.;
   - success check reads the app's real persistence side effect;
   - timestamp-sensitive setup/checks use device-time helpers or DB-derived watermarks, not raw host `time.time()`/`datetime.now()` values;
   - file path is in the assigned range;
   - no non-owner changed `_base.py`;
   - static validation passed;
   - no generated `__pycache__` remains.


## Time and timestamp synchronization rules

Treat time as a first-class compatibility concern for every app, not just messaging apps. The evaluator/sandbox may restore a fixed Android snapshot date (for example 2025-10), while app fixture databases or bundled assets may contain future timestamps. When new user actions are persisted with the device clock, this can make newly created content appear before old content, hide it from “latest first” screens, or break checks that compare task start time with app-written `created_at` values.

Main-agent requirements:

- Inspect schemas/source for temporal fields and ordering queries (`ORDER BY created_at`, `updated_at`, `timestamp`, `date`, `time`, `last_*`, etc.).
- If new app writes must sort after fixture data, add a shared `_base.py` hook that runs after DB/schema readiness and session setup, but before any task `_post_install_hook`, to set the Android device clock to a DB/assets-derived watermark plus a small offset.
- Keep the watermark app-specific but generic in shape: choose a max over the tables that drive UI ordering or eval checks. Examples: latest message time, latest order update time, latest note/task update time, latest log/event time.
- Provide a shared `_now_ms()` or equivalent helper that reads Android device time via ADB. Task init code and success checks that need a `start_ms` must use that helper, not the host Python clock, so task code and app code share the same time coordinate system.
- If device clock setting is unavailable on a target device, log/report it and prefer task designs/checks that use relative DB watermarks or app-persisted values instead of wall-clock thresholds.
- Document the chosen time policy in worker prompts and final reports.

Worker requirements:

- Do not add ad hoc per-task clock changes unless explicitly assigned ownership; request/report a base helper gap instead.
- Do not use `time.time()`, `datetime.now()`, or host current date for Android-persisted timestamp comparisons when the app writes with device time; use the shared base helper.
- When resetting state in `_post_install_hook`, preserve or intentionally set temporal fields so the target object remains visible in the expected UI ordering.

## Checkpoint mapping rules

- Treat verification docs as the source of truth.
- If a function point has no checkpoint mapping, do not fabricate one; mark it blocked or perform a focused main-thread lookup.
- Include enough natural-language description in the worker prompt so the worker understands what the checkpoint means.
- During review, search for suspicious mismatches such as a chat pin task using a group-member checkpoint.

## Existing-state-first planning rules

When assigning a function point, prefer targets that already exist in the shipped initial DB/snapshot and are likely visible in the relevant UI. The main agent may pre-compute candidate anchors, but can also ask workers to inspect only the relevant tables.

Do not assign a task that depends on `_post_install_hook` inserting the primary business object unless the app's startup, migrations, WAL behavior, relationships, and UI query filters were already proven safe.

## Conflict-avoidance checklist before spawning

- [ ] target directory and existing files inspected;
- [ ] next filenames or prefixes reserved;
- [ ] one `_base.py` owner chosen, or none if base already works;
- [ ] timestamp/order sensitivity audited; if needed, base-level device-clock sync and `_now_ms()` policy prepared;
- [ ] worker write sets are disjoint;
- [ ] checkpoint IDs are included in every worker assignment;
- [ ] each worker has a requested count matching assigned file names;
- [ ] final report requirements are explicit.

## Final main-agent report

After integration, report:

- workers launched and their assigned ranges;
- function points covered and checkpoint IDs used;
- coverage shape across categories/UI surfaces/storage side effects, especially any repeated shared-checkpoint areas;
- files created/changed;
- `_base.py` ownership and whether it changed;
- time/timestamp policy used, including any DB watermark and whether device-clock sync was implemented;
- validation results;
- blocked/skipped function points and why;
- any recommended skill/template improvements.
