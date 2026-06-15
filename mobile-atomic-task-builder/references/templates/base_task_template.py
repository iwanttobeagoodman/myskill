"""{{APP_DISPLAY_NAME}} task base template.

Replace {{PLACEHOLDERS}} before use. This template assumes an Android mock app,
SQLite/Room DB, and the repository's BaseTask contract.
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
# Optional: set when app uses SharedPreferences login/session.
PREFS_FILE_PATH = "{{OPTIONAL_PREFS_FILE_PATH}}"
CURRENT_USER_ID = {{CURRENT_USER_ID_OR_NONE}}

_LAUNCH_WAIT_SECONDS = {{LAUNCH_WAIT_SECONDS}}
_READY_TABLE = "{{READY_TABLE_NAME}}"


def _probe_db_ready(package_name: str, db_path: str, timeout_seconds: float = 60.0) -> bool:
    deadline = time.time() + timeout_seconds
    probe_sql = f"SELECT name FROM sqlite_master WHERE type='table' AND name='{_READY_TABLE}';"
    probe_cmd = (
        f'shell "run-as {package_name} test -f {db_path} && '
        f"run-as {package_name} sqlite3 {db_path} \"{probe_sql}\""
    )
    while time.time() < deadline:
        result = execute_adb(probe_cmd, output=True)
        if result.success and _READY_TABLE in (result.output or ""):
            return True
        time.sleep(1.0)
    return False


class {{APP_PASCAL_NAME}}BaseTask(BaseTask):
    """Shared mechanics only; task-specific files choose targets and checks."""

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

        # Optional login/session setup. Implement only after reading source.
        if not self._ensure_session_state():
            return self.fail_init("写入登录态失败", stage="ensure_session_state")

        return self._post_install_hook(controller)

    def _ensure_session_state(self) -> bool:
        """Override or edit for app-specific login/session. Return True if not needed."""
        return True

    def _post_install_hook(self, controller: AndroidController) -> bool:
        """Task files override for resetting existing state only."""
        return True

    def tear_down(self, controller: AndroidController) -> None:
        try:
            mock_apps.cleanup_mock_app(controller, self.APP_SPEC)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"cleanup_mock_app({self.APP_SPEC.display_name}) 失败: {exc}")
        return super().tear_down(controller)

    # SQLite helpers
    def _sql_cmd(self, sql: str) -> str:
        sql_b64 = base64.b64encode(sql.encode("utf-8")).decode("utf-8")
        return f'shell "echo {sql_b64} | base64 -d | run-as {PACKAGE_NAME} sqlite3 {DB_PATH}"'

    def _sql_scalar(self, sql: str) -> str | None:
        result = execute_adb(self._sql_cmd(sql), output=True)
        if result.success and result.output and result.output.strip():
            return result.output.strip()
        return None

    def _sql_exec(self, sql: str) -> bool:
        return execute_adb(self._sql_cmd(sql), output=False).success

    def _sql_exec_many(self, statements: Iterable[str]) -> bool:
        sql = "\n".join(s.strip().rstrip(";") + ";" for s in statements if s.strip())
        return self._sql_exec(sql)

    def _query_int(self, sql: str, default: int = 0) -> int:
        value = self._sql_scalar(sql)
        try:
            return int(value) if value is not None else default
        except ValueError:
            return default

    def _query_bool01(self, sql: str) -> bool:
        return (self._sql_scalar(sql) or "").strip().lower() in {"1", "true"}
