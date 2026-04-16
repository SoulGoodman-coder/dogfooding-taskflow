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
    recurring_id: Optional[int] = None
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
    id: Optional[int] = None
    name: str = ""
    trigger_type: str = "task_created"
    condition_json: str = "{}"
    action_json: str = "{}"
    enabled: int = 1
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
    id: Optional[int] = None
    title: str = ""
    message: str = ""
    notification_type: str = "info"
    related_task_id: Optional[int] = None
    is_read: int = 0
    created_at: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()


@dataclass
class RecurringTask:
    id: Optional[int] = None
    template_title: str = ""
    template_description: str = ""
    template_priority: int = 2
    template_project_id: Optional[int] = None
    recurring_type: str = "none"
    recurring_config: str = "{}"
    next_trigger_date: Optional[str] = None
    enabled: int = 1
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self):
        now = datetime.now().isoformat()
        if not self.created_at:
            self.created_at = now
        if not self.updated_at:
            self.updated_at = now
