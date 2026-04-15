from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QCursor

from datetime import datetime
from database.db_manager import DatabaseManager
from database.models import TimeRecord
from utils.constants import (
    POMODORO_WORK_MINUTES, POMODORO_BREAK_MINUTES, TimeRecordType
)


class PomodoroTimer(QWidget):
    timer_stopped = pyqtSignal()
    show_notification = pyqtSignal(str, str)

    def __init__(self, task_id: int, task_title: str, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self.task_id = task_id
        self.task_title = task_title
        self.is_running = False
        self.is_paused = False
        self.is_break = False
        self.current_record_id: int | None = None
        self.remaining_seconds = POMODORO_WORK_MINUTES * 60

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._build_ui()
        self._start_timer()
        self._drag_position = None

    def _build_ui(self):
        self.setFixedSize(280, 180)

        frame = QFrame()
        frame.setObjectName("pomodoroFrame")
        frame.setStyleSheet("""
            QFrame#pomodoroFrame {
                background-color: #1e1e2e;
                border-radius: 16px;
                border: 1px solid #45475a;
            }
        """)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        title = QLabel(self.task_title)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("color: #cdd6f4; font-size: 13px; font-weight: bold;")
        title.setWordWrap(True)
        layout.addWidget(title)

        self.mode_label = QLabel("🍅 工作时间")
        self.mode_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mode_label.setStyleSheet("color: #fab387; font-size: 12px;")
        layout.addWidget(self.mode_label)

        self.time_label = QLabel(self._format_time(self.remaining_seconds))
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time_label.setStyleSheet("color: #89dceb; font-size: 48px; font-weight: bold;")
        layout.addWidget(self.time_label)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)

        self.pause_btn = QPushButton("暂停")
        self.pause_btn.setStyleSheet("""
            QPushButton {
                background-color: #fab387;
                color: #1e1e2e;
                border: none;
                border-radius: 6px;
                padding: 6px 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #f9e2af;
            }
        """)
        self.pause_btn.clicked.connect(self._toggle_pause)
        btn_layout.addWidget(self.pause_btn)

        stop_btn = QPushButton("放弃")
        stop_btn.setStyleSheet("""
            QPushButton {
                background-color: #f38ba8;
                color: #1e1e2e;
                border: none;
                border-radius: 6px;
                padding: 6px 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #eba0ac;
            }
        """)
        stop_btn.clicked.connect(self._stop)
        btn_layout.addWidget(stop_btn)

        close_btn = QPushButton("×")
        close_btn.setFixedSize(28, 28)
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #45475a;
                color: #cdd6f4;
                border: none;
                border-radius: 14px;
                font-size: 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #585b70;
            }
        """)
        close_btn.clicked.connect(self._minimize)
        btn_layout.addWidget(close_btn)

        layout.addLayout(btn_layout)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(frame)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)

    def _format_time(self, seconds: int) -> str:
        minutes = seconds // 60
        secs = seconds % 60
        return f"{minutes:02d}:{secs:02d}"

    def _start_timer(self):
        self.is_running = True
        self.is_paused = False
        record = TimeRecord(
            task_id=self.task_id,
            start_time=datetime.now().isoformat(),
            type=TimeRecordType.BREAK.value if self.is_break else TimeRecordType.WORK.value,
        )
        self.current_record_id = self.db.create_time_record(record)

    def _toggle_pause(self):
        self.is_paused = not self.is_paused
        self.pause_btn.setText("继续" if self.is_paused else "暂停")

    def _tick(self):
        if self.is_paused or not self.is_running:
            return

        self.remaining_seconds -= 1
        self.time_label.setText(self._format_time(self.remaining_seconds))

        if self.remaining_seconds <= 0:
            self._on_timer_complete()

    def _on_timer_complete(self):
        self._save_record()

        if not self.is_break:
            self.show_notification.emit(
                "🍅 工作时间结束！",
                f"任务「{self.task_title}」的番茄钟已完成，开始休息 5 分钟吧！"
            )
            self.is_break = True
            self.remaining_seconds = POMODORO_BREAK_MINUTES * 60
            self.mode_label.setText("☕ 休息时间")
            self.mode_label.setStyleSheet("color: #a6e3a1; font-size: 12px;")
            self._start_timer()
        else:
            self.show_notification.emit(
                "☕ 休息结束！",
                "休息好了！准备好开始下一个番茄钟了吗？"
            )
            self.timer_stopped.emit()
            self.close()

    def _save_record(self):
        if self.current_record_id:
            record = TimeRecord(
                id=self.current_record_id,
                task_id=self.task_id,
                start_time="",
                end_time=datetime.now().isoformat(),
                duration=POMODORO_WORK_MINUTES * 60 - self.remaining_seconds if not self.is_break else POMODORO_BREAK_MINUTES * 60 - self.remaining_seconds,
                type=TimeRecordType.BREAK.value if self.is_break else TimeRecordType.WORK.value,
            )
            self.db.update_time_record(record)

    def _stop(self):
        self._save_record()
        self.timer_stopped.emit()
        self.close()

    def _minimize(self):
        self.hide()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            self.setCursor(QCursor(Qt.CursorShape.ClosedHandCursor))

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.MouseButton.LeftButton and self._drag_position:
            self.move(event.globalPosition().toPoint() - self._drag_position)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_position = None
        self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
