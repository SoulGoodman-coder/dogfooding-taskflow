import json
from datetime import datetime, date, timedelta
from typing import Optional
from PyQt6.QtCore import QTimer, QObject, pyqtSignal

from database.db_manager import DatabaseManager
from database.models import RecurringTask, Task


class RecurringType:
    NONE = "none"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CUSTOM = "custom"


class RecurringTaskManager(QObject):
    task_created = pyqtSignal(int)

    def __init__(self, db: DatabaseManager, notification_manager=None):
        super().__init__()
        self.db = db
        self.notification_manager = notification_manager
        self._check_timer = QTimer()
        self._check_timer.timeout.connect(self._check_recurring_tasks)

    def start(self):
        self._check_timer.start(60000)
        self._process_due_recurring_tasks()

    def stop(self):
        self._check_timer.stop()

    def create_recurring_task(
        self,
        title: str,
        description: str = "",
        priority: int = 2,
        project_id: Optional[int] = None,
        recurring_type: str = RecurringType.NONE,
        recurring_config: dict = None,
        start_date: Optional[date] = None
    ) -> int:
        if recurring_type == RecurringType.NONE:
            return 0

        config = recurring_config or {}
        next_trigger = self._calculate_next_trigger(
            recurring_type, config, start_date or date.today()
        )

        recurring = RecurringTask(
            template_title=title,
            template_description=description,
            template_priority=priority,
            template_project_id=project_id,
            recurring_type=recurring_type,
            recurring_config=json.dumps(config),
            next_trigger_date=next_trigger.isoformat() if next_trigger else None,
            enabled=1
        )

        return self.db.create_recurring_task(recurring)

    def update_recurring_task(self, recurring_id: int, **kwargs):
        recurring = self.db.get_recurring_task(recurring_id)
        if not recurring:
            return

        for key, value in kwargs.items():
            if hasattr(recurring, key):
                if key == "recurring_config" and isinstance(value, dict):
                    value = json.dumps(value)
                setattr(recurring, key, value)

        if "recurring_type" in kwargs or "recurring_config" in kwargs:
            recurring.next_trigger_date = self._calculate_next_trigger(
                recurring.recurring_type,
                json.loads(recurring.recurring_config),
                date.today()
            ).isoformat()

        self.db.update_recurring_task(recurring)

    def _calculate_next_trigger(
        self,
        recurring_type: str,
        config: dict,
        from_date: date
    ) -> Optional[date]:
        if recurring_type == RecurringType.NONE:
            return None

        if recurring_type == RecurringType.DAILY:
            days = config.get("days", 1)
            return from_date + timedelta(days=days)

        elif recurring_type == RecurringType.WEEKLY:
            weekdays = config.get("weekdays", [from_date.weekday()])
            if not weekdays:
                return from_date + timedelta(weeks=1)

            current_weekday = from_date.weekday()
            for wd in sorted(weekdays):
                if wd > current_weekday:
                    return from_date + timedelta(days=wd - current_weekday)

            return from_date + timedelta(days=7 - current_weekday + weekdays[0])

        elif recurring_type == RecurringType.MONTHLY:
            day_of_month = config.get("day", from_date.day)
            next_month = from_date.replace(day=1) + timedelta(days=32)
            next_month = next_month.replace(day=1)

            try:
                return next_month.replace(day=day_of_month)
            except ValueError:
                return next_month.replace(day=28)

        elif recurring_type == RecurringType.CUSTOM:
            cron_expr = config.get("cron", "0 9 * * *")
            return self._parse_cron_next_date(cron_expr, from_date)

        return None

    def _parse_cron_next_date(self, cron_expr: str, from_date: date) -> date:
        parts = cron_expr.split()
        if len(parts) != 5:
            return from_date + timedelta(days=1)

        minute, hour, day_of_month, month, day_of_week = parts

        next_date = from_date + timedelta(days=1)

        if day_of_month != "*":
            try:
                target_day = int(day_of_month)
                if next_date.day != target_day:
                    next_month = next_date.replace(day=1) + timedelta(days=32)
                    next_date = next_month.replace(day=1)
                    try:
                        next_date = next_date.replace(day=target_day)
                    except ValueError:
                        next_date = next_date.replace(day=28)
            except:
                pass

        return next_date

    def _check_recurring_tasks(self):
        self._process_due_recurring_tasks()

    def _process_due_recurring_tasks(self):
        today = date.today().isoformat()
        recurring_tasks = self.db.get_enabled_recurring_tasks()

        for recurring in recurring_tasks:
            if not recurring.next_trigger_date:
                continue

            if recurring.next_trigger_date <= today:
                self._create_task_from_recurring(recurring)

    def _create_task_from_recurring(self, recurring: RecurringTask) -> int:
        task = Task(
            title=recurring.template_title,
            description=recurring.template_description,
            priority=recurring.template_priority,
            project_id=recurring.template_project_id,
            status="TODO",
            due_date=recurring.next_trigger_date,
            recurring_id=recurring.id
        )

        task_id = self.db.create_task(task)

        next_trigger = self._calculate_next_trigger(
            recurring.recurring_type,
            json.loads(recurring.recurring_config),
            date.fromisoformat(recurring.next_trigger_date)
        )

        if next_trigger:
            recurring.next_trigger_date = next_trigger.isoformat()
            self.db.update_recurring_task(recurring)

        if self.notification_manager:
            self.notification_manager.create_app_notification(
                title="周期性任务已创建",
                message=f"已自动创建任务「{task.title}」",
                task_id=task_id,
                notification_type="info"
            )

        self.task_created.emit(task_id)
        return task_id

    def get_all_recurring_tasks(self) -> list[RecurringTask]:
        return self.db.get_all_recurring_tasks()

    def get_recurring_task(self, recurring_id: int) -> Optional[RecurringTask]:
        return self.db.get_recurring_task(recurring_id)

    def delete_recurring_task(self, recurring_id: int):
        self.db.delete_recurring_task(recurring_id)

    def toggle_recurring_task(self, recurring_id: int, enabled: bool):
        recurring = self.db.get_recurring_task(recurring_id)
        if recurring:
            recurring.enabled = 1 if enabled else 0
            self.db.update_recurring_task(recurring)
