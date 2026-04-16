from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QPushButton, QSizePolicy, QMessageBox,
)
from PyQt6.QtCore import pyqtSignal, Qt, QMimeData

from database.db_manager import DatabaseManager
from database.models import Task
from utils.constants import TaskStatus, KANBAN_COLUMNS
from widgets.task_card import TaskCard


class KanbanColumn(QFrame):
    """A single Kanban column that accepts drops."""

    task_dropped = pyqtSignal(int, str)

    def __init__(self, status: TaskStatus, parent=None):
        super().__init__(parent)
        self.status = status
        self.setObjectName("kanbanColumn")
        self.setAcceptDrops(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumWidth(250)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(8, 8, 8, 8)
        self._layout.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel(f"{status.display_name}")
        title.setStyleSheet("font-size: 14px; font-weight: bold;")
        header.addWidget(title)

        self._count_label = QLabel("0")
        self._count_label.setObjectName("subtitleLabel")
        self._count_label.setStyleSheet("font-size: 12px;")
        header.addStretch()
        header.addWidget(self._count_label)
        self._layout.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        self._card_container = QWidget()
        self._card_container.setStyleSheet("background: transparent;")
        self._card_layout = QVBoxLayout(self._card_container)
        self._card_layout.setContentsMargins(0, 0, 0, 0)
        self._card_layout.setSpacing(8)
        self._card_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(self._card_container)

        self._layout.addWidget(scroll, 1)

    def add_card(self, card: TaskCard):
        self._card_layout.addWidget(card)
        self._update_count()

    def clear_cards(self):
        while self._card_layout.count():
            item = self._card_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._update_count()

    def _update_count(self):
        count = 0
        for i in range(self._card_layout.count()):
            if self._card_layout.itemAt(i).widget():
                count += 1
        self._count_label.setText(str(count))

    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()
            self.setStyleSheet(self.styleSheet())

    def dragMoveEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event):
        task_id_str = event.mimeData().text()
        if task_id_str.isdigit():
            self.task_dropped.emit(int(task_id_str), self.status.value)
            event.acceptProposedAction()


class KanbanView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self._current_project_id = None
        self._search_keyword = None
        self._build_ui()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 16, 24, 16)
        outer.setSpacing(12)

        header = QHBoxLayout()
        self._title_label = QLabel("看板")
        self._title_label.setObjectName("titleLabel")
        header.addWidget(self._title_label)
        header.addStretch()

        self._add_task_btn = QPushButton("+ 新建任务")
        self._add_task_btn.setObjectName("primaryBtn")
        self._add_task_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_task_btn.clicked.connect(self._on_add_task)
        header.addWidget(self._add_task_btn)

        self._back_btn = QPushButton("返回")
        self._back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._back_btn.clicked.connect(self._on_back)
        header.addWidget(self._back_btn)
        outer.addLayout(header)

        columns_layout = QHBoxLayout()
        columns_layout.setSpacing(12)

        self._columns: dict[str, KanbanColumn] = {}
        for status in KANBAN_COLUMNS:
            col = KanbanColumn(status)
            col.task_dropped.connect(self._on_task_dropped)
            self._columns[status.value] = col
            columns_layout.addWidget(col)

        outer.addLayout(columns_layout, 1)

    def load_project(self, project_id: int):
        self._current_project_id = project_id
        self._search_keyword = None
        project = self.db.get_project(project_id)
        if project:
            self._title_label.setText(f"看板 - {project.name}")
        self.refresh()

    def load_search_results(self, keyword: str):
        self._search_keyword = keyword
        self._current_project_id = None
        self._title_label.setText(f"搜索: {keyword}")
        self.refresh()

    def refresh(self):
        for col in self._columns.values():
            col.clear_cards()

        if self._search_keyword:
            tasks = self.db.search_tasks(self._search_keyword)
        else:
            tasks = self.db.get_all_tasks(project_id=self._current_project_id)

        for task in tasks:
            tags = self.db.get_task_tags(task.id)
            card = TaskCard(task, tags)
            card.edit_requested.connect(self._on_edit_task)
            card.delete_requested.connect(self._on_delete_task)
            card.status_change_requested.connect(self._on_task_dropped)
            card.priority_change_requested.connect(self._on_priority_change)

            status_val = task.status
            if status_val in self._columns:
                self._columns[status_val].add_card(card)

    def _on_task_dropped(self, task_id: int, new_status: str):
        task = self.db.get_task(task_id)
        if task:
            old_status = task.status
            self.db.update_task_status(task_id, new_status)
            task.status = new_status
            if old_status != new_status:
                from engine import RuleEngine
                rule_engine = RuleEngine()
                rule_engine.on_task_status_changed(task, old_status)
        self.refresh()
        self._notify_main()

    def _on_add_task(self):
        from ui.task_dialog import TaskDialog
        from engine import RuleEngine, CronScheduler

        dialog = TaskDialog(default_project_id=self._current_project_id, parent=self)
        if dialog.exec():
            task, tag_ids, recur_info = dialog.get_task_and_tags()
            task_id = self.db.create_task(task)
            task.id = task_id

            if tag_ids:
                self.db.set_task_tags(task_id, tag_ids)

            if recur_info:
                scheduler = CronScheduler()
                rule_id = scheduler.setup_recurrence(
                    task,
                    recur_info["recurrence_type"],
                    recur_info["cron_expression"]
                )
                task.recurrence_rule_id = rule_id
                self.db.update_task(task)

            rule_engine = RuleEngine()
            rule_engine.on_task_created(task)

            self.refresh()
            self._notify_main()

    def _on_edit_task(self, task_id: int):
        from ui.task_dialog import TaskDialog
        from engine import CronScheduler

        task = self.db.get_task(task_id)
        if not task:
            return
        old_status = task.status
        tags = self.db.get_task_tags(task_id)
        dialog = TaskDialog(task=task, task_tags=tags, parent=self)
        if dialog.exec():
            updated_task, tag_ids, recur_info = dialog.get_task_and_tags()
            updated_task.id = task_id
            self.db.update_task(updated_task)
            self.db.set_task_tags(task_id, tag_ids)

            if recur_info:
                existing = self.db.get_recurrence_rule_for_task(task_id)
                scheduler = CronScheduler()
                if existing:
                    existing.recurrence_type = recur_info["recurrence_type"]
                    existing.cron_expression = recur_info["cron_expression"]
                    if updated_task.due_date:
                        from datetime import date
                        due_date = date.fromisoformat(updated_task.due_date)
                        next_date = scheduler._calculate_next_date(existing, due_date)
                        if next_date:
                            existing.next_occurrence = next_date.isoformat()
                    self.db.update_recurrence_rule(existing)
                else:
                    rule_id = scheduler.setup_recurrence(
                        updated_task,
                        recur_info["recurrence_type"],
                        recur_info["cron_expression"]
                    )
                    updated_task.recurrence_rule_id = rule_id
                    self.db.update_task(updated_task)

            if old_status != updated_task.status:
                from engine import RuleEngine
                rule_engine = RuleEngine()
                rule_engine.on_task_status_changed(updated_task, old_status)

            self.refresh()
            self._notify_main()

    def _on_delete_task(self, task_id: int):
        task = self.db.get_task(task_id)
        if not task:
            return
        reply = QMessageBox.question(
            self, "确认删除",
            f"确定删除任务「{task.title}」？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_task(task_id)
            self.refresh()
            self._notify_main()

    def _on_priority_change(self, task_id: int, priority: int):
        task = self.db.get_task(task_id)
        if task:
            task.priority = priority
            self.db.update_task(task)
            self.refresh()

    def _on_back(self):
        main = self.window()
        if hasattr(main, "stack"):
            main.stack.setCurrentIndex(0)
            main.dashboard_view.refresh()

    def _notify_main(self):
        main = self.window()
        if hasattr(main, "_update_status_bar"):
            main._update_status_bar()
