import json
from typing import Optional, Callable
from PyQt6.QtCore import QObject, pyqtSignal

from database.db_manager import DatabaseManager
from database.models import Rule, Task, TriggerType, ActionType, Notification, NotificationType


class RuleEngine(QObject):
    rule_triggered = pyqtSignal(int, str)

    def __init__(self):
        super().__init__()
        self.db = DatabaseManager()

    def _check_condition(self, condition: dict, task: Task, context: dict = None) -> bool:
        if not condition:
            return True
        context = context or {}

        if "priority_ge" in condition:
            if task.priority < condition["priority_ge"]:
                return False

        if "status_in" in condition:
            if task.status not in condition["status_in"]:
                return False

        if "project_id" in condition:
            if task.project_id != condition["project_id"]:
                return False

        if "title_contains" in condition:
            if condition["title_contains"].lower() not in task.title.lower():
                return False

        if "has_tag" in condition:
            tags = self.db.get_task_tags(task.id)
            tag_names = [t.name.lower() for t in tags]
            if condition["has_tag"].lower() not in tag_names:
                return False

        if "status_changed_to" in condition and context.get("old_status"):
            if context["old_status"] != task.status:
                if task.status != condition["status_changed_to"]:
                    return False

        return True

    def _execute_action(self, action: dict, task: Task) -> bool:
        action_type = action.get("type")

        if action_type == ActionType.SET_PRIORITY.value:
            priority = action.get("priority", 2)
            task.priority = priority
            self.db.update_task(task)
            return True

        elif action_type == ActionType.ADD_TAG.value:
            tag_id = action.get("tag_id")
            if tag_id:
                current_tags = self.db.get_task_tags(task.id)
                tag_ids = [t.id for t in current_tags]
                if tag_id not in tag_ids:
                    tag_ids.append(tag_id)
                    self.db.set_task_tags(task.id, tag_ids)
            return True

        elif action_type == ActionType.MOVE_TO_PROJECT.value:
            project_id = action.get("project_id")
            if project_id:
                task.project_id = project_id
                self.db.update_task(task)
            return True

        elif action_type == ActionType.SEND_NOTIFICATION.value:
            title = action.get("title", "自动化规则")
            message = action.get("message", f"任务 '{task.title}' 触发了自动化规则")
            notification = Notification(
                type=NotificationType.RULE_TRIGGERED.value,
                title=title,
                message=message,
                task_id=task.id,
            )
            self.db.create_notification(notification)
            self.rule_triggered.emit(task.id, message)
            return True

        return False

    def process_trigger(self, trigger_type: str, task: Task, context: dict = None):
        rules = self.db.get_rules_by_trigger(trigger_type)

        for rule in rules:
            try:
                condition = json.loads(rule.condition_json)
                action = json.loads(rule.action_json)

                if self._check_condition(condition, task, context):
                    self._execute_action(action, task)
            except Exception as e:
                print(f"Error processing rule {rule.id}: {e}")

    def on_task_created(self, task: Task):
        self.process_trigger(TriggerType.TASK_CREATED.value, task)

    def on_task_status_changed(self, task: Task, old_status: str):
        context = {"old_status": old_status}
        self.process_trigger(TriggerType.STATUS_CHANGED.value, task, context)

    def on_due_date_reached(self, task: Task):
        self.process_trigger(TriggerType.DUE_DATE_REACHED.value, task)
