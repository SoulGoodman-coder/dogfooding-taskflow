from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, QSpacerItem, QSizePolicy,
)
from PyQt6.QtCore import pyqtSignal, Qt


class Sidebar(QWidget):
    page_changed = pyqtSignal(int)
    theme_toggled = pyqtSignal()
    rules_clicked = pyqtSignal()

    NAV_ITEMS = [
        ("\U0001f4ca", "仪表盘"),
        ("\U0001f4c1", "项目"),
        ("\U0001f4c5", "日历"),
        ("\U0001f4cb", "看板"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(200)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 20, 12, 16)
        layout.setSpacing(4)

        logo_label = QLabel("\u2699  TaskFlow")
        logo_label.setObjectName("titleLabel")
        logo_label.setStyleSheet("font-size: 18px; font-weight: bold; padding: 0 0 16px 4px;")
        layout.addWidget(logo_label)

        self._buttons: list[QPushButton] = []
        for i, (icon, text) in enumerate(self.NAV_ITEMS):
            btn = QPushButton(f"  {icon}  {text}")
            btn.setObjectName("sidebarBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, idx=i: self._on_click(idx))
            self._buttons.append(btn)
            layout.addWidget(btn)

        # 分隔线
        separator = QWidget()
        separator.setFixedHeight(1)
        separator.setStyleSheet("background-color: rgba(128, 128, 128, 0.3); margin: 8px 0;")
        layout.addWidget(separator)

        # 自动化规则按钮
        self._rules_btn = QPushButton("  \U0001f4c8  自动化规则")
        self._rules_btn.setObjectName("sidebarBtn")
        self._rules_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._rules_btn.clicked.connect(self._on_rules_click)
        layout.addWidget(self._rules_btn)

        layout.addSpacerItem(QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding))

        self._theme_btn = QPushButton("  \U0001f319  切换主题")
        self._theme_btn.setObjectName("sidebarBtn")
        self._theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._theme_btn.clicked.connect(self.theme_toggled.emit)
        layout.addWidget(self._theme_btn)

        if self._buttons:
            self._buttons[0].setChecked(True)

    def _on_click(self, index: int):
        for i, btn in enumerate(self._buttons):
            btn.setChecked(i == index)
        self._rules_btn.setChecked(False)
        self.page_changed.emit(index)

    def _on_rules_click(self):
        """打开规则管理器"""
        for btn in self._buttons:
            btn.setChecked(False)
        self.rules_clicked.emit()

    def set_theme_icon(self, theme: str):
        icon = "\u2600\ufe0f" if theme == "dark" else "\U0001f319"
        self._theme_btn.setText(f"  {icon}  切换主题")
