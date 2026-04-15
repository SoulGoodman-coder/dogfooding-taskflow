from enum import Enum


class TaskStatus(str, Enum):
    TODO = "TODO"
    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"
    ARCHIVED = "ARCHIVED"

    @property
    def display_name(self) -> str:
        return {
            "TODO": "待办",
            "IN_PROGRESS": "进行中",
            "DONE": "已完成",
            "ARCHIVED": "已归档",
        }[self.value]


class TaskPriority(int, Enum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    URGENT = 4

    @property
    def display_name(self) -> str:
        return {1: "低", 2: "中", 3: "高", 4: "紧急"}[self.value]

    @property
    def color(self) -> str:
        return {
            1: "#4CAF50",
            2: "#2196F3",
            3: "#FF9800",
            4: "#F44336",
        }[self.value]


APP_NAME = "TaskFlow"
APP_VERSION = "1.0.0"
DB_NAME = "taskflow.db"

DEFAULT_PROJECT_COLORS = [
    "#F44336", "#E91E63", "#9C27B0", "#673AB7",
    "#3F51B5", "#2196F3", "#03A9F4", "#00BCD4",
    "#009688", "#4CAF50", "#8BC34A", "#CDDC39",
    "#FFC107", "#FF9800", "#FF5722", "#795548",
]

DEFAULT_TAG_COLORS = [
    "#ef5350", "#ab47bc", "#5c6bc0", "#42a5f5",
    "#26c6da", "#66bb6a", "#ffee58", "#ffa726",
    "#8d6e63", "#78909c",
]

KANBAN_COLUMNS = [
    TaskStatus.TODO,
    TaskStatus.IN_PROGRESS,
    TaskStatus.DONE,
    TaskStatus.ARCHIVED,
]


class TimeRecordType(str, Enum):
    WORK = "WORK"
    BREAK = "BREAK"

    @property
    def display_name(self) -> str:
        return {"WORK": "工作", "BREAK": "休息"}[self.value]


POMODORO_WORK_MINUTES = 25
POMODORO_BREAK_MINUTES = 5

