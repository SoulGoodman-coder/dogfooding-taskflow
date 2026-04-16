from utils.constants import TaskStatus, TaskPriority


class TriggerType:
    TASK_CREATED = "task_created"
    TASK_STATUS_CHANGED = "task_status_changed"
    TASK_DUE_DATE_REACHED = "task_due_date_reached"
    SCHEDULED = "scheduled"


class ActionType:
    SET_PRIORITY = "set_priority"
    ADD_TAG = "add_tag"
    MOVE_TO_PROJECT = "move_to_project"
    SEND_NOTIFICATION = "send_notification"
    SET_STATUS = "set_status"


class RuleEngine:
    def __init__(self, db, notification_manager=None):
        self.db = db
        self.notification_manager = notification_manager

    def evaluate_rules(self, trigger_type: str, context: dict):
        rules = self.db.get_enabled_rules()
        matching_rules = [r for r in rules if r.trigger_type == trigger_type]

        for rule in matching_rules:
            if self._check_conditions(rule.condition_json, context):
                self._execute_actions(rule.action_json, context)

    def _check_conditions(self, condition_json: str, context: dict) -> bool:
        import json
        try:
            conditions = json.loads(condition_json)
        except:
            return False

        if not conditions:
            return True

        for key, expected_value in conditions.items():
            actual_value = context.get(key)
            if actual_value is None:
                return False

            if isinstance(expected_value, dict):
                op = expected_value.get("op", "eq")
                val = expected_value.get("value")

                if op == "eq" and actual_value != val:
                    return False
                elif op == "ne" and actual_value == val:
                    return False
                elif op == "in" and actual_value not in val:
                    return False
                elif op == "nin" and actual_value in val:
                    return False
                elif op == "contains" and val not in actual_value:
                    return False
            else:
                if actual_value != expected_value:
                    return False

        return True

    def _execute_actions(self, action_json: str, context: dict):
        import json
        from database.models import Task, Tag

        try:
            actions = json.loads(action_json)
        except:
            return

        if not actions:
            return

        task = context.get("task")
        if not task:
            return

        for action in actions:
            action_type = action.get("type")
            params = action.get("params", {})

            if action_type == ActionType.SET_PRIORITY:
                priority = params.get("priority", 2)
                task.priority = priority
                self.db.update_task(task)

            elif action_type == ActionType.SET_STATUS:
                status = params.get("status", "TODO")
                task.status = status
                self.db.update_task(task)

            elif action_type == ActionType.ADD_TAG:
                tag_name = params.get("tag_name", "")
                tag_color = params.get("tag_color", "#42a5f5")
                if tag_name:
                    tag = Tag(name=tag_name, color=tag_color)
                    tag_id = self.db.create_tag(tag)
                    current_tags = [t.id for t in self.db.get_task_tags(task.id)]
                    if tag_id not in current_tags:
                        current_tags.append(tag_id)
                        self.db.set_task_tags(task.id, current_tags)

            elif action_type == ActionType.MOVE_TO_PROJECT:
                project_id = params.get("project_id")
                task.project_id = project_id
                self.db.update_task(task)

            elif action_type == ActionType.SEND_NOTIFICATION:
                title = params.get("title", "规则通知")
                message = params.get("message", "")
                if self.notification_manager:
                    self.notification_manager.create_app_notification(
                        title=title,
                        message=message.format(task=task),
                        task_id=task.id
                    )
