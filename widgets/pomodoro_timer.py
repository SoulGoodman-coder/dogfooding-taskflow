from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QApplication, QGraphicsDropShadowEffect,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QPoint
from PyQt6.QtGui import QMouseEvent, QFont, QIcon

from database.db_manager import DatabaseManager
from database.models import TimeRecord


class PomodoroTimer(QFrame):
    timer_completed = pyqtSignal(int, int)
    timer_abandoned = pyqtSignal(int, int)

    POMODORO_MINUTES = 25
    BREAK_MINUTES = 5

    def __init__(self, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self._task_id = None
        self._record_id = None
        self._is_break = False
        self._remaining_seconds = self.POMODORO_MINUTES * 60
        self._is_running = False
        self._is_paused = False
        self._elapsed_seconds = 0

        self._drag_pos = None
        self._build_ui()
        self._setup_timer()
        self._apply_styles()

    def _build_ui(self):
        self.setObjectName("pomodoroTimer")
        self.setFixedSize(280, 180)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setColor(Qt.GlobalColor.black)
        shadow.setOffset(0, 4)
        self.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        header = QHBoxLayout()
        self._title_label = QLabel("番茄钟")
        self._title_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #cdd6f4;")
        header.addWidget(self._title_label)
        header.addStretch()

        self._close_btn = QPushButton("×")
        self._close_btn.setFixedSize(24, 24)
        self._close_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #cdd6f4;
                font-size: 18px;
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #f38ba8;
                color: #1e1e2e;
            }
        """)
        self._close_btn.clicked.connect(self._on_abandon)
        header.addWidget(self._close_btn)
        layout.addLayout(header)

        self._task_label = QLabel("未选择任务")
        self._task_label.setStyleSheet("font-size: 12px; color: #a6adc8;")
        self._task_label.setWordWrap(True)
        layout.addWidget(self._task_label)

        self._time_label = QLabel("25:00")
        self._time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._time_label.setStyleSheet("""
            font-size: 48px;
            font-weight: bold;
            color: #fab387;
            font-family: 'Consolas', 'Monaco', monospace;
        """)
        layout.addWidget(self._time_label)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)

        self._start_btn = QPushButton("开始")
        self._start_btn.setFixedHeight(36)
        self._start_btn.setStyleSheet("""
            QPushButton {
                background-color: #a6e3a1;
                color: #1e1e2e;
                border: none;
                border-radius: 6px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #b4f0af;
            }
            QPushButton:pressed {
                background-color: #94d789;
            }
        """)
        self._start_btn.clicked.connect(self._on_start_pause)
        btn_layout.addWidget(self._start_btn)

        self._abandon_btn = QPushButton("放弃")
        self._abandon_btn.setFixedHeight(36)
        self._abandon_btn.setStyleSheet("""
            QPushButton {
                background-color: #f38ba8;
                color: #1e1e2e;
                border: none;
                border-radius: 6px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #f5a0b3;
            }
            QPushButton:pressed {
                background-color: #e06c8a;
            }
        """)
        self._abandon_btn.clicked.connect(self._on_abandon)
        btn_layout.addWidget(self._abandon_btn)

        layout.addLayout(btn_layout)

    def _setup_timer(self):
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)
        self._timer.setInterval(1000)

    def _apply_styles(self):
        self.setStyleSheet("""
            #pomodoroTimer {
                background-color: #313244;
                border-radius: 12px;
                border: 1px solid #45475a;
            }
        """)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if event.buttons() == Qt.MouseButton.LeftButton and self._drag_pos is not None:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def start_for_task(self, task_id: int, task_title: str):
        self._task_id = task_id
        self._task_label.setText(task_title[:30] + "..." if len(task_title) > 30 else task_title)
        self._is_break = False
        self._remaining_seconds = self.POMODORO_MINUTES * 60
        self._elapsed_seconds = 0
        self._update_time_display()
        self._title_label.setText("番茄钟")
        self._time_label.setStyleSheet("""
            font-size: 48px;
            font-weight: bold;
            color: #fab387;
            font-family: 'Consolas', 'Monaco', monospace;
        """)

        record = TimeRecord(task_id=task_id, type="POMODORO")
        self._record_id = self.db.create_time_record(record)

        self.show()
        self._center_on_screen()

    def _center_on_screen(self):
        screen = QApplication.primaryScreen().geometry()
        self.move(
            screen.center().x() - self.width() // 2,
            screen.center().y() - self.height() // 2
        )

    def _on_start_pause(self):
        if not self._is_running:
            self._start()
        else:
            self._pause()

    def _start(self):
        self._is_running = True
        self._is_paused = False
        self._start_btn.setText("暂停")
        self._timer.start()

    def _pause(self):
        self._is_running = False
        self._is_paused = True
        self._start_btn.setText("继续")
        self._timer.stop()

    def _on_tick(self):
        self._remaining_seconds -= 1
        self._elapsed_seconds += 1
        self._update_time_display()

        if self._remaining_seconds <= 0:
            self._on_complete()

    def _update_time_display(self):
        minutes = self._remaining_seconds // 60
        seconds = self._remaining_seconds % 60
        self._time_label.setText(f"{minutes:02d}:{seconds:02d}")

    def _on_complete(self):
        self._timer.stop()
        self._is_running = False

        if self._record_id and not self._is_break:
            record = TimeRecord(
                id=self._record_id,
                task_id=self._task_id,
                start_time="",
                end_time="",
                duration=self._elapsed_seconds,
                type="POMODORO"
            )
            self.db.update_time_record(record)
            self.timer_completed.emit(self._task_id, self._elapsed_seconds)

        if not self._is_break:
            self._start_break()
        else:
            self.hide()

    def _start_break(self):
        self._is_break = True
        self._remaining_seconds = self.BREAK_MINUTES * 60
        self._title_label.setText("休息时间")
        self._time_label.setStyleSheet("""
            font-size: 48px;
            font-weight: bold;
            color: #a6e3a1;
            font-family: 'Consolas', 'Monaco', monospace;
        """)
        self._update_time_display()
        self._start_btn.setText("跳过")
        self._start_btn.clicked.disconnect()
        self._start_btn.clicked.connect(self.hide)

    def _on_abandon(self):
        self._timer.stop()
        self._is_running = False

        if self._record_id and self._elapsed_seconds > 0 and not self._is_break:
            record = TimeRecord(
                id=self._record_id,
                task_id=self._task_id,
                start_time="",
                end_time="",
                duration=self._elapsed_seconds,
                type="POMODORO"
            )
            self.db.update_time_record(record)
            self.timer_abandoned.emit(self._task_id, self._elapsed_seconds)

        self.hide()

    def closeEvent(self, event):
        self._on_abandon()
        event.accept()
