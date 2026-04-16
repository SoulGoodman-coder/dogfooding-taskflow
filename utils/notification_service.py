"""
提醒系统服务
支持: 截止日期提醒 / 定时提醒 / Windows系统通知 / 应用内通知
"""
import json
from datetime import datetime, date, timedelta
from typing import Optional, Callable

from PyQt6.QtCore import QTimer, QObject, pyqtSignal
from PyQt6.QtWidgets import QSystemTrayIcon

from database.db_manager import DatabaseManager
from database.models import Task, Notification, ReminderSetting
from utils.constants import TaskStatus, APP_NAME


class NotificationService(QObject):
    """通知服务"""
    
    # 信号
    notification_created = pyqtSignal(int)  # 通知ID
    notification_clicked = pyqtSignal(int)  # 通知ID
    
    def __init__(self, db: DatabaseManager, tray_icon: QSystemTrayIcon, parent=None):
        super().__init__(parent)
        self.db = db
        self.tray_icon = tray_icon
        self.settings = self.db.get_reminder_settings()
        
        # 定时器
        self._due_date_timer = QTimer(self)
        self._due_date_timer.timeout.connect(self._check_due_date_reminders)
        
        self._daily_summary_timer = QTimer(self)
        self._daily_summary_timer.timeout.connect(self._send_daily_summary)
        
        self._minute_timer = QTimer(self)
        self._minute_timer.timeout.connect(self._on_minute_tick)
        
        # 上次检查日期（避免重复发送）
        self._last_due_date_check: Optional[date] = None
        self._last_daily_summary_date: Optional[date] = None
        
        # 启动定时器
        self._start_timers()
    
    def _start_timers(self):
        """启动所有定时器"""
        # 每分钟检查一次截止日期提醒
        self._due_date_timer.start(60000)  # 60秒
        
        # 每分钟检查一次每日摘要
        self._daily_summary_timer.start(60000)  # 60秒
        
        # 每分钟触发一次tick
        self._minute_timer.start(60000)
        
        # 立即执行一次检查
        self._check_due_date_reminders()
        self._send_daily_summary()
    
    def _on_minute_tick(self):
        """每分钟触发"""
        pass  # 可用于其他定时检查
    
    def _check_due_date_reminders(self):
        """检查截止日期提醒"""
        today = date.today()
        
        # 避免同一天重复检查
        if self._last_due_date_check == today:
            return
        self._last_due_date_check = today
        
        # 解析提醒天数设置
        reminder_days = self._parse_reminder_days(self.settings.due_date_reminder_days)
        
        for days in reminder_days:
            tasks = self.db.get_tasks_due_in_days(days)
            for task in tasks:
                self._create_due_date_notification(task, days)
    
    def _parse_reminder_days(self, days_str: str) -> list[int]:
        """解析提醒天数字符串"""
        try:
            return [int(d.strip()) for d in days_str.split(",") if d.strip()]
        except ValueError:
            return [1, 3]  # 默认提前1天和3天
    
    def _create_due_date_notification(self, task: Task, days_before: int):
        """创建截止日期提醒通知"""
        if days_before == 0:
            title = f"任务今天到期"
            message = f"'{task.title}' 今天到期，请尽快处理！"
        else:
            title = f"任务即将到期"
            message = f"'{task.title}' 将在 {days_before} 天后到期"
        
        # 创建应用内通知
        notification = Notification(
            title=title,
            message=message,
            notification_type="due_date",
            related_task_id=task.id,
        )
        notification_id = self.db.create_notification(notification)
        
        # 发送Windows系统通知
        if self.settings.enable_windows_notification and self.tray_icon:
            self.tray_icon.showMessage(
                title,
                message,
                QSystemTrayIcon.MessageIcon.Information,
                5000  # 显示5秒
            )
        
        self.notification_created.emit(notification_id)
    
    def _send_daily_summary(self):
        """发送每日任务摘要"""
        now = datetime.now()
        today = date.today()
        
        # 避免同一天重复发送
        if self._last_daily_summary_date == today:
            return
        
        # 检查是否到达设定时间
        current_time = now.strftime("%H:%M")
        if current_time != self.settings.daily_summary_time:
            return
        
        self._last_daily_summary_date = today
        
        # 获取今日任务统计
        today_tasks = self.db.get_today_tasks()
        overdue_tasks = self.db.get_overdue_tasks()
        
        total_count = len(today_tasks) + len(overdue_tasks)
        
        if total_count == 0:
            return
        
        title = "今日任务摘要"
        message = f"您今天有 {len(today_tasks)} 个任务，{len(overdue_tasks)} 个逾期任务"
        
        # 创建应用内通知
        notification = Notification(
            title=title,
            message=message,
            notification_type="daily_summary",
        )
        notification_id = self.db.create_notification(notification)
        
        # 发送Windows系统通知
        if self.settings.enable_windows_notification and self.tray_icon:
            self.tray_icon.showMessage(
                title,
                message,
                QSystemTrayIcon.MessageIcon.Information,
                5000
            )
        
        self.notification_created.emit(notification_id)
    
    def send_custom_notification(self, title: str, message: str, notification_type: str = "system", 
                                  related_task_id: Optional[int] = None):
        """发送自定义通知"""
        notification = Notification(
            title=title,
            message=message,
            notification_type=notification_type,
            related_task_id=related_task_id,
        )
        notification_id = self.db.create_notification(notification)
        
        # 发送Windows系统通知
        if self.settings.enable_windows_notification and self.tray_icon:
            self.tray_icon.showMessage(
                title,
                message,
                QSystemTrayIcon.MessageIcon.Information,
                5000
            )
        
        self.notification_created.emit(notification_id)
        return notification_id
    
    def refresh_settings(self):
        """刷新设置"""
        self.settings = self.db.get_reminder_settings()
    
    def stop(self):
        """停止所有定时器"""
        self._due_date_timer.stop()
        self._daily_summary_timer.stop()
        self._minute_timer.stop()


class NotificationCenter(QObject):
    """通知中心管理器"""
    
    unread_count_changed = pyqtSignal(int)
    
    def __init__(self, db: DatabaseManager, parent=None):
        super().__init__(parent)
        self.db = db
    
    def get_all_notifications(self, limit: int = 50) -> list[Notification]:
        """获取所有通知"""
        return self.db.get_all_notifications(limit)
    
    def get_unread_notifications(self) -> list[Notification]:
        """获取未读通知"""
        return self.db.get_unread_notifications()
    
    def get_unread_count(self) -> int:
        """获取未读数量"""
        return self.db.get_unread_count()
    
    def mark_as_read(self, notification_id: int):
        """标记通知为已读"""
        self.db.mark_notification_read(notification_id)
        self.unread_count_changed.emit(self.get_unread_count())
    
    def mark_all_as_read(self):
        """标记所有通知为已读"""
        self.db.mark_all_notifications_read()
        self.unread_count_changed.emit(0)
    
    def delete_notification(self, notification_id: int):
        """删除通知"""
        self.db.delete_notification(notification_id)
        self.unread_count_changed.emit(self.get_unread_count())
    
    def clear_old_notifications(self, days: int = 30):
        """清理旧通知"""
        self.db.delete_old_notifications(days)
        self.unread_count_changed.emit(self.get_unread_count())
