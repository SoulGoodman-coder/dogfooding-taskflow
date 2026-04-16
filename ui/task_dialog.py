from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QTextEdit, QComboBox, QDateEdit, QPushButton, QCheckBox,
    QMessageBox, QScrollArea, QWidget, QGridLayout, QFrame,
    QColorDialog, QTabWidget,
)
from PyQt6.QtCore import Qt, QDate

from database.db_manager import DatabaseManager
from database.models import Task, Tag, Note
from utils.constants import TaskPriority, TaskStatus, DEFAULT_TAG_COLORS
from widgets.markdown_editor import MarkdownEditor
from widgets.attachment_widget import AttachmentWidget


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
        self._note = None
        self.setWindowTitle("编辑任务" if task and task.id else "新建任务")
        self.setMinimumSize(600, 650)
        self._build_ui()
        if task and task.id:
            self._populate(task)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        # Tab 控件
        self._tab_widget = QTabWidget()
        
        # ===== 基本信息 Tab =====
        self._basic_tab = QWidget()
        self._build_basic_tab()
        self._tab_widget.addTab(self._basic_tab, "📋 基本信息")
        
        # ===== 笔记 Tab =====
        self._note_tab = QWidget()
        self._build_note_tab()
        self._tab_widget.addTab(self._note_tab, "📝 笔记")
        
        # ===== 附件 Tab =====
        self._attachment_tab = QWidget()
        self._build_attachment_tab()
        self._tab_widget.addTab(self._attachment_tab, "📎 附件")
        
        layout.addWidget(self._tab_widget)

        # Buttons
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
        layout = QVBoxLayout(self._basic_tab)
        layout.setContentsMargins(0, 16, 0, 0)
        layout.setSpacing(14)

        # Title
        layout.addWidget(QLabel("标题 *"))
        self._title_edit = QLineEdit()
        self._title_edit.setPlaceholderText("输入任务标题...")
        layout.addWidget(self._title_edit)

        # Description
        layout.addWidget(QLabel("描述"))
        self._desc_edit = QTextEdit()
        self._desc_edit.setPlaceholderText("输入任务描述（可选）...")
        self._desc_edit.setMaximumHeight(80)
        layout.addWidget(self._desc_edit)

        # Priority + Status row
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

        # Due date + Project row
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

        # Tags
        layout.addWidget(QLabel("标签"))
        self._build_tag_selector(layout)
        
        layout.addStretch()

    def _build_note_tab(self):
        layout = QVBoxLayout(self._note_tab)
        layout.setContentsMargins(0, 16, 0, 0)
        layout.setSpacing(8)
        
        # 笔记工具栏
        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("任务笔记:"))
        toolbar.addStretch()
        
        self._note_save_btn = QPushButton("💾 保存笔记")
        self._note_save_btn.clicked.connect(self._on_save_note)
        self._note_save_btn.setEnabled(False)
        toolbar.addWidget(self._note_save_btn)
        
        layout.addLayout(toolbar)
        
        # Markdown 编辑器
        self._note_editor = MarkdownEditor()
        self._note_editor.content_changed.connect(self._on_note_changed)
        self._note_editor.setEnabled(False)
        layout.addWidget(self._note_editor)
        
        # 状态提示
        self._note_status = QLabel("保存任务后可编辑笔记")
        self._note_status.setStyleSheet("color: #888; font-size: 12px;")
        layout.addWidget(self._note_status)

    def _build_attachment_tab(self):
        layout = QVBoxLayout(self._attachment_tab)
        layout.setContentsMargins(0, 16, 0, 0)
        
        self._attachment_widget = AttachmentWidget(task_id=self._task.id if self._task else None)
        layout.addWidget(self._attachment_widget)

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

    def _on_note_changed(self, content: str):
        """笔记内容改变"""
        self._note_save_btn.setEnabled(True)

    def _on_save_note(self):
        """保存笔记"""
        if not self._task or not self._task.id:
            QMessageBox.warning(self, "提示", "请先保存任务")
            return
        
        content = self._note_editor.get_content()
        
        if self._note and self._note.id:
            # 更新现有笔记
            self._note.content_md = content
            self.db.update_note(self._note)
        else:
            # 创建新笔记
            self._note = Note(task_id=self._task.id, content_md=content)
            note_id = self.db.create_note(self._note)
            self._note.id = note_id
        
        self._note_save_btn.setEnabled(False)
        self._note_status.setText("笔记已保存")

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
        
        # 加载笔记
        self._note = self.db.get_note_by_task(task.id)
        if self._note:
            self._note_editor.set_content(self._note.content_md or "")
        else:
            self._note_editor.set_content("")
        self._note_editor.setEnabled(True)
        self._note_save_btn.setEnabled(False)
        self._note_status.setText("已加载笔记")
        
        # 更新附件组件的任务 ID
        self._attachment_widget.set_task_id(task.id)

    def _on_save(self):
        title = self._title_edit.text().strip()
        if not title:
            QMessageBox.warning(self, "提示", "任务标题不能为空")
            return
        
        # 先保存笔记（如果有）
        if self._task and self._task.id and self._note_editor.get_content():
            self._on_save_note()
        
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
    
    def get_note_content(self) -> str:
        """获取笔记内容"""
        return self._note_editor.get_content()
