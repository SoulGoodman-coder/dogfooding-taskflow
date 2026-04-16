from datetime import datetime, date, timedelta
from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from PyQt6.QtWidgets import QSystemTrayIcon

from database.db_manager import DatabaseManager
from database.models import Notification, NotificationType, Task
from utils.constants import REMINDER_DAYS_BEFORE, APP_NAME, DAILY_SUMMARY_TIME


class ReminderEngine(QObject):
    system_notification = pyqtSignal(str, str)
    notification_updated = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.db = DatabaseManager()

        self.check_timer = QTimer()
        self.check_timer.timeout.connect(self._check_reminders)
        self.check_timer.start(60000)

        self.daily_timer = QTimer()
        self.daily_timer.timeout.connect(self._check_daily_summary)
        self.daily_timer.start(60000)

        self._reminder_sent_cache = set()

    def _check_reminders(self):
        today = date.today()

        for days_before in REMINDER_DAYS_BEFORE:
            target_date = today + timedelta(days=days_before)
            tasks = self.db.get_tasks_by_date(target_date.isoformat())

            for task in tasks:
                cache_key = f"due_{task.id}_{days_before}"
                if cache_key in self._reminder_sent_cache:
                    continue

                if task.status in ["DONE", "ARCHIVED"]:
                    continue

                if days_before == 0:
                    title = "任务截止提醒"
                    message = f"任务 '{task.title}' 今天截止！"
                else:
                    title = "任务截止提醒"
                    message = f"任务 '{task.title}' 将在 {days_before} 天后截止"

                self._create_notification(title, message, task.id, NotificationType.DUE_DATE_REMINDER)
                self._reminder_sent_cache.add(cache_key)

    def _check_daily_summary(self):
        now = datetime.now()
        current_time = now.strftime("%H:%M")

        if current_time == DAILY_SUMMARY_TIME:
            cache_key = f"summary_{now.date().isoformat()}"
            if cache_key in self._reminder_sent_cache:
                return

            tasks = self.db.get_today_tasks()
            if not tasks:
                return

            task_list = "\n".join([f"- {t.title}" for t in tasks[:5]])
            if len(tasks) > 5:
                task_list += f"\n... 还有 {len(tasks) - 5} 个任务"

            title = "今日任务摘要"
            message = f"今天共有 {len(tasks)} 个任务截止：\n{task_list}"

            self._create_notification(title, message, None, NotificationType.TASK_SUMMARY)
            self._reminder_sent_cache.add(cache_key)

    def _create_notification(self, title: str, message: str, task_id: int, notif_type: NotificationType):
        notification = Notification(
            type=notif_type.value,
            title=title,
            message=message,
            task_id=task_id,
        )
        self.db.create_notification(notification)
        self.system_notification.emit(title, message)
        self.notification_updated.emit()

    def send_system_notification(self, title: str, message: str, tray_icon: QSystemTrayIcon):
        tray_icon.showMessage(
            title,
            message,
            QSystemTrayIcon.MessageIcon.Information,
            5000
        )
