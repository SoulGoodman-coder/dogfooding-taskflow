from PyQt6.QtWidgets import QFrame, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt, pyqtSignal


class StatCard(QFrame):
    clicked = pyqtSignal()

    def __init__(self, title: str, value: str = "0", color: str = "#cba6f7", parent=None):
        super().__init__(parent)
        self.setObjectName("statCard")
        self.setMinimumSize(160, 100)
        self._color = color
        self.setCursor(Qt.CursorShape.PointingHandCursor)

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

    def set_value(self, value: str, color: str | None = None):
        self._value_label.setText(value)
        if color:
            self._color = color
            self._value_label.setStyleSheet(f"color: {color};")

    def set_title(self, title: str):
        self._title_label.setText(title)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)
