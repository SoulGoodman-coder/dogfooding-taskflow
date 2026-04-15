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
class TimeRecord:
    id: Optional[int] = None
    task_id: Optional[int] = None
    start_time: str = ""
    end_time: Optional[str] = None
    duration: int = 0
    type: str = "POMODORO"

    def __post_init__(self):
        now = datetime.now().isoformat()
        if not self.start_time:
            self.start_time = now
