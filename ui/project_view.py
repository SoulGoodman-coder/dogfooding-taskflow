from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QPushButton, QGridLayout, QMessageBox, QSizePolicy,
)
from PyQt6.QtCore import pyqtSignal, Qt

from database.db_manager import DatabaseManager
from database.models import Project
from ui.project_dialog import ProjectDialog


class ProjectView(QWidget):
    open_kanban = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        container = QWidget()
        self._layout = QVBoxLayout(container)
        self._layout.setContentsMargins(32, 16, 32, 32)
        self._layout.setSpacing(20)

        header = QHBoxLayout()
        title = QLabel("项目列表")
        title.setObjectName("titleLabel")
        header.addWidget(title)
        header.addStretch()

        add_btn = QPushButton("+ 新建项目")
        add_btn.setObjectName("primaryBtn")
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.clicked.connect(self._on_add_project)
        header.addWidget(add_btn)
        self._layout.addLayout(header)

        self._grid_widget = QWidget()
        self._grid = QGridLayout(self._grid_widget)
        self._grid.setSpacing(16)
        self._layout.addWidget(self._grid_widget)

        self._layout.addStretch()
        scroll.setWidget(container)
        outer.addWidget(scroll)

    def refresh(self):
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        projects = self.db.get_all_projects()
        if not projects:
            empty = QLabel("还没有项目，点击右上角创建一个吧")
            empty.setObjectName("subtitleLabel")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._grid.addWidget(empty, 0, 0, 1, 3)
            return

        cols = 3
        for i, project in enumerate(projects):
            card = self._make_project_card(project)
            self._grid.addWidget(card, i // cols, i % cols)

    def _make_project_card(self, project: Project) -> QFrame:
        card = QFrame()
        card.setObjectName("projectCard")
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.setMinimumSize(240, 150)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(8)

        header = QHBoxLayout()
        color_bar = QLabel()
        color_bar.setFixedSize(6, 40)
        color_bar.setStyleSheet(f"background-color: {project.color}; border-radius: 3px;")
        header.addWidget(color_bar)

        name = QLabel(project.name)
        name.setStyleSheet("font-size: 16px; font-weight: bold;")
        name.setWordWrap(True)
        header.addWidget(name, 1)
        layout.addLayout(header)

        if project.description:
            desc = QLabel(project.description)
            desc.setObjectName("subtitleLabel")
            desc.setWordWrap(True)
            desc.setMaximumHeight(40)
            layout.addWidget(desc)

        prog = self.db.get_project_progress(project.id)
        stats = QLabel(f"任务: {prog['done']}/{prog['total']} 已完成")
        stats.setObjectName("subtitleLabel")
        layout.addWidget(stats)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        edit_btn = QPushButton("编辑")
        edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        edit_btn.clicked.connect(lambda: self._on_edit_project(project))
        btn_row.addWidget(edit_btn)

        del_btn = QPushButton("删除")
        del_btn.setObjectName("dangerBtn")
        del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        del_btn.clicked.connect(lambda: self._on_delete_project(project))
        btn_row.addWidget(del_btn)
        layout.addLayout(btn_row)

        card.mousePressEvent = lambda e, pid=project.id: self.open_kanban.emit(pid)
        return card

    def _on_add_project(self):
        dialog = ProjectDialog(parent=self)
        if dialog.exec():
            project = dialog.get_project()
            self.db.create_project(project)
            self.refresh()
            self._notify_main()

    def _on_edit_project(self, project: Project):
        dialog = ProjectDialog(project=project, parent=self)
        if dialog.exec():
            updated = dialog.get_project()
            self.db.update_project(updated)
            self.refresh()
            self._notify_main()

    def _on_delete_project(self, project: Project):
        reply = QMessageBox.question(
            self, "确认删除",
            f"确定删除项目「{project.name}」？\n项目下的任务不会被删除，但会变为无项目状态。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_project(project.id)
            self.refresh()
            self._notify_main()

    def _notify_main(self):
        main = self.window()
        if hasattr(main, "refresh_all"):
            main.refresh_all()
