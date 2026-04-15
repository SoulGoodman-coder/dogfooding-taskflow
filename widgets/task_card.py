from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QMenu, QPushButton,
)
from PyQt6.QtCore import pyqtSignal, Qt, QMimeData
from PyQt6.QtGui import QDrag, QMouseEvent

from database.models import Task, Tag
from utils.constants import TaskPriority
from widgets.tag_widget import TagBar


class TaskCard(QFrame):
    edit_requested = pyqtSignal(int)
    delete_requested = pyqtSignal(int)
    status_change_requested = pyqtSignal(int, str)
    priority_change_requested = pyqtSignal(int, int)
    pomodoro_requested = pyqtSignal(int, str)

    def __init__(self, task: Task, tags: list[Tag] | None = None, parent=None):
        super().__init__(parent)
        self.task = task
        self.setObjectName("taskCard")
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        try:
            priority = TaskPriority(task.priority)
            priority_color = priority.color
        except ValueError:
            priority_color = "#9e9e9e"

        self._priority_dot = QLabel("\u25cf")
        self._priority_dot.setStyleSheet(f"color: {priority_color}; font-size: 14px;")
        self._priority_dot.setFixedWidth(16)
        top_row.addWidget(self._priority_dot)

        self._title_label = QLabel(task.title)
        self._title_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        self._title_label.setWordWrap(True)
        top_row.addWidget(self._title_label, 1)
        layout.addLayout(top_row)

        if task.due_date:
            self._due_label = QLabel(f"\U0001f4c5 {task.due_date}")
            self._due_label.setObjectName("subtitleLabel")
            self._due_label.setStyleSheet("font-size: 11px; color: #a6adc8;")
            layout.addWidget(self._due_label)

        self._tag_bar = TagBar()
        if tags:
            self._tag_bar.set_tags([(t.name, t.color) for t in tags])
        layout.addWidget(self._tag_bar)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        self._pomodoro_btn = QPushButton("⏱ 开始计时")
        self._pomodoro_btn.setFixedHeight(28)
        self._pomodoro_btn.setStyleSheet("""
            QPushButton {
                background-color: #fab387;
                color: #1e1e2e;
                border: none;
                border-radius: 4px;
                font-size: 11px;
                font-weight: bold;
                padding: 4px 10px;
            }
            QPushButton:hover {
                background-color: #fbcba8;
            }
            QPushButton:pressed {
                background-color: #e8a066;
            }
        """)
        self._pomodoro_btn.clicked.connect(self._on_pomodoro_clicked)
        btn_row.addWidget(self._pomodoro_btn)

        layout.addLayout(btn_row)

        self._drag_start = None

    def _on_pomodoro_clicked(self):
        if self.task.id is not None:
            self.pomodoro_requested.emit(self.task.id, self.task.title)

    def update_task(self, task: Task, tags: list[Tag] | None = None):
        self.task = task
        self._title_label.setText(task.title)
        try:
            priority_color = TaskPriority(task.priority).color
        except ValueError:
            priority_color = "#9e9e9e"
        self._priority_dot.setStyleSheet(f"color: {priority_color}; font-size: 14px;")

        if hasattr(self, "_due_label"):
            if task.due_date:
                self._due_label.setText(f"\U0001f4c5 {task.due_date}")
                self._due_label.show()
            else:
                self._due_label.hide()

        if tags:
            self._tag_bar.set_tags([(t.name, t.color) for t in tags])

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._drag_start is None:
            return
        if (event.position().toPoint() - self._drag_start).manhattanLength() < 20:
            return
        drag = QDrag(self)
        mime = QMimeData()
        mime.setText(str(self.task.id))
        drag.setMimeData(mime)
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        drag.exec(Qt.DropAction.MoveAction)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self._drag_start = None

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._drag_start = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if self.task.id is not None:
            self.edit_requested.emit(self.task.id)

    def _show_context_menu(self, pos):
        menu = QMenu(self)

        edit_action = menu.addAction("\u270f\ufe0f  编辑")
        edit_action.triggered.connect(lambda: self.edit_requested.emit(self.task.id))

        priority_menu = menu.addMenu("\u26a1  优先级")
        for p in TaskPriority:
            pa = priority_menu.addAction(f"{p.display_name}")
            pa.triggered.connect(lambda checked, pv=p.value: self.priority_change_requested.emit(self.task.id, pv))

        status_menu = menu.addMenu("\U0001f504  状态")
        from utils.constants import TaskStatus
        for s in TaskStatus:
            sa = status_menu.addAction(s.display_name)
            sa.triggered.connect(lambda checked, sv=s.value: self.status_change_requested.emit(self.task.id, sv))

        menu.addSeparator()
        delete_action = menu.addAction("\U0001f5d1\ufe0f  删除")
        delete_action.triggered.connect(lambda: self.delete_requested.emit(self.task.id))

        menu.exec(self.mapToGlobal(pos))
