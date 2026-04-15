from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSystemTrayIcon, QApplication,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont
from datetime import datetime

from database.db_manager import DatabaseManager
from database.models import TimeRecord


POMODORO_DURATION = 25 * 60
BREAK_DURATION = 5 * 60


class PomodoroTimer(QFrame):
    timer_completed = pyqtSignal(int, str)
    timer_abandoned = pyqtSignal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self._task_id: int | None = None
        self._task_title: str = ""
        self._remaining_seconds: int = 0
        self._total_seconds: int = 0
        self._is_running: bool = False
        self._is_paused: bool = False
        self._is_break: bool = False
        self._start_time: datetime | None = None
        self._paused_duration: int = 0
        self._pause_start: datetime | None = None

        self.setObjectName("pomodoroTimer")
        self.setFixedSize(280, 180)
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self._build_ui()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)

        self._drag_pos = None

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self._task_label = QLabel("选择任务开始计时")
        self._task_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._task_label.setStyleSheet("font-size: 12px; color: #a6adc8;")
        self._task_label.setWordWrap(True)
        layout.addWidget(self._task_label)

        self._mode_label = QLabel("番茄钟")
        self._mode_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._mode_label.setStyleSheet("font-size: 11px; color: #89b4fa;")
        layout.addWidget(self._mode_label)

        self._time_label = QLabel("25:00")
        self._time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = QFont()
        font.setPointSize(36)
        font.setBold(True)
        self._time_label.setFont(font)
        self._time_label.setStyleSheet("color: #cba6f7;")
        layout.addWidget(self._time_label)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self._start_btn = QPushButton("开始")
        self._start_btn.setObjectName("primaryBtn")
        self._start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._start_btn.clicked.connect(self._on_start)
        btn_row.addWidget(self._start_btn)

        self._pause_btn = QPushButton("暂停")
        self._pause_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pause_btn.clicked.connect(self._on_pause)
        self._pause_btn.setVisible(False)
        btn_row.addWidget(self._pause_btn)

        self._stop_btn = QPushButton("放弃")
        self._stop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._stop_btn.clicked.connect(self._on_stop)
        self._stop_btn.setVisible(False)
        btn_row.addWidget(self._stop_btn)

        layout.addLayout(btn_row)

        self._progress_label = QLabel("")
        self._progress_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._progress_label.setStyleSheet("font-size: 10px; color: #6c7086;")
        layout.addWidget(self._progress_label)

    def set_task(self, task_id: int, task_title: str):
        self._task_id = task_id
        self._task_title = task_title
        self._task_label.setText(task_title)
        self._reset_timer()

    def _reset_timer(self):
        self._timer.stop()
        self._is_running = False
        self._is_paused = False
        self._is_break = False
        self._remaining_seconds = POMODORO_DURATION
        self._total_seconds = POMODORO_DURATION
        self._paused_duration = 0
        self._pause_start = None
        self._start_time = None
        self._update_display()
        self._start_btn.setVisible(True)
        self._start_btn.setText("开始")
        self._pause_btn.setVisible(False)
        self._stop_btn.setVisible(False)
        self._mode_label.setText("番茄钟")
        self._mode_label.setStyleSheet("font-size: 11px; color: #89b4fa;")
        self._time_label.setStyleSheet("color: #cba6f7;")

    def _on_start(self):
        if self._task_id is None:
            return

        if self._is_running and not self._is_paused:
            return

        if self._is_paused:
            self._is_paused = False
            if self._pause_start:
                self._paused_duration += int((datetime.now() - self._pause_start).total_seconds())
            self._pause_btn.setText("暂停")
        else:
            self._start_time = datetime.now()
            self._is_running = True

        self._timer.start(1000)
        self._start_btn.setVisible(False)
        self._pause_btn.setVisible(True)
        self._stop_btn.setVisible(True)

    def _on_pause(self):
        if not self._is_running:
            return

        if self._is_paused:
            self._is_paused = False
            if self._pause_start:
                self._paused_duration += int((datetime.now() - self._pause_start).total_seconds())
            self._pause_btn.setText("暂停")
            self._timer.start(1000)
        else:
            self._is_paused = True
            self._pause_start = datetime.now()
            self._pause_btn.setText("继续")
            self._timer.stop()

    def _on_stop(self):
        if self._task_id is None or self._start_time is None:
            self._reset_timer()
            return

        elapsed = self._total_seconds - self._remaining_seconds
        if elapsed > 60:
            self._save_record(elapsed, "ABANDONED")
            self.timer_abandoned.emit(self._task_id, elapsed)

        self._reset_timer()

    def _on_tick(self):
        if self._remaining_seconds > 0:
            self._remaining_seconds -= 1
            self._update_display()
        else:
            self._timer.stop()
            self._on_timer_complete()

    def _on_timer_complete(self):
        if self._is_break:
            self._show_notification("休息结束", "准备开始下一个番茄钟吧！")
            self._reset_timer()
        else:
            self._save_record(self._total_seconds, "POMODORO")
            self.timer_completed.emit(self._task_id, self._task_title)
            self._show_notification("番茄钟完成", f"任务「{self._task_title}」专注25分钟，休息一下！")
            self._start_break()

    def _start_break(self):
        self._is_break = True
        self._remaining_seconds = BREAK_DURATION
        self._total_seconds = BREAK_DURATION
        self._start_time = datetime.now()
        self._paused_duration = 0
        self._pause_start = None
        self._is_paused = False
        self._update_display()
        self._mode_label.setText("休息时间")
        self._mode_label.setStyleSheet("font-size: 11px; color: #a6e3a1;")
        self._time_label.setStyleSheet("color: #a6e3a1;")
        self._start_btn.setVisible(True)
        self._start_btn.setText("开始休息")
        self._pause_btn.setVisible(False)
        self._stop_btn.setVisible(False)

    def _save_record(self, duration: int, record_type: str):
        if self._task_id is None or self._start_time is None:
            return

        record = TimeRecord(
            task_id=self._task_id,
            start_time=self._start_time.isoformat(),
            end_time=datetime.now().isoformat(),
            duration=duration,
            type=record_type,
        )
        self.db.create_time_record(record)

    def _update_display(self):
        minutes = self._remaining_seconds // 60
        seconds = self._remaining_seconds % 60
        self._time_label.setText(f"{minutes:02d}:{seconds:02d}")
        progress = int((1 - self._remaining_seconds / self._total_seconds) * 100)
        self._progress_label.setText(f"进度: {progress}%")

    def _show_notification(self, title: str, message: str):
        main_window = QApplication.instance().activeWindow()
        if main_window and hasattr(main_window, 'tray'):
            main_window.tray.showMessage(
                title, message, QSystemTrayIcon.MessageIcon.Information, 3000
            )

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None

    def is_active(self) -> bool:
        return self._is_running and not self._is_paused

    def get_current_task_id(self) -> int | None:
        return self._task_id if self._is_running else None
