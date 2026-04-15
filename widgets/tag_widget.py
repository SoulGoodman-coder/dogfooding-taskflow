from PyQt6.QtWidgets import QLabel, QHBoxLayout, QWidget
from PyQt6.QtCore import Qt


class TagLabel(QLabel):
    """A single colored tag badge."""

    def __init__(self, name: str, color: str = "#42a5f5", parent=None):
        super().__init__(parent)
        self.setObjectName("tagLabel")
        self.setText(name)
        self._apply_color(color)

    def _apply_color(self, color: str):
        self.setStyleSheet(
            f"background-color: {color}; color: white; border-radius: 4px; "
            f"padding: 2px 8px; font-size: 11px; font-weight: bold;"
        )


class TagBar(QWidget):
    """A horizontal row of tag badges."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(4)
        self._layout.setAlignment(Qt.AlignmentFlag.AlignLeft)

    def set_tags(self, tags: list[tuple[str, str]]):
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for name, color in tags:
            self._layout.addWidget(TagLabel(name, color))
