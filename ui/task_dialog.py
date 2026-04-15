from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QTextEdit, QComboBox, QDateEdit, QPushButton, QCheckBox,
    QMessageBox, QScrollArea, QWidget, QGridLayout, QFrame,
    QColorDialog, QTabWidget,
)
from PyQt6.QtCore import Qt, QDate

from database.db_manager import DatabaseManager
from database.models import Task, Tag, TimeRecord
from utils.constants import TaskPriority, TaskStatus, DEFAULT_TAG_COLORS, TimeRecordType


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
        self.setWindowTitle("编辑任务" if task and task.id else "新建任务")
        self.setMinimumSize(500, 560)
        self._build_ui()
        if task and task.id:
            self._populate(task)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        self._tab_widget = QTabWidget()

        basic_tab = QWidget()
        basic_layout = QVBoxLayout(basic_tab)
        basic_layout.setContentsMargins(0, 8, 0, 8)
        basic_layout.setSpacing(14)

        basic_layout.addWidget(QLabel("标题 *"))
        self._title_edit = QLineEdit()
        self._title_edit.setPlaceholderText("输入任务标题...")
        basic_layout.addWidget(self._title_edit)

        basic_layout.addWidget(QLabel("描述"))
        self._desc_edit = QTextEdit()
        self._desc_edit.setPlaceholderText("输入任务描述（可选）...")
        self._desc_edit.setMaximumHeight(80)
        basic_layout.addWidget(self._desc_edit)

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

        basic_layout.addLayout(row1)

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

        basic_layout.addLayout(row2)

        basic_layout.addWidget(QLabel("标签"))
        self._build_tag_selector(basic_layout)
        basic_layout.addStretch()

        self._tab_widget.addTab(basic_tab, "基本信息")

        if self._task and self._task.id:
            time_tab = QWidget()
            self._time_layout = QVBoxLayout(time_tab)
            self._time_layout.setContentsMargins(0, 8, 0, 8)
            self._time_layout.setSpacing(8)
            self._build_time_records_tab()
            self._tab_widget.addTab(time_tab, "时间记录")

        layout.addWidget(self._tab_widget)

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

    def _build_time_records_tab(self):
        total_seconds = self.db.get_task_total_focus_time(self._task.id)
        total_minutes = total_seconds // 60

        summary_frame = QFrame()
        summary_frame.setStyleSheet("background-color: #fab387; border-radius: 8px; padding: 12px;")
        summary_layout = QHBoxLayout(summary_frame)
        summary_layout.setContentsMargins(12, 12, 12, 12)

        summary_icon = QLabel("🍅")
        summary_icon.setStyleSheet("font-size: 24px;")
        summary_layout.addWidget(summary_icon)

        summary_text = QLabel(f"累计专注时长：<b>{total_minutes} 分钟</b>")
        summary_text.setStyleSheet("font-size: 14px; color: #1e1e2e; font-weight: bold;")
        summary_layout.addWidget(summary_text, 1)
        self._time_layout.addWidget(summary_frame)

        records_label = QLabel("计时记录")
        records_label.setStyleSheet("font-size: 14px; font-weight: bold; margin-top: 8px;")
        self._time_layout.addWidget(records_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(6)

        records = self.db.get_time_records_by_task(self._task.id)
        if not records:
            empty_label = QLabel("暂无计时记录，开始第一个番茄钟吧！🍅")
            empty_label.setObjectName("subtitleLabel")
            empty_label.setStyleSheet("padding: 16px; text-align: center;")
            container_layout.addWidget(empty_label)
        else:
            for record in records:
                row = self._make_time_record_row(record)
                container_layout.addWidget(row)

        container_layout.addStretch()
        scroll.setWidget(container)
        self._time_layout.addWidget(scroll)

    def _make_time_record_row(self, record: TimeRecord) -> QFrame:
        frame = QFrame()
        frame.setObjectName("taskCard")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(12, 8, 12, 8)

        type_icon = "🍅" if record.type == TimeRecordType.WORK.value else "☕"
        type_label = QLabel(type_icon)
        type_label.setStyleSheet("font-size: 16px;")
        layout.addWidget(type_label)

        minutes = record.duration // 60
        duration_label = QLabel(f"{minutes} 分钟")
        duration_label.setStyleSheet("font-size: 13px; font-weight: bold;")
        layout.addWidget(duration_label)

        layout.addStretch()

        start_str = record.start_time[:16].replace("T", " ") if record.start_time else ""
        time_label = QLabel(start_str)
        time_label.setObjectName("subtitleLabel")
        time_label.setStyleSheet("font-size: 11px;")
        layout.addWidget(time_label)

        return frame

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
