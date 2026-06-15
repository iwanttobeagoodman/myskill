"""{{APP_DISPLAY_NAME}} shared task base template for main-agent owned _base.py.

Replace {{PLACEHOLDERS}} before use. The template is intentionally small: keep
shared install/session/SQLite mechanics here, and leave task-specific targets and
success checks in individual task files.
"""

from __future__ import annotations

import base64
import time
from typing import Iterable

from loguru import logger

from seed_android_env.runtime.controller import AndroidController
from seed_android_env.runtime.utils.helpers import execute_adb

from android_tasks_yangjianbin.runtime.app_helpers import mock_apps
from android_tasks_yangjianbin.tasks.base import BaseTask


APP_SPEC = mock_apps.{{MOCK_APP_SPEC_NAME}}
PACKAGE_NAME = APP_SPEC.package_name
DB_PATH = "{{DEVICE_DB_PATH}}"
# Optional: set to the app's session prefs path, e.g.
# f"/data/data/{PACKAGE_NAME}/shared_prefs/app_prefs.xml".
APP_PREFS = "{{OPTIONAL_APP_PREFS_PATH}}"
CURRENT_USER_ID = {{CURRENT_USER_ID_OR_NONE}}

_LAUNCH_WAIT_SECONDS = {{LAUNCH_WAIT_SECONDS}}
_READY_TABLE = "{{READY_TABLE_NAME}}"
# Optional SQL returning the latest fixture timestamp that new app-written data
# must sort after. Leave empty when the app has no timestamp/order sensitivity.
# This single-scalar form is kept for simple apps/backward compatibility.
# Prefer _TIMESTAMP_WATERMARK_QUERIES below when multiple tables affect UI order
# or evaluator start timestamps. Values may be epoch milliseconds or seconds.
_TIMESTAMP_WATERMARK_SQL = """{{OPTIONAL_TIMESTAMP_WATERMARK_SQL}}"""
# Optional multi-table timestamp watermarks. Fill with entries like:
#     "messages.created_at": "SELECT MAX(created_at) FROM messages;",
#     "conversations.updated_at": "SELECT MAX(updated_at) FROM conversations;",
# Exclude tables whose timestamps should not drive the device clock, e.g. future
# scheduled/channel data that would make expiring UI items disappear.
_TIMESTAMP_WATERMARK_QUERIES: dict[str, str] = {
{{OPTIONAL_TIMESTAMP_WATERMARK_QUERIES}}
}
# Optional SQL returning the earliest timestamp that the synced clock must stay
# before, e.g. "SELECT MIN(expires_at) FROM status_updates WHERE expires_at > 0;".
# Leave empty when the app has no expiry-sensitive data.
_TIMESTAMP_UPPER_BOUND_SQL = """{{OPTIONAL_TIMESTAMP_UPPER_BOUND_SQL}}"""
_CLOCK_SYNC_OFFSET_SECONDS = {{CLOCK_SYNC_OFFSET_SECONDS_OR_60}}
_CLOCK_SYNC_UPPER_BOUND_MARGIN_SECONDS = {{CLOCK_SYNC_UPPER_BOUND_MARGIN_SECONDS_OR_60}}


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("utf-8")


def _probe_db_ready(package_name: str, db_path: str, timeout_seconds: float = 60.0) -> bool:
    deadline = time.time() + timeout_seconds
    probe_sql = f"SELECT name FROM sqlite_master WHERE type='table' AND name='{_READY_TABLE}';"
    # Feed SQL through stdin to avoid nested shell/SQL quote breakage.
    probe_cmd = (
        f'shell "run-as {package_name} test -f {db_path} && '
        f'echo {_b64(probe_sql)} | base64 -d | run-as {package_name} sqlite3 {db_path}"'
    )
    while time.time() < deadline:
        result = execute_adb(probe_cmd, output=True)
        if result.success and _READY_TABLE in (result.output or ""):
            return True
        time.sleep(1.0)
    return False


class {{APP_PASCAL_NAME}}BaseTask(BaseTask):
    """Shared app setup and persistence helpers."""

    APP_SPEC = APP_SPEC
    snapshot_tag = "init_state"
    app_names = {APP_SPEC.display_name}
    relevant_information = "{{RELEVANT_INFORMATION_FOR_USER_AGENT}}"
    task_tags = {"{{APP_SLUG}}", "difficulty-simple", "lang-zh"}

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        try:
            mock_apps.prepare_mock_app(controller, self.APP_SPEC)
        except RuntimeError as exc:
            return self.fail_init(f"安装 {self.APP_SPEC.display_name} 失败: {exc}", stage="prepare_mock_app")

        try:
            mock_apps.launch_mock_app(controller, self.APP_SPEC, wait_seconds=_LAUNCH_WAIT_SECONDS)
        except RuntimeError as exc:
            return self.fail_init(f"启动 {self.APP_SPEC.display_name} 建库失败: {exc}", stage="launch_mock_app")

        if not _probe_db_ready(PACKAGE_NAME, DB_PATH):
            return self.fail_init(f"{self.APP_SPEC.display_name} 数据库建表超时：{DB_PATH}", stage="wait_for_schema")

        try:
            mock_apps.force_stop_mock_app(controller, self.APP_SPEC)
        except RuntimeError as exc:
            logger.warning(f"force_stop_mock_app failed after db init: {exc}")

        if not self._ensure_session_state():
            return self.fail_init("写入登录态失败", stage="ensure_session_state")

        # Keep Android device time and fixture timestamps in the same coordinate
        # system before task-specific resets/checkpoints run. This prevents
        # app-created rows from sorting before shipped DB/assets rows when the
        # evaluator snapshot clock is older than fixture data. No-op unless
        # _TIMESTAMP_WATERMARK_SQL is configured for this app.
        self._sync_clock_to_persistence()

        return self._post_install_hook(controller)

    def _ensure_session_state(self) -> bool:
        """Override/edit after reading app source. Return True if no session setup is needed."""
        return True

    def _write_shared_prefs_xml(self, prefs_path: str, xml: str) -> bool:
        cmd = (
            f'shell "run-as {PACKAGE_NAME} mkdir -p /data/data/{PACKAGE_NAME}/shared_prefs && '
            f'echo {_b64(xml)} | base64 -d | run-as {PACKAGE_NAME} tee {prefs_path} >/dev/null"'
        )
        return execute_adb(cmd, output=False).success

    def _sync_clock_to_persistence(self) -> None:
        """Synchronize Android clock after fixture data when configured.

        Apps often persist new rows with device time while task code runs on a
        host/sandbox whose default date may be older than bundled fixture data.
        DB-derived watermarks keep new UI items/logs/orders/messages sorted
        after existing data. When multiple tables affect ordering or evaluator
        timestamps, configure _TIMESTAMP_WATERMARK_QUERIES and this method uses
        the maximum valid timestamp across those tables.

        Some apps also have expiry-sensitive rows, such as status/story records
        filtered by `expires_at > now`. Configure _TIMESTAMP_UPPER_BOUND_SQL to
        cap the target clock before the earliest expiry, preserving those rows.

        This method is intentionally best-effort: a clock sync failure should be
        logged and reviewed, not silently replaced with host-wall-clock
        assumptions.
        """
        max_items: list[tuple[str, int]] = []

        watermark_sql = _TIMESTAMP_WATERMARK_SQL.strip()
        if watermark_sql:
            parsed = self._parse_timestamp_ms(self._sql_scalar(watermark_sql))
            if parsed is not None:
                max_items.append(("_TIMESTAMP_WATERMARK_SQL", parsed))
            else:
                logger.warning("timestamp watermark SQL returned no numeric value; skip scalar watermark")

        for label, sql in _TIMESTAMP_WATERMARK_QUERIES.items():
            parsed = self._parse_timestamp_ms(self._sql_scalar(sql))
            if parsed is not None:
                max_items.append((label, parsed))

        if not max_items:
            # No-op for apps without timestamp/order sensitivity.
            if watermark_sql or _TIMESTAMP_WATERMARK_QUERIES:
                logger.warning("no valid timestamp watermarks found; skip device clock sync")
            return

        source_label, max_ts_ms = max(max_items, key=lambda item: item[1])
        target_ms = max_ts_ms + int(_CLOCK_SYNC_OFFSET_SECONDS) * 1000

        upper_bound_sql = _TIMESTAMP_UPPER_BOUND_SQL.strip()
        if upper_bound_sql:
            upper_bound_ms = self._parse_timestamp_ms(self._sql_scalar(upper_bound_sql))
            if upper_bound_ms is not None:
                cap_ms = upper_bound_ms - int(_CLOCK_SYNC_UPPER_BOUND_MARGIN_SECONDS) * 1000
                if cap_ms > 0 and target_ms > cap_ms:
                    logger.info(
                        "device clock sync target capped by timestamp upper bound: "
                        f"source={source_label}, raw_target_ms={target_ms}, cap_ms={cap_ms}"
                    )
                    target_ms = cap_ms
            else:
                logger.warning("timestamp upper-bound SQL returned no numeric value; skip clock cap")

        target_epoch = target_ms // 1000
        result = execute_adb(f"shell su root date @{target_epoch}", output=True)
        if result.success:
            logger.info(
                "device clock synced after persistence watermark: "
                f"epoch={target_epoch}, source={source_label}, source_ms={max_ts_ms}"
            )
        else:
            logger.warning(
                "device clock sync failed; timestamp-sensitive tasks may be flaky: "
                f"{getattr(result, 'output', '') or getattr(result, 'error', '')}"
            )

    @staticmethod
    def _parse_timestamp_ms(value: str | None) -> int | None:
        """Parse epoch seconds or milliseconds into epoch milliseconds."""
        if value is None:
            return None
        text = value.strip()
        if not text:
            return None
        try:
            raw_ts = int(float(text))
        except ValueError:
            return None
        if raw_ts <= 0:
            return None
        # Epoch milliseconds are ~1e12 for current dates; epoch seconds are
        # ~1e9. Use a conservative threshold to support both conventions.
        return raw_ts if raw_ts > 10_000_000_000 else raw_ts * 1000

    def _post_install_hook(self, controller: AndroidController) -> bool:
        """Task files may override for resets/cleanup/start state."""
        return True

    def tear_down(self, controller: AndroidController) -> None:
        try:
            mock_apps.cleanup_mock_app(controller, self.APP_SPEC)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"cleanup_mock_app({self.APP_SPEC.display_name}) 失败: {exc}")
        return super().tear_down(controller)

    def _adb(self, cmd: str, *, output: bool = False):
        return execute_adb(cmd, output=output)

    def _shell_exec(self, shell_script: str, *, output: bool = False) -> bool | str | None:
        result = execute_adb(f'shell "{shell_script}"', output=output)
        if output:
            return result.output if result.success else None
        return result.success

    def _sql_cmd(self, sql: str) -> str:
        return f'shell "echo {_b64(sql)} | base64 -d | run-as {PACKAGE_NAME} sqlite3 {DB_PATH}"'

    def _sql_scalar(self, sql: str) -> str | None:
        result = execute_adb(self._sql_cmd(sql), output=True)
        if result.success and result.output and result.output.strip():
            return result.output.strip()
        return None

    def _sql_exec(self, sql: str) -> bool:
        return execute_adb(self._sql_cmd(sql), output=False).success

    def _sql_exec_many(self, statements: Iterable[str]) -> bool:
        sql = "\n".join(s.strip().rstrip(";") + ";" for s in statements if s and s.strip())
        return self._sql_exec(sql)

    def _query_int(self, sql: str, default: int = 0) -> int:
        value = self._sql_scalar(sql)
        try:
            return int(value) if value is not None else default
        except ValueError:
            return default

    def _query_bool01(self, sql: str) -> bool:
        return (self._sql_scalar(sql) or "").strip().lower() in {"1", "true"}

    def _now_ms(self) -> int:
        """Return Android device time in milliseconds, not host Python time.

        Use this for task start timestamps and timestamp-sensitive checks when
        the app writes persistence using Android system time.
        """
        result = execute_adb("shell date +%s%3N", output=True)
        if result.success and result.output and result.output.strip().isdigit():
            return int(result.output.strip())
        seconds_result = execute_adb("shell date +%s", output=True)
        if seconds_result.success and seconds_result.output and seconds_result.output.strip().isdigit():
            return int(seconds_result.output.strip()) * 1000
        logger.warning("failed to read Android device time; falling back to host time")
        return int(time.time() * 1000)

    def _prefs_contains(self, prefs_path: str, needle: str) -> bool:
        result = execute_adb(f'shell "run-as {PACKAGE_NAME} cat {prefs_path}"', output=True)
        return result.success and needle in (result.output or "")
