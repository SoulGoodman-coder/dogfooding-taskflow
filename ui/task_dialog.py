from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QTextEdit, QComboBox, QDateEdit, QPushButton, QCheckBox,
    QMessageBox, QScrollArea, QWidget, QGridLayout, QFrame,
    QColorDialog, QTabWidget, QListWidget, QListWidgetItem, QInputDialog,
)
from PyQt6.QtCore import Qt, QDate

from database.db_manager import DatabaseManager
from database.models import Task, Tag, Note
from utils.constants import TaskPriority, TaskStatus, DEFAULT_TAG_COLORS
from widgets.markdown_editor import MarkdownEditor
from widgets.attachment_manager import AttachmentManager


class TaskDialog(QDialog):
    def __init__(
        self,
        task: Task | None = None,
        task_tags: list[Tag] | None = None,
        default_project_id: int | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.db = DatabaseManager()
        self._task = task
        self._task_tags = task_tags or []
        self._default_project_id = default_project_id
        self._current_note = None
        self.setWindowTitle("编辑任务" if task and task.id else "新建任务")
        self.setMinimumSize(650, 650)
        self._build_ui()
        if task and task.id:
            self._populate(task)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        self._tabs = QTabWidget()
        self._tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #45475a;
                border-radius: 8px;
                background: #1e1e2e;
            }
            QTabBar::tab {
                background: #313244;
                padding: 8px 16px;
                margin-right: 4px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }
            QTabBar::tab:selected {
                background: #1e1e2e;
                border-bottom: 2px solid #89b4fa;
            }
        """)

        self._build_basic_tab()
        self._build_notes_tab()
        if self._task and self._task.id:
            self._build_attachments_tab()
        layout.addWidget(self._tabs)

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

    def _build_basic_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        layout.addWidget(QLabel("标题 *"))
        self._title_edit = QLineEdit()
        self._title_edit.setPlaceholderText("输入任务标题...")
        layout.addWidget(self._title_edit)

        layout.addWidget(QLabel("描述"))
        self._desc_edit = QTextEdit()
        self._desc_edit.setPlaceholderText("输入任务描述（可选）...")
        self._desc_edit.setMaximumHeight(80)
        layout.addWidget(self._desc_edit)

        row1 = QHBoxLayout()
        row1.setSpacing(16)

        p_col = QVBoxLayout()
        p_col.addWidget(QLabel("优先级"))
        self._priority_combo = QComboBox()
        for p in TaskPriority:
            self._priority_combo.addItem(p.display_name, p.value)
        self._priority_combo.setCurrentIndex(1)
        p_col.addWidget(self._priority_combo)
        row1.addLayout(p_col)

        s_col = QVBoxLayout()
        s_col.addWidget(QLabel("状态"))
        self._status_combo = QComboBox()
        for s in TaskStatus:
            self._status_combo.addItem(s.display_name, s.value)
        s_col.addWidget(self._status_combo)
        row1.addLayout(s_col)

        layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(16)

        d_col = QVBoxLayout()
        d_col.addWidget(QLabel("截止日期"))
        date_row = QHBoxLayout()
        self._due_check = QCheckBox("设置")
        self._due_check.setChecked(False)
        self._due_check.toggled.connect(self._on_due_toggled)
        date_row.addWidget(self._due_check)
        self._due_edit = QDateEdit()
        self._due_edit.setCalendarPopup(True)
        self._due_edit.setDate(QDate.currentDate())
        self._due_edit.setEnabled(False)
        date_row.addWidget(self._due_edit)
        d_col.addLayout(date_row)
        row2.addLayout(d_col)

        proj_col = QVBoxLayout()
        proj_col.addWidget(QLabel("所属项目"))
        self._project_combo = QComboBox()
        self._project_combo.addItem("无", None)
        for proj in self.db.get_all_projects():
            self._project_combo.addItem(proj.name, proj.id)
        if self._default_project_id:
            idx = self._project_combo.findData(self._default_project_id)
            if idx >= 0:
                self._project_combo.setCurrentIndex(idx)
        proj_col.addWidget(self._project_combo)
        row2.addLayout(proj_col)

        layout.addLayout(row2)

        layout.addWidget(QLabel("标签"))
        self._build_tag_selector(layout)

        layout.addStretch()
        self._tabs.addTab(tab, "📝 基本信息")

    def _build_tag_selector(self, parent_layout):
        tag_frame = QFrame()
        tag_frame.setStyleSheet("border: 1px solid #45475a; border-radius: 8px; padding: 8px;")
        tag_layout = QVBoxLayout(tag_frame)
        tag_layout.setContentsMargins(8, 8, 8, 8)
        tag_layout.setSpacing(6)

        self._tag_checks: list[tuple[QCheckBox, int]] = []
        all_tags = self.db.get_all_tags()
        selected_ids = {t.id for t in self._task_tags}

        if all_tags:
            grid = QGridLayout()
            grid.setSpacing(6)
            for i, tag in enumerate(all_tags):
                cb = QCheckBox(tag.name)
                cb.setChecked(tag.id in selected_ids)
                cb.setStyleSheet(f"color: {tag.color}; font-weight: bold;")
                self._tag_checks.append((cb, tag.id))
                grid.addWidget(cb, i // 3, i % 3)
            tag_layout.addLayout(grid)

        new_tag_row = QHBoxLayout()
        self._new_tag_edit = QLineEdit()
        self._new_tag_edit.setPlaceholderText("新标签名称...")
        self._new_tag_edit.setMaximumWidth(160)
        new_tag_row.addWidget(self._new_tag_edit)

        self._new_tag_color = DEFAULT_TAG_COLORS[0]
        self._color_btn = QPushButton()
        self._color_btn.setFixedSize(28, 28)
        self._color_btn.setStyleSheet(
            f"background-color: {self._new_tag_color}; border-radius: 14px; border: none;"
        )
        self._color_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._color_btn.clicked.connect(self._pick_tag_color)
        new_tag_row.addWidget(self._color_btn)

        add_tag_btn = QPushButton("添加")
        add_tag_btn.clicked.connect(self._on_add_tag)
        new_tag_row.addWidget(add_tag_btn)
        new_tag_row.addStretch()
        tag_layout.addLayout(new_tag_row)

        parent_layout.addWidget(tag_frame)

    def _build_notes_tab(self):
        tab = QWidget()
        layout = QHBoxLayout(tab)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QWidget()
        sidebar.setFixedWidth(200)
        sidebar.setStyleSheet("border-right: 1px solid #45475a;")
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(8, 8, 8, 8)
        sidebar_layout.setSpacing(8)

        new_note_btn = QPushButton("+ 新建笔记")
        new_note_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        new_note_btn.clicked.connect(self._on_new_note)
        sidebar_layout.addWidget(new_note_btn)

        self._notes_list = QListWidget()
        self._notes_list.setStyleSheet("""
            QListWidget {
                border: none;
                background: transparent;
            }
            QListWidget::item {
                padding: 8px;
                border-radius: 4px;
                margin: 2px 0;
            }
            QListWidget::item:hover {
                background: #313244;
            }
            QListWidget::item:selected {
                background: #45475a;
            }
        """)
        self._notes_list.currentItemChanged.connect(self._on_note_selected)
        sidebar_layout.addWidget(self._notes_list)

        layout.addWidget(sidebar)

        editor_panel = QWidget()
        editor_layout = QVBoxLayout(editor_panel)
        editor_layout.setContentsMargins(16, 8, 16, 16)

        title_layout = QHBoxLayout()
        self._note_title_edit = QLineEdit()
        self._note_title_edit.setPlaceholderText("笔记标题...")
        self._note_title_edit.setStyleSheet("font-size: 16px; font-weight: bold; padding: 8px;")
        title_layout.addWidget(self._note_title_edit)

        self._del_note_btn = QPushButton("🗑️")
        self._del_note_btn.setFixedSize(36, 36)
        self._del_note_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._del_note_btn.clicked.connect(self._on_delete_note)
        self._del_note_btn.setEnabled(False)
        title_layout.addWidget(self._del_note_btn)
        editor_layout.addLayout(title_layout)

        self._md_editor = MarkdownEditor()
        editor_layout.addWidget(self._md_editor)

        save_note_btn = QPushButton("💾 保存笔记")
        save_note_btn.setObjectName("primaryBtn")
        save_note_btn.clicked.connect(self._on_save_note)
        save_note_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        editor_layout.addWidget(save_note_btn)

        layout.addWidget(editor_panel, 1)

        self._tabs.addTab(tab, "📒 笔记")
        self._load_notes()

    def _build_attachments_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)

        self._attachment_manager = AttachmentManager(self._task.id)
        layout.addWidget(self._attachment_manager)

        self._tabs.addTab(tab, "📎 附件")

    def _pick_tag_color(self):
        color = QColorDialog.getColor()
        if color.isValid():
            self._new_tag_color = color.name()
            self._color_btn.setStyleSheet(
                f"background-color: {self._new_tag_color}; border-radius: 14px; border: none;"
            )

    def _on_add_tag(self):
        name = self._new_tag_edit.text().strip()
        if not name:
            return
        tag = Tag(name=name, color=self._new_tag_color)
        tag_id = self.db.create_tag(tag)
        cb = QCheckBox(name)
        cb.setChecked(True)
        cb.setStyleSheet(f"color: {self._new_tag_color}; font-weight: bold;")
        self._tag_checks.append((cb, tag_id))
        self._new_tag_edit.clear()

    def _on_due_toggled(self, checked: bool):
        self._due_edit.setEnabled(checked)

    def _load_notes(self):
        self._notes_list.clear()
        if not self._task or not self._task.id:
            return

        notes = self.db.get_notes_by_task(self._task.id)
        for note in notes:
            item = QListWidgetItem(note.title or "无标题")
            item.setData(Qt.ItemDataRole.UserRole, note)
            self._notes_list.addItem(item)

    def _on_new_note(self):
        if not self._task or not self._task.id:
            QMessageBox.information(self, "提示", "请先保存任务后再添加笔记")
            return
        self._notes_list.clearSelection()
        self._current_note = None
        self._note_title_edit.clear()
        self._md_editor.set_content("")
        self._del_note_btn.setEnabled(False)

    def _on_note_selected(self, current, previous):
        if not current:
            return
        note = current.data(Qt.ItemDataRole.UserRole)
        self._current_note = note
        self._note_title_edit.setText(note.title)
        self._md_editor.set_content(note.content_md)
        self._del_note_btn.setEnabled(True)

    def _on_save_note(self):
        if not self._task or not self._task.id:
            QMessageBox.information(self, "提示", "请先保存任务后再添加笔记")
            return

        title = self._note_title_edit.text().strip()
        content = self._md_editor.get_content()

        if self._current_note:
            self._current_note.title = title
            self._current_note.content_md = content
            self.db.update_note(self._current_note)
        else:
            note = Note(
                task_id=self._task.id,
                title=title,
                content_md=content,
            )
            note_id = self.db.create_note(note)
            self._current_note = self.db.get_note(note_id)

        self._load_notes()
        QMessageBox.information(self, "成功", "笔记已保存")

    def _on_delete_note(self):
        if not self._current_note:
            return
        reply = QMessageBox.question(
            self, "确认删除", "确定要删除这条笔记吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_note(self._current_note.id)
            self._current_note = None
            self._note_title_edit.clear()
            self._md_editor.set_content("")
            self._del_note_btn.setEnabled(False)
            self._load_notes()

    def _populate(self, task: Task):
        self._title_edit.setText(task.title)
        self._desc_edit.setPlainText(task.description)

        idx = self._priority_combo.findData(task.priority)
        if idx >= 0:
            self._priority_combo.setCurrentIndex(idx)

        idx = self._status_combo.findData(task.status)
        if idx >= 0:
            self._status_combo.setCurrentIndex(idx)

        if task.due_date:
            self._due_check.setChecked(True)
            self._due_edit.setDate(QDate.fromString(task.due_date, "yyyy-MM-dd"))

        if task.project_id:
            idx = self._project_combo.findData(task.project_id)
            if idx >= 0:
                self._project_combo.setCurrentIndex(idx)

    def _on_save(self):
        title = self._title_edit.text().strip()
        if not title:
            QMessageBox.warning(self, "提示", "任务标题不能为空")
            return
        self.accept()

    def get_task_and_tags(self) -> tuple[Task, list[int]]:
        t = self._task if self._task else Task()
        t.title = self._title_edit.text().strip()
        t.description = self._desc_edit.toPlainText().strip()
        t.priority = self._priority_combo.currentData()
        t.status = self._status_combo.currentData()
        t.project_id = self._project_combo.currentData()

        if self._due_check.isChecked():
            t.due_date = self._due_edit.date().toString("yyyy-MM-dd")
        else:
            t.due_date = None

        tag_ids = [tag_id for cb, tag_id in self._tag_checks if cb.isChecked()]
        return t, tag_ids
