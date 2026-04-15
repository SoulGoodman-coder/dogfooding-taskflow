from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QTextEdit, QComboBox, QDateEdit, QPushButton, QCheckBox,
    QMessageBox, QScrollArea, QWidget, QGridLayout, QFrame,
    QColorDialog, QTabWidget, QTableWidget, QTableWidgetItem,
    QHeaderView,
)
from PyQt6.QtCore import Qt, QDate

from database.db_manager import DatabaseManager
from database.models import Task, Tag, TimeRecord
from utils.constants import TaskPriority, TaskStatus, DEFAULT_TAG_COLORS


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
        self.setMinimumSize(550, 620)
        self._build_ui()
        if task and task.id:
            self._populate(task)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        self._tab_widget = QTabWidget()
        layout.addWidget(self._tab_widget)

        details_tab = QWidget()
        details_layout = QVBoxLayout(details_tab)
        details_layout.setContentsMargins(0, 0, 0, 0)
        details_layout.setSpacing(14)

        details_layout.addWidget(QLabel("标题 *"))
        self._title_edit = QLineEdit()
        self._title_edit.setPlaceholderText("输入任务标题...")
        details_layout.addWidget(self._title_edit)

        details_layout.addWidget(QLabel("描述"))
        self._desc_edit = QTextEdit()
        self._desc_edit.setPlaceholderText("输入任务描述（可选）...")
        self._desc_edit.setMaximumHeight(80)
        details_layout.addWidget(self._desc_edit)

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

        details_layout.addLayout(row1)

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

        details_layout.addLayout(row2)

        details_layout.addWidget(QLabel("标签"))
        self._build_tag_selector(details_layout)

        details_layout.addStretch()
        self._tab_widget.addTab(details_tab, "任务详情")

        time_tab = QWidget()
        time_layout = QVBoxLayout(time_tab)
        time_layout.setContentsMargins(0, 0, 0, 0)
        time_layout.setSpacing(8)

        self._time_table = QTableWidget()
        self._time_table.setColumnCount(5)
        self._time_table.setHorizontalHeaderLabels(["开始时间", "结束时间", "时长", "类型", "操作"])
        self._time_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._time_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._time_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._time_table.setAlternatingRowColors(True)
        time_layout.addWidget(self._time_table)

        self._total_time_label = QLabel("总专注时长: 0 分钟")
        self._total_time_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #cba6f7;")
        time_layout.addWidget(self._total_time_label)

        self._tab_widget.addTab(time_tab, "时间记录")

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

        if task.id:
            self._load_time_records(task.id)

    def _load_time_records(self, task_id: int):
        records = self.db.get_time_records_by_task(task_id)
        self._time_table.setRowCount(len(records))
        total_seconds = 0

        for row, record in enumerate(records):
            start_str = record.start_time[:16].replace("T", " ") if record.start_time else ""
            end_str = record.end_time[:16].replace("T", " ") if record.end_time else ""

            minutes = record.duration // 60
            seconds = record.duration % 60
            duration_str = f"{minutes}分{seconds}秒"

            type_map = {"POMODORO": "番茄钟", "BREAK": "休息", "ABANDONED": "已放弃"}
            type_str = type_map.get(record.type, record.type)

            self._time_table.setItem(row, 0, QTableWidgetItem(start_str))
            self._time_table.setItem(row, 1, QTableWidgetItem(end_str))
            self._time_table.setItem(row, 2, QTableWidgetItem(duration_str))
            self._time_table.setItem(row, 3, QTableWidgetItem(type_str))

            delete_btn = QPushButton("删除")
            delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            delete_btn.clicked.connect(lambda checked, rid=record.id: self._on_delete_record(rid))
            self._time_table.setCellWidget(row, 4, delete_btn)

            if record.type == "POMODORO":
                total_seconds += record.duration

        total_minutes = total_seconds // 60
        if total_minutes >= 60:
            hours = total_minutes // 60
            mins = total_minutes % 60
            self._total_time_label.setText(f"总专注时长: {hours}小时{mins}分钟")
        else:
            self._total_time_label.setText(f"总专注时长: {total_minutes}分钟")

    def _on_delete_record(self, record_id: int):
        reply = QMessageBox.question(
            self, "确认删除",
            "确定删除这条时间记录？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_time_record(record_id)
            if self._task and self._task.id:
                self._load_time_records(self._task.id)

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
