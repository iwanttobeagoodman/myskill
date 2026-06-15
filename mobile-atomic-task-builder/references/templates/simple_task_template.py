from __future__ import annotations

from android_tasks_yangjianbin.tasks.definitions.{{APP_PACKAGE}}._base import {{APP_PASCAL_NAME}}BaseTask
from seed_android_env.runtime.controller import AndroidController


class {{TASK_CLASS_NAME}}({{APP_PASCAL_NAME}}BaseTask):
    """{{ONE_LINE_FUNCTION_POINT}}"""

    # Use user-facing wording: describe the visible action/target, not the verification mechanism.
    goal = "{{CHINESE_GOAL_WITH_EXISTING_VISIBLE_TARGET}}"
    goal_en = "{{ENGLISH_GOAL_OPTIONAL}}"
    # CHECK_POINT_ID must be provided by the caller; never guess it from function order.
    task_tags = {{APP_PASCAL_NAME}}BaseTask.task_tags | {"{{DOMAIN_TAG}}", "{{CHECK_POINT_ID}}"}
    check_point_ids = ["{{CHECK_POINT_ID}}"]
    action_names = ["{{ACTION_NAME}}"]

    # Existing initial-state target. Do not set these to newly inserted rows.
    target_id = {{EXISTING_TARGET_ID}}
    target_label = "{{EXISTING_VISIBLE_LABEL}}"
    expected_value = "{{EXPECTED_VALUE_OR_TEXT}}"

    def _post_install_hook(self, controller: AndroidController) -> bool:
        # Reset existing target state and clean previous task output only.
        # Do not insert the target business object here.
        return self._sql_exec_many([
            "{{RESET_EXISTING_TARGET_SQL}}",
            "{{CLEAN_PREVIOUS_TASK_OUTPUT_SQL_OR_DELETE_THIS_LINE}}",
        ])

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        observed = self._sql_scalar("{{SUCCESS_SQL_RETURNING_VALUE_OR_COUNT}}")
        if {{SUCCESS_CONDITION_USING_OBSERVED}}:
            return 1.0, "Success"
        return 0.0, f"{{FAILURE_MESSAGE_PREFIX}}，当前值/数量: {observed!r}"
