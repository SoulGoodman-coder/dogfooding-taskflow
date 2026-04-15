from PyQt6.QtWidgets import QFrame, QVBoxLayout, QLabel
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QCursor


class StatCard(QFrame):
    clicked = pyqtSignal(str)

    def __init__(self, title: str, value: str = "0", color: str = "#cba6f7", card_id: str = "", parent=None):
        super().__init__(parent)
        self._card_id = card_id or title
        self._color = color
        self.setObjectName("statCard")
        self.setMinimumSize(160, 100)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(4)

        self._value_label = QLabel(value)
        self._value_label.setObjectName("statValue")
        self._value_label.setStyleSheet(f"color: {color};")
        self._value_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self._value_label)

        self._title_label = QLabel(title)
        self._title_label.setObjectName("statTitle")
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self._title_label)

        self._hint_label = QLabel("点击查看详情 →")
        self._hint_label.setStyleSheet("font-size: 10px; color: #7f849c;")
        layout.addWidget(self._hint_label)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._card_id)
        super().mousePressEvent(event)

    def set_value(self, value: str, color: str | None = None):
        self._value_label.setText(value)
        if color:
            self._color = color
            self._value_label.setStyleSheet(f"color: {color};")

    def set_title(self, title: str):
        self._title_label.setText(title)

    def get_card_id(self) -> str:
        return self._card_id
