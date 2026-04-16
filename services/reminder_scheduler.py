from datetime import datetime, date, timedelta
from typing import Optional, Callable
from PyQt6.QtCore import QTimer, QObject, pyqtSignal

from database.db_manager import DatabaseManager
from database.models import Notification


class NotificationManager(QObject):
    notification_created = pyqtSignal(int)
    notification_count_changed = pyqtSignal(int)

    def __init__(self, db: DatabaseManager, tray_icon=None):
        super().__init__()
        self.db = db
        self.tray_icon = tray_icon

    def create_app_notification(self, title: str, message: str, task_id: Optional[int] = None, notification_type: str = "info"):
        notification = Notification(
            title=title,
            message=message,
            notification_type=notification_type,
            related_task_id=task_id
        )
        notification_id = self.db.create_notification(notification)
        self.notification_created.emit(notification_id)
        self.notification_count_changed.emit(self.db.get_unread_count())
        return notification_id

    def show_system_notification(self, title: str, message: str):
        if self.tray_icon:
            from PyQt6.QtWidgets import QSystemTrayIcon
            self.tray_icon.showMessage(
                title,
                message,
                QSystemTrayIcon.MessageIcon.Information,
                5000
            )

    def get_unread_count(self) -> int:
        return self.db.get_unread_count()

    def get_all_notifications(self, limit: int = 50):
        return self.db.get_all_notifications(limit)

    def get_unread_notifications(self):
        return self.db.get_unread_notifications()

    def mark_as_read(self, notification_id: int):
        self.db.mark_notification_read(notification_id)
        self.notification_count_changed.emit(self.db.get_unread_count())

    def mark_all_as_read(self):
        self.db.mark_all_notifications_read()
        self.notification_count_changed.emit(0)

    def delete_notification(self, notification_id: int):
        self.db.delete_notification(notification_id)
        self.notification_count_changed.emit(self.db.get_unread_count())

    def clear_all(self):
        self.db.clear_all_notifications()
        self.notification_count_changed.emit(0)


class ReminderScheduler(QObject):
    reminder_triggered = pyqtSignal(str, str, int)

    def __init__(self, db: DatabaseManager, notification_manager: NotificationManager):
        super().__init__()
        self.db = db
        self.notification_manager = notification_manager
        self._timers: list[QTimer] = []
        self._check_timer = QTimer()
        self._check_timer.timeout.connect(self._check_reminders)
        self._daily_summary_timer = QTimer()
        self._daily_summary_timer.timeout.connect(self._show_daily_summary)

    def start(self):
        self._check_timer.start(60000)
        self._schedule_daily_summary()
        self._check_due_date_reminders()

    def stop(self):
        self._check_timer.stop()
        self._daily_summary_timer.stop()
        for timer in self._timers:
            timer.stop()
        self._timers.clear()

    def _schedule_daily_summary(self):
        now = datetime.now()
        target_time = now.replace(hour=9, minute=0, second=0, microsecond=0)
        if now >= target_time:
            target_time += timedelta(days=1)

        delay_ms = int((target_time - now).total_seconds() * 1000)
        self._daily_summary_timer.start(delay_ms)

    def _show_daily_summary(self):
        today_tasks = self.db.get_today_tasks()
        overdue_tasks = self.db.get_overdue_tasks()

        summary_parts = []
        if today_tasks:
            summary_parts.append(f"今日任务: {len(today_tasks)} 项")
        if overdue_tasks:
            summary_parts.append(f"逾期任务: {len(overdue_tasks)} 项")

        if summary_parts:
            message = " | ".join(summary_parts)
            self.notification_manager.show_system_notification("今日任务摘要", message)
            self.notification_manager.create_app_notification(
                title="今日任务摘要",
                message=message,
                notification_type="info"
            )

        self._daily_summary_timer.setInterval(24 * 60 * 60 * 1000)

    def _check_reminders(self):
        self._check_due_date_reminders()

    def _check_due_date_reminders(self):
        from dateutil import parser

        today = date.today()
        reminder_days = self._get_reminder_days()

        all_tasks = self.db.get_all_tasks()
        for task in all_tasks:
            if not task.due_date or task.status in ["DONE", "ARCHIVED"]:
                continue

            try:
                due_date = parser.parse(task.due_date).date()
            except:
                continue

            days_until_due = (due_date - today).days

            if days_until_due in reminder_days or days_until_due == 0:
                if days_until_due == 0:
                    title = "任务今日截止"
                    message = f"任务「{task.title}」今天截止"
                elif days_until_due > 0:
                    title = f"任务将在 {days_until_due} 天后截止"
                    message = f"任务「{task.title}」将在 {days_until_due} 天后截止"
                else:
                    title = "任务已逾期"
                    message = f"任务「{task.title}」已逾期 {-days_until_due} 天"

                self.notification_manager.show_system_notification(title, message)
                self.notification_manager.create_app_notification(
                    title=title,
                    message=message,
                    task_id=task.id,
                    notification_type="warning" if days_until_due <= 0 else "info"
                )

    def _get_reminder_days(self) -> list[int]:
        setting = self.db.get_setting("reminder_days", "1,3")
        try:
            return [int(d.strip()) for d in setting.split(",") if d.strip().isdigit()]
        except:
            return [1, 3]

    def set_reminder_days(self, days: list[int]):
        self.db.set_setting("reminder_days", ",".join(str(d) for d in days))
