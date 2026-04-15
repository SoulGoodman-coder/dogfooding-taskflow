from datetime import date

from PyQt6.QtWidgets import QFrame, QVBoxLayout, QLabel
from PyQt6.QtCore import pyqtSignal, Qt


class CalendarCell(QFrame):
    clicked = pyqtSignal(str)

    def __init__(self, cell_date: date | None = None, is_current_month: bool = True, parent=None):
        super().__init__(parent)
        self.cell_date = cell_date
        self._is_current_month = is_current_month
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        if cell_date and cell_date == date.today():
            self.setObjectName("calendarCellToday")
        elif is_current_month:
            self.setObjectName("calendarCell")
        else:
            self.setObjectName("calendarCellOther")

        self.setMinimumSize(100, 80)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(2)

        day_text = str(cell_date.day) if cell_date else ""
        self._day_label = QLabel(day_text)
        self._day_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        if cell_date and cell_date == date.today():
            self._day_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        elif not is_current_month:
            self._day_label.setStyleSheet("color: #6c6f85; font-size: 12px;")
        else:
            self._day_label.setStyleSheet("font-size: 12px;")
        layout.addWidget(self._day_label)

        self._task_container = QVBoxLayout()
        self._task_container.setContentsMargins(0, 0, 0, 0)
        self._task_container.setSpacing(1)
        layout.addLayout(self._task_container)

        layout.addStretch()

    def add_task_indicator(self, title: str, color: str = "#cba6f7", overdue: bool = False):
        label = QLabel(title)
        label.setStyleSheet(
            f"background-color: {color if not overdue else '#f38ba8'}; "
            f"color: white; font-size: 10px; padding: 1px 4px; border-radius: 3px;"
        )
        label.setMaximumHeight(16)
        label.setWordWrap(False)
        if self._task_container.count() < 3:
            self._task_container.addWidget(label)
        elif self._task_container.count() == 3:
            more = QLabel("...")
            more.setStyleSheet("font-size: 10px; color: #a6adc8;")
            more.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._task_container.addWidget(more)

    def clear_tasks(self):
        while self._task_container.count():
            item = self._task_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def mousePressEvent(self, event):
        if self.cell_date:
            self.clicked.emit(self.cell_date.isoformat())
        super().mousePressEvent(event)
