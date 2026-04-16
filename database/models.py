from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from enum import Enum


class TriggerType(str, Enum):
    TASK_CREATED = "task_created"
    STATUS_CHANGED = "status_changed"
    DUE_DATE_REACHED = "due_date_reached"
    SCHEDULED = "scheduled"

    @property
    def display_name(self) -> str:
        return {
            "task_created": "任务创建时",
            "status_changed": "状态变更时",
            "due_date_reached": "到达截止日期时",
            "scheduled": "定时触发",
        }[self.value]


class ActionType(str, Enum):
    SET_PRIORITY = "set_priority"
    ADD_TAG = "add_tag"
    MOVE_TO_PROJECT = "move_to_project"
    SEND_NOTIFICATION = "send_notification"

    @property
    def display_name(self) -> str:
        return {
            "set_priority": "自动设置优先级",
            "add_tag": "自动打标签",
            "move_to_project": "自动移动到项目",
            "send_notification": "发送通知",
        }[self.value]


class RecurrenceType(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CUSTOM_CRON = "custom_cron"

    @property
    def display_name(self) -> str:
        return {
            "daily": "每天",
            "weekly": "每周",
            "monthly": "每月",
            "custom_cron": "自定义Cron",
        }[self.value]


class NotificationType(str, Enum):
    DUE_DATE_REMINDER = "due_date_reminder"
    TASK_SUMMARY = "task_summary"
    RULE_TRIGGERED = "rule_triggered"
    SYSTEM = "system"


@dataclass
class Rule:
    id: Optional[int] = None
    name: str = ""
    trigger_type: str = ""
    condition_json: str = "{}"
    action_json: str = "{}"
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
class RecurrenceRule:
    id: Optional[int] = None
    task_id: int = 0
    recurrence_type: str = ""
    cron_expression: str = ""
    last_occurrence: Optional[str] = None
    next_occurrence: Optional[str] = None
    enabled: bool = True
    created_at: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()


@dataclass
class Notification:
    id: Optional[int] = None
    type: str = ""
    title: str = ""
    message: str = ""
    read: bool = False
    task_id: Optional[int] = None
    created_at: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()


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
    recurrence_rule_id: Optional[int] = None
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
