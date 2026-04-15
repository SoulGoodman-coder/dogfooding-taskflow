import calendar
from datetime import date, datetime

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout,
    QPushButton, QDialog, QListWidget, QListWidgetItem, QSizePolicy,
)
from PyQt6.QtCore import Qt

from database.db_manager import DatabaseManager
from utils.constants import TaskPriority, TaskStatus
from widgets.calendar_cell import CalendarCell


class CalendarView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        today = date.today()
        self._year = today.year
        self._month = today.month
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 16, 32, 16)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("日历")
        title.setObjectName("titleLabel")
        header.addWidget(title)
        header.addStretch()

        self._prev_btn = QPushButton("\u25c0")
        self._prev_btn.setFixedSize(36, 36)
        self._prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._prev_btn.clicked.connect(self._prev_month)
        header.addWidget(self._prev_btn)

        self._month_label = QLabel()
        self._month_label.setStyleSheet("font-size: 16px; font-weight: bold; padding: 0 12px;")
        header.addWidget(self._month_label)

        self._next_btn = QPushButton("\u25b6")
        self._next_btn.setFixedSize(36, 36)
        self._next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._next_btn.clicked.connect(self._next_month)
        header.addWidget(self._next_btn)

        layout.addLayout(header)

        weekday_row = QHBoxLayout()
        weekday_row.setSpacing(4)
        for name in ["一", "二", "三", "四", "五", "六", "日"]:
            lbl = QLabel(name)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("font-size: 13px; font-weight: bold; padding: 4px;")
            lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            weekday_row.addWidget(lbl)
        layout.addLayout(weekday_row)

        self._grid = QGridLayout()
        self._grid.setSpacing(4)
        layout.addLayout(self._grid, 1)

    def refresh(self):
        self._month_label.setText(f"{self._year} 年 {self._month} 月")
        self._rebuild_grid()

    def _rebuild_grid(self):
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cal = calendar.Calendar(firstweekday=0)
        month_days = cal.monthdatescalendar(self._year, self._month)

        tasks = self.db.get_tasks_for_month(self._year, self._month)
        task_map: dict[str, list] = {}
        for t in tasks:
            if t.due_date:
                task_map.setdefault(t.due_date, []).append(t)

        today = date.today()

        for row_idx, week in enumerate(month_days):
            for col_idx, day in enumerate(week):
                is_current = (day.month == self._month)
                cell = CalendarCell(day, is_current)
                cell.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
                cell.clicked.connect(self._on_cell_clicked)

                day_str = day.isoformat()
                for t in task_map.get(day_str, []):
                    overdue = (
                        day < today
                        and t.status not in (TaskStatus.DONE.value, TaskStatus.ARCHIVED.value)
                    )
                    try:
                        color = TaskPriority(t.priority).color
                    except ValueError:
                        color = "#cba6f7"
                    cell.add_task_indicator(t.title, color, overdue)

                self._grid.addWidget(cell, row_idx, col_idx)

    def _prev_month(self):
        if self._month == 1:
            self._month = 12
            self._year -= 1
        else:
            self._month -= 1
        self.refresh()

    def _next_month(self):
        if self._month == 12:
            self._month = 1
            self._year += 1
        else:
            self._month += 1
        self.refresh()

    def _on_cell_clicked(self, date_str: str):
        tasks = self.db.get_tasks_by_date(date_str)
        if not tasks:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(f"{date_str} 的任务")
        dialog.setMinimumSize(360, 300)
        layout = QVBoxLayout(dialog)

        lw = QListWidget()
        for t in tasks:
            try:
                pri = TaskPriority(t.priority).display_name
            except ValueError:
                pri = "?"
            try:
                status = TaskStatus(t.status).display_name
            except ValueError:
                status = t.status
            item = QListWidgetItem(f"[{pri}] {t.title}  ({status})")
            lw.addItem(item)
        layout.addWidget(lw)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        dialog.exec()
