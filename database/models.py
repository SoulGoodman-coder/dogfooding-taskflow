from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Project:
    id: Optional[int] = None
    name: str = ""
    description: str = ""
    color: str = "#2196F3"
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self):
        now = datetime.now().isoformat()
        if not self.created_at:
            self.created_at = now
        if not self.updated_at:
            self.updated_at = now


@dataclass
class Task:
    id: Optional[int] = None
    project_id: Optional[int] = None
    title: str = ""
    description: str = ""
    priority: int = 2
    status: str = "TODO"
    due_date: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self):
        now = datetime.now().isoformat()
        if not self.created_at:
            self.created_at = now
        if not self.updated_at:
            self.updated_at = now


@dataclass
class Tag:
    id: Optional[int] = None
    name: str = ""
    color: str = "#42a5f5"


@dataclass
class TaskTag:
    task_id: int = 0
    tag_id: int = 0


@dataclass
class Setting:
    key: str = ""
    value: str = ""


@dataclass
class Rule:
    """自动化规则模型"""
    id: Optional[int] = None
    name: str = ""
    trigger_type: str = ""  # task_created, status_changed, due_date_approaching, scheduled
    condition_json: str = "{}"  # JSON格式的条件配置
    action_json: str = "{}"  # JSON格式的动作配置
    enabled: bool = True
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self):
        now = datetime.now().isoformat()
        if not self.created_at:
            self.created_at = now
        if not self.updated_at:
            self.updated_at = now


@dataclass
class Notification:
    """通知模型"""
    id: Optional[int] = None
    title: str = ""
    message: str = ""
    notification_type: str = ""  # due_date, daily_summary, rule_triggered, system
    related_task_id: Optional[int] = None
    related_rule_id: Optional[int] = None
    is_read: bool = False
    created_at: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()


@dataclass
class RecurringTask:
    """周期性任务配置模型"""
    id: Optional[int] = None
    task_id: int = 0  # 关联的原始任务
    recurrence_type: str = ""  # daily, weekly, monthly, custom
    cron_expression: Optional[str] = None  # 自定义cron表达式
    interval_days: int = 1  # 间隔天数
    end_date: Optional[str] = None  # 结束日期
    last_generated_at: Optional[str] = None  # 上次生成时间
    next_due_date: Optional[str] = None  # 下次截止日期
    enabled: bool = True
    created_at: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()


@dataclass
class ReminderSetting:
    """提醒设置模型"""
    id: Optional[int] = None
    user_id: int = 0
    due_date_reminder_days: str = "1,3"  # 提前提醒天数，逗号分隔
    daily_summary_time: str = "09:00"  # 每日摘要时间
    enable_windows_notification: bool = True
    enable_in_app_notification: bool = True
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self):
        now = datetime.now().isoformat()
        if not self.created_at:
            self.created_at = now
        if not self.updated_at:
            self.updated_at = now
