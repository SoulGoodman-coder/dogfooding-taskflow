from datetime import datetime, date, timedelta
from typing import Optional
from PyQt6.QtCore import QObject, QTimer

from database.db_manager import DatabaseManager
from database.models import Task, RecurrenceRule, RecurrenceType


class CronScheduler(QObject):
    def __init__(self):
        super().__init__()
        self.db = DatabaseManager()

        self.timer = QTimer()
        self.timer.timeout.connect(self._check_recurrences)
        self.timer.start(3600000)

    def _parse_cron(self, cron_expr: str) -> Optional[dict]:
        parts = cron_expr.strip().split()
        if len(parts) != 5:
            return None

        minute, hour, day, month, weekday = parts
        return {
            "minute": self._parse_cron_part(minute, 0, 59),
            "hour": self._parse_cron_part(hour, 0, 23),
            "day": self._parse_cron_part(day, 1, 31),
            "month": self._parse_cron_part(month, 1, 12),
            "weekday": self._parse_cron_part(weekday, 0, 6),
        }

    def _parse_cron_part(self, part: str, min_val: int, max_val: int) -> list[int]:
        if part == "*":
            return list(range(min_val, max_val + 1))

        result = []
        for item in part.split(","):
            if "-" in item:
                start, end = map(int, item.split("-"))
                result.extend(range(start, end + 1))
            elif "/" in item:
                base, step = item.split("/")
                if base == "*":
                    base = min_val
                start = int(base)
                result.extend(range(start, max_val + 1, int(step)))
            else:
                result.append(int(item))
        return sorted(set(result))

    def _calculate_next_date(self, rule: RecurrenceRule, from_date: date = None) -> Optional[date]:
        from_date = from_date or date.today()

        if rule.recurrence_type == RecurrenceType.DAILY.value:
            return from_date + timedelta(days=1)

        elif rule.recurrence_type == RecurrenceType.WEEKLY.value:
            return from_date + timedelta(weeks=1)

        elif rule.recurrence_type == RecurrenceType.MONTHLY.value:
            if from_date.month == 12:
                return date(from_date.year + 1, 1, from_date.day)
            return date(from_date.year, from_date.month + 1, from_date.day)

        elif rule.recurrence_type == RecurrenceType.CUSTOM_CRON.value:
            cron = self._parse_cron(rule.cron_expression)
            if not cron:
                return None

            for days_ahead in range(1, 366):
                check_date = from_date + timedelta(days=days_ahead)
                if check_date.day in cron["day"] and \
                   check_date.month in cron["month"] and \
                   check_date.weekday() in cron["weekday"]:
                    return check_date

        return None

    def _create_next_task(self, base_task: Task, next_date: date):
        new_task = Task(
            project_id=base_task.project_id,
            title=base_task.title,
            description=base_task.description,
            priority=base_task.priority,
            status="TODO",
            due_date=next_date.isoformat(),
            recurrence_rule_id=base_task.recurrence_rule_id,
        )
        new_task_id = self.db.create_task(new_task)

        tags = self.db.get_task_tags(base_task.id)
        if tags:
            tag_ids = [t.id for t in tags]
            self.db.set_task_tags(new_task_id, tag_ids)

        return new_task_id

    def _check_recurrences(self):
        today = date.today()
        rules = self.db.get_all_recurrence_rules()

        for rule in rules:
            if not rule.next_occurrence:
                task = self.db.get_task(rule.task_id)
                if task and task.due_date:
                    due_date = date.fromisoformat(task.due_date)
                    next_date = self._calculate_next_date(rule, due_date)
                    if next_date:
                        rule.next_occurrence = next_date.isoformat()
                        self.db.update_recurrence_rule(rule)
                continue

            next_date = date.fromisoformat(rule.next_occurrence)
            if next_date <= today:
                base_task = self.db.get_task(rule.task_id)
                if base_task:
                    self._create_next_task(base_task, next_date)

                    rule.last_occurrence = next_date.isoformat()
                    new_next = self._calculate_next_date(rule, next_date)
                    if new_next:
                        rule.next_occurrence = new_next.isoformat()
                    else:
                        rule.enabled = False
                    self.db.update_recurrence_rule(rule)

    def setup_recurrence(self, task: Task, recurrence_type: str, cron_expr: str = "") -> int:
        rule = RecurrenceRule(
            task_id=task.id,
            recurrence_type=recurrence_type,
            cron_expression=cron_expr,
        )

        if task.due_date:
            due_date = date.fromisoformat(task.due_date)
            next_date = self._calculate_next_date(rule, due_date)
            if next_date:
                rule.next_occurrence = next_date.isoformat()

        return self.db.create_recurrence_rule(rule)
