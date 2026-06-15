---
name: android-yangjianbin-task-runner
description: Start, inspect, initialize, and verify local seed-android-env tasks in /Users/bytedance/code/android_tasks/android_tasks_yangjianbin, especially UniversalMessenger tasks. Use when the user asks to start an Android task, active a specific task class/file, run /task/init or /task/eval, debug why the mock app UI does not show seeded data, or avoid rereading the Lark setup document.
---

# Android Yangjianbin Task Runner

Use this skill to operate the local `android_tasks_yangjianbin` taskset without rereading the Lark doc.

## Repository and paths

- Taskset repo: `/Users/bytedance/code/android_tasks/android_tasks_yangjianbin`
- Shared AVD currently available at: `/Users/bytedance/code/android_tasks/android_tasks_mobile_world/avd/mobile_world-20260407`
- AVD launcher script: `android_tasks_yangjianbin/scripts/eval_avd.sh`
- API Server compose file: `android_tasks_yangjianbin/docker-compose.yml`
- API endpoint: `http://localhost:6800`
- Common task source path: `src/android_tasks_yangjianbin/tasks/definitions/...`

Important ports:

- Emulator console: host `127.0.0.1:5554`
- ADB: host `127.0.0.1:5555`
- Emulator gRPC: host `127.0.0.1:8554`
- API Server: host `localhost:6800`

On Docker Desktop for macOS, containers may not be able to reach the emulator because it listens only on loopback. Use the bundled port-forward script if needed.

## Quick workflow: fast path first

Default to the fast path. Do **not** restart emulator/Docker, reread docs, or run broad diagnostics unless a fast check fails. For a normal request to start one task, only: health check -> taskset check -> resolve class name if needed -> `/task/init` -> wait for the user. For verification, only run `/task/eval` after the user says they finished.

### 0. Fast health check

Run these first:

```bash
curl -sf http://localhost:6800/health | jq .
curl -sf http://localhost:6800/taskset/info | jq .
```

Expected `taskset/info` contains:

```json
{
  "package": "android_tasks_yangjianbin",
  "loader": "android_tasks_yangjianbin.loader.YangJianbinLoader"
}
```

If both commands succeed and the package is correct, the environment is already up. Skip directly to task init/eval.

### 1. Initialize exactly one active task

If the user gave a source file, read only that file to find the task class, e.g. `class UMSimpleExisting001Task`. Then initialize it:

```bash
TASK=UMSimpleExisting001Task
curl -s -X POST http://localhost:6800/task/init \
  -H 'Content-Type: application/json' \
  -d "{\"task_name\":\"$TASK\"}" | jq .
```

After init succeeds, stop and tell the user what to do manually. Do not evaluate until the user says they are done. Do not run batch scripts in parallel; `task/init` loads the `init_state` snapshot and changes the active task.

### 2. Evaluate only after manual completion

```bash
TASK=UMSimpleExisting001Task
curl -s -X POST http://localhost:6800/task/eval \
  -H 'Content-Type: application/json' \
  -d "{\"task_name\":\"$TASK\"}" | jq .
```

Caution: in this server, `/task/eval` can evaluate the current active task even if the request contains a different `task_name`. Always ensure only the intended task was initialized immediately before manual operation/eval.

## Recovery workflow: only if fast path fails

Use this section only when health/taskset checks fail, the package is wrong, or the task init/eval endpoint is unreachable.

### A. Start/keep the emulator alive

Use a long-running session; do not start it in a command that exits and lets the harness clean up children.

```bash
cd /Users/bytedance/code/android_tasks/android_tasks_yangjianbin
AVD_DIR=/Users/bytedance/code/android_tasks/android_tasks_mobile_world/avd/mobile_world-20260407 \
  ./scripts/eval_avd.sh
```

After it reports ready, verify only if needed:

```bash
/Users/bytedance/code/android_tasks/android_tasks_mobile_world/avd/mobile_world-20260407/platform-tools/adb \
  -s emulator-5554 devices -l
```

Expected: `emulator-5554 device`.

### B. Start port forwards if Docker cannot reach emulator

On Docker Desktop for macOS, containers may not be able to reach the emulator because it listens only on loopback. Run the helper if compose cannot connect to the emulator:

```bash
python /Users/bytedance/code/myskill/android-yangjianbin-task-runner/scripts/forward_emulator_ports.py
```

It forwards:

- `0.0.0.0:15555 -> 127.0.0.1:5555`
- `0.0.0.0:15554 -> 127.0.0.1:5554`
- `0.0.0.0:18554 -> 127.0.0.1:8554`

### C. Start compose

Prefer forwarded ports on macOS:

```bash
cd /Users/bytedance/code/android_tasks/android_tasks_yangjianbin
ADB_TARGET=host.docker.internal:15555 \
EMU_CONSOLE_TARGET=host.docker.internal:15554 \
GRPC_TARGET=host.docker.internal:18554 \
  docker compose up
```

If not using forwards and direct access works, the defaults are `host.docker.internal:5555`, `host.docker.internal:5554`, and `host.docker.internal:8554`.

If `taskset/info` reports `android_tasks_mobile_world`, remove old same-name containers before starting the right compose:

```bash
docker rm -f seed_android_server seed_android_dind
```

Then rerun the fast health check.

### D. List tasks only when class name is unclear

Avoid listing all tasks if the class can be read from the source file. If needed:

```bash
curl -s http://localhost:6800/task/list > /tmp/tasks.json
python3 - <<'PY'
import json
needle = 'UMSimple001Task'
for t in json.load(open('/tmp/tasks.json')):
    if needle in t.get('name',''):
        print(t)
PY
```

## Stop/cleanup

Stop emulator:

```bash
/Users/bytedance/code/android_tasks/android_tasks_mobile_world/avd/mobile_world-20260407/platform-tools/adb \
  -s emulator-5554 emu kill
```

Stop compose:

```bash
cd /Users/bytedance/code/android_tasks/android_tasks_yangjianbin
docker compose down
```

Stop port-forward helper if needed:

```bash
pkill -f forward_emulator_ports.py
```

## UniversalMessenger notes and pitfalls

UniversalMessenger tasks live at:

```text
src/android_tasks_yangjianbin/tasks/definitions/universalmessenger/
```

Package and DB:

- Android package: `com.universalmessenger`
- DB path: `/data/data/com.universalmessenger/databases/universal_messenger.db`
- Current user id: `1`

Inspect DB from host:

```bash
ADB=/Users/bytedance/code/android_tasks/android_tasks_mobile_world/avd/mobile_world-20260407/platform-tools/adb
PKG=com.universalmessenger
DB=/data/data/$PKG/databases/universal_messenger.db
sql(){ b=$(printf "%s" "$1" | base64); $ADB -s emulator-5554 shell "echo $b | base64 -d | run-as $PKG sqlite3 $DB"; }
sql "SELECT id,name,updated_at FROM conversations ORDER BY updated_at DESC LIMIT 20;"
```

Known pitfall: direct external SQLite insertion can appear successful, then disappear after the app opens because the app uses Room/SQLite with WAL and startup initialization. If a task depends on seeded contacts/conversations, prefer fixing initialization to seed after app startup is stable, force-stop before write, checkpoint WAL, then re-open and re-check. Do not assume a row exists just because it was visible immediately after external `sqlite3` insertion.

For `UMSimple001Task`, intended goal is to use pre-seeded `原子联系人A`, not to create a new contact. If the conversation is absent from UI, treat the task initialization as suspect; the app currently does not provide a user-facing create-contact flow.
