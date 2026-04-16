from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QTextEdit, QComboBox, QDateEdit, QPushButton, QCheckBox,
    QMessageBox, QScrollArea, QWidget, QGridLayout, QFrame,
    QColorDialog, QGroupBox, QSpinBox,
)
from PyQt6.QtCore import Qt, QDate

from database.db_manager import DatabaseManager
from database.models import Task, Tag
from utils.constants import TaskPriority, TaskStatus, DEFAULT_TAG_COLORS
from services.recurring_manager import RecurringType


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
        self._recurring_id = task.recurring_id if task and task.recurring_id else None
        self.setWindowTitle("编辑任务" if task and task.id else "新建任务")
        self.setMinimumSize(500, 680)
        self._build_ui()
        if task and task.id:
            self._populate(task)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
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

        # Recurring section
        recurring_group = QGroupBox("重复")
        recurring_layout = QVBoxLayout(recurring_group)

        recurring_row = QHBoxLayout()
        self._recurring_check = QCheckBox("启用重复")
        self._recurring_check.toggled.connect(self._on_recurring_toggled)
        recurring_row.addWidget(self._recurring_check)
        recurring_row.addStretch()
        recurring_layout.addLayout(recurring_row)

        type_row = QHBoxLayout()
        type_row.setSpacing(12)

        type_col = QVBoxLayout()
        type_col.addWidget(QLabel("重复类型"))
        self._recurring_type_combo = QComboBox()
        self._recurring_type_combo.addItem("不重复", RecurringType.NONE)
        self._recurring_type_combo.addItem("每天", RecurringType.DAILY)
        self._recurring_type_combo.addItem("每周", RecurringType.WEEKLY)
        self._recurring_type_combo.addItem("每月", RecurringType.MONTHLY)
        self._recurring_type_combo.addItem("自定义", RecurringType.CUSTOM)
        self._recurring_type_combo.currentIndexChanged.connect(self._on_recurring_type_changed)
        type_col.addWidget(self._recurring_type_combo)
        type_row.addLayout(type_col)

        self._recurring_config_widget = QWidget()
        self._recurring_config_layout = QVBoxLayout(self._recurring_config_widget)
        self._recurring_config_layout.setContentsMargins(0, 0, 0, 0)
        type_row.addWidget(self._recurring_config_widget)

        recurring_layout.addLayout(type_row)
        layout.addWidget(recurring_group)
        self._recurring_group = recurring_group
        self._on_recurring_toggled(False)

        # Tags
        layout.addWidget(QLabel("标签"))
        self._build_tag_selector(layout)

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

    def _on_recurring_toggled(self, checked: bool):
        self._recurring_type_combo.setEnabled(checked)
        self._recurring_config_widget.setEnabled(checked)

    def _on_recurring_type_changed(self, index):
        while self._recurring_config_layout.count():
            item = self._recurring_config_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        recurring_type = self._recurring_type_combo.currentData()

        if recurring_type == RecurringType.DAILY:
            row = QHBoxLayout()
            row.addWidget(QLabel("每"))
            self._daily_interval_spin = QSpinBox()
            self._daily_interval_spin.setRange(1, 365)
            self._daily_interval_spin.setValue(1)
            row.addWidget(self._daily_interval_spin)
            row.addWidget(QLabel("天"))
            row.addStretch()
            self._recurring_config_layout.addLayout(row)

        elif recurring_type == RecurringType.WEEKLY:
            row = QHBoxLayout()
            row.addWidget(QLabel("每周"))
            self._weekday_checks = []
            weekdays = ["一", "二", "三", "四", "五", "六", "日"]
            for i, day in enumerate(weekdays):
                cb = QCheckBox(day)
                cb.setToolTip(f"周{day}")
                self._weekday_checks.append(cb)
                row.addWidget(cb)
            row.addStretch()
            self._recurring_config_layout.addLayout(row)

        elif recurring_type == RecurringType.MONTHLY:
            row = QHBoxLayout()
            row.addWidget(QLabel("每月第"))
            self._month_day_spin = QSpinBox()
            self._month_day_spin.setRange(1, 31)
            self._month_day_spin.setValue(1)
            row.addWidget(self._month_day_spin)
            row.addWidget(QLabel("天"))
            row.addStretch()
            self._recurring_config_layout.addLayout(row)

        elif recurring_type == RecurringType.CUSTOM:
            row = QHBoxLayout()
            row.addWidget(QLabel("Cron 表达式:"))
            self._cron_edit = QLineEdit()
            self._cron_edit.setPlaceholderText("0 9 * * *")
            self._cron_edit.setText("0 9 * * *")
            row.addWidget(self._cron_edit)
            self._recurring_config_layout.addLayout(row)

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

        if self._recurring_check.isChecked() and self._recurring_type_combo.currentData() != RecurringType.NONE:
            recurring_config = self._build_recurring_config()
            recurring_type = self._recurring_type_combo.currentData()

            from services.recurring_manager import RecurringTaskManager
            from datetime import date

            recurring_mgr = RecurringTaskManager(self.db)
            start_date = None
            if t.due_date:
                start_date = date.fromisoformat(t.due_date)
            else:
                start_date = date.today()

            recurring_id = recurring_mgr.create_recurring_task(
                title=t.title,
                description=t.description,
                priority=t.priority,
                project_id=t.project_id,
                recurring_type=recurring_type,
                recurring_config=recurring_config,
                start_date=start_date
            )
            t.recurring_id = recurring_id

        return t, tag_ids

    def _build_recurring_config(self) -> dict:
        recurring_type = self._recurring_type_combo.currentData()
        config = {}

        if recurring_type == RecurringType.DAILY:
            if hasattr(self, "_daily_interval_spin"):
                config["days"] = self._daily_interval_spin.value()

        elif recurring_type == RecurringType.WEEKLY:
            if hasattr(self, "_weekday_checks"):
                weekdays = []
                for i, cb in enumerate(self._weekday_checks):
                    if cb.isChecked():
                        weekdays.append(i)
                config["weekdays"] = weekdays if weekdays else [0]

        elif recurring_type == RecurringType.MONTHLY:
            if hasattr(self, "_month_day_spin"):
                config["day"] = self._month_day_spin.value()

        elif recurring_type == RecurringType.CUSTOM:
            if hasattr(self, "_cron_edit"):
                config["cron"] = self._cron_edit.text().strip()

        return config
