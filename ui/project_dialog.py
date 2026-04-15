from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QTextEdit, QPushButton, QGridLayout, QFrame, QMessageBox,
)
from PyQt6.QtCore import Qt

from database.models import Project
from utils.constants import DEFAULT_PROJECT_COLORS


class ProjectDialog(QDialog):
    def __init__(self, project: Project | None = None, parent=None):
        super().__init__(parent)
        self._project = project
        self._selected_color = project.color if project else DEFAULT_PROJECT_COLORS[4]
        self.setWindowTitle("编辑项目" if project and project.id else "新建项目")
        self.setFixedSize(440, 420)
        self._build_ui()
        if project and project.id:
            self._populate(project)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        layout.addWidget(QLabel("项目名称"))
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("输入项目名称...")
        layout.addWidget(self._name_edit)

        layout.addWidget(QLabel("项目描述"))
        self._desc_edit = QTextEdit()
        self._desc_edit.setPlaceholderText("输入项目描述（可选）...")
        self._desc_edit.setMaximumHeight(80)
        layout.addWidget(self._desc_edit)

        layout.addWidget(QLabel("选择颜色"))
        self._color_grid = QGridLayout()
        self._color_grid.setSpacing(8)
        self._color_buttons: list[QPushButton] = []
        for i, color in enumerate(DEFAULT_PROJECT_COLORS):
            btn = QPushButton()
            btn.setFixedSize(32, 32)
            btn.setStyleSheet(
                f"background-color: {color}; border-radius: 16px; border: 2px solid transparent;"
            )
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, c=color: self._select_color(c))
            self._color_buttons.append(btn)
            self._color_grid.addWidget(btn, i // 8, i % 8)
        layout.addLayout(self._color_grid)
        self._highlight_color(self._selected_color)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        save_btn = QPushButton("保存")
        save_btn.setObjectName("primaryBtn")
        save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _populate(self, project: Project):
        self._name_edit.setText(project.name)
        self._desc_edit.setPlainText(project.description)
        self._selected_color = project.color
        self._highlight_color(project.color)

    def _select_color(self, color: str):
        self._selected_color = color
        self._highlight_color(color)

    def _highlight_color(self, color: str):
        for i, btn in enumerate(self._color_buttons):
            c = DEFAULT_PROJECT_COLORS[i]
            if c == color:
                btn.setStyleSheet(
                    f"background-color: {c}; border-radius: 16px; border: 3px solid white;"
                )
            else:
                btn.setStyleSheet(
                    f"background-color: {c}; border-radius: 16px; border: 2px solid transparent;"
                )

    def _on_save(self):
        name = self._name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "项目名称不能为空")
            return
        self.accept()

    def get_project(self) -> Project:
        p = self._project if self._project else Project()
        p.name = self._name_edit.text().strip()
        p.description = self._desc_edit.toPlainText().strip()
        p.color = self._selected_color
        return p
