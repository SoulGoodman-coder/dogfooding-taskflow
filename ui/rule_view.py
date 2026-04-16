import json
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QDialog, QComboBox, QLineEdit, QTextEdit, QMessageBox,
    QGroupBox, QFormLayout, QScrollArea, QFrame, QCheckBox,
    QSpinBox, QListWidget, QListWidgetItem, QSplitter
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QIcon

from database.db_manager import DatabaseManager
from database.models import Rule
from services.rule_engine import TriggerType, ActionType


class RuleDialog(QDialog):
    def __init__(self, rule: Rule = None, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self._rule = rule
        self._conditions = {}
        self._actions = []

        self.setWindowTitle("编辑规则" if rule else "创建规则")
        self.setMinimumSize(600, 500)
        self._build_ui()
        if rule:
            self._populate(rule)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("规则名称:"))
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("输入规则名称...")
        name_row.addWidget(self._name_edit)
        layout.addLayout(name_row)

        trigger_group = QGroupBox("触发条件")
        trigger_layout = QFormLayout(trigger_group)

        self._trigger_combo = QComboBox()
        self._trigger_combo.addItem("任务创建时", TriggerType.TASK_CREATED)
        self._trigger_combo.addItem("状态变更时", TriggerType.TASK_STATUS_CHANGED)
        self._trigger_combo.addItem("到达截止日期时", TriggerType.TASK_DUE_DATE_REACHED)
        self._trigger_combo.addItem("定时触发", TriggerType.SCHEDULED)
        self._trigger_combo.currentIndexChanged.connect(self._on_trigger_changed)
        trigger_layout.addRow("触发类型:", self._trigger_combo)

        self._condition_widget = QWidget()
        self._condition_layout = QVBoxLayout(self._condition_widget)
        self._condition_layout.setContentsMargins(0, 0, 0, 0)
        trigger_layout.addRow("条件:", self._condition_widget)

        layout.addWidget(trigger_group)

        action_group = QGroupBox("执行动作")
        action_layout = QVBoxLayout(action_group)

        self._action_list = QListWidget()
        self._action_list.setMaximumHeight(150)
        action_layout.addWidget(self._action_list)

        action_btn_row = QHBoxLayout()
        add_action_btn = QPushButton("添加动作")
        add_action_btn.clicked.connect(self._add_action)
        remove_action_btn = QPushButton("删除动作")
        remove_action_btn.clicked.connect(self._remove_action)
        action_btn_row.addWidget(add_action_btn)
        action_btn_row.addWidget(remove_action_btn)
        action_btn_row.addStretch()
        action_layout.addLayout(action_btn_row)

        layout.addWidget(action_group)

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

        self._on_trigger_changed(0)

    def _on_trigger_changed(self, index):
        while self._condition_layout.count():
            item = self._condition_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        trigger_type = self._trigger_combo.currentData()

        if trigger_type == TriggerType.TASK_STATUS_CHANGED:
            self._build_status_condition()
        elif trigger_type == TriggerType.TASK_DUE_DATE_REACHED:
            self._build_due_date_condition()
        else:
            label = QLabel("无额外条件配置")
            label.setStyleSheet("color: #888;")
            self._condition_layout.addWidget(label)

    def _build_status_condition(self):
        from utils.constants import TaskStatus

        form = QFormLayout()

        self._status_from_combo = QComboBox()
        self._status_from_combo.addItem("任意", None)
        for s in TaskStatus:
            self._status_from_combo.addItem(s.display_name, s.value)
        form.addRow("从状态:", self._status_from_combo)

        self._status_to_combo = QComboBox()
        self._status_to_combo.addItem("任意", None)
        for s in TaskStatus:
            self._status_to_combo.addItem(s.display_name, s.value)
        form.addRow("到状态:", self._status_to_combo)

        self._condition_layout.addLayout(form)

    def _build_due_date_condition(self):
        form = QFormLayout()

        self._days_before_spin = QSpinBox()
        self._days_before_spin.setRange(0, 30)
        self._days_before_spin.setValue(1)
        form.addRow("提前天数:", self._days_before_spin)

        self._condition_layout.addLayout(form)

    def _add_action(self):
        dialog = ActionConfigDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            action = dialog.get_action()
            if action:
                self._actions.append(action)
                self._update_action_list()

    def _remove_action(self):
        row = self._action_list.currentRow()
        if row >= 0 and row < len(self._actions):
            self._actions.pop(row)
            self._update_action_list()

    def _update_action_list(self):
        self._action_list.clear()
        action_names = {
            ActionType.SET_PRIORITY: "设置优先级",
            ActionType.ADD_TAG: "添加标签",
            ActionType.MOVE_TO_PROJECT: "移动到项目",
            ActionType.SEND_NOTIFICATION: "发送通知",
            ActionType.SET_STATUS: "设置状态",
        }
        for action in self._actions:
            name = action_names.get(action.get("type"), action.get("type"))
            self._action_list.addItem(name)

    def _populate(self, rule: Rule):
        self._name_edit.setText(rule.name)

        idx = self._trigger_combo.findData(rule.trigger_type)
        if idx >= 0:
            self._trigger_combo.setCurrentIndex(idx)

        try:
            self._conditions = json.loads(rule.condition_json)
            self._actions = json.loads(rule.action_json)
        except:
            pass

        self._update_action_list()

    def _on_save(self):
        name = self._name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "请输入规则名称")
            return

        if not self._actions:
            QMessageBox.warning(self, "提示", "请至少添加一个动作")
            return

        trigger_type = self._trigger_combo.currentData()
        conditions = self._build_conditions()

        rule = Rule(
            id=self._rule.id if self._rule else None,
            name=name,
            trigger_type=trigger_type,
            condition_json=json.dumps(conditions),
            action_json=json.dumps(self._actions),
            enabled=self._rule.enabled if self._rule else 1
        )

        if self._rule:
            self.db.update_rule(rule)
        else:
            self.db.create_rule(rule)

        self.accept()

    def _build_conditions(self) -> dict:
        trigger_type = self._trigger_combo.currentData()
        conditions = {}

        if trigger_type == TriggerType.TASK_STATUS_CHANGED:
            from_status = self._status_from_combo.currentData()
            to_status = self._status_to_combo.currentData()
            if from_status:
                conditions["from_status"] = from_status
            if to_status:
                conditions["to_status"] = to_status
        elif trigger_type == TriggerType.TASK_DUE_DATE_REACHED:
            conditions["days_before"] = self._days_before_spin.value()

        return conditions


class ActionConfigDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self.setWindowTitle("配置动作")
        self.setMinimumSize(400, 300)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        form = QFormLayout()

        self._type_combo = QComboBox()
        self._type_combo.addItem("设置优先级", ActionType.SET_PRIORITY)
        self._type_combo.addItem("设置状态", ActionType.SET_STATUS)
        self._type_combo.addItem("添加标签", ActionType.ADD_TAG)
        self._type_combo.addItem("移动到项目", ActionType.MOVE_TO_PROJECT)
        self._type_combo.addItem("发送通知", ActionType.SEND_NOTIFICATION)
        self._type_combo.currentIndexChanged.connect(self._on_type_changed)
        form.addRow("动作类型:", self._type_combo)

        self._params_widget = QWidget()
        self._params_layout = QVBoxLayout(self._params_widget)
        self._params_layout.setContentsMargins(0, 0, 0, 0)
        form.addRow("参数:", self._params_widget)

        layout.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)
        ok_btn = QPushButton("确定")
        ok_btn.setObjectName("primaryBtn")
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)
        layout.addLayout(btn_row)

        self._on_type_changed(0)

    def _on_type_changed(self, index):
        while self._params_layout.count():
            item = self._params_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        action_type = self._type_combo.currentData()

        if action_type == ActionType.SET_PRIORITY:
            from utils.constants import TaskPriority
            form = QFormLayout()
            self._priority_combo = QComboBox()
            for p in TaskPriority:
                self._priority_combo.addItem(p.display_name, p.value)
            form.addRow("优先级:", self._priority_combo)
            self._params_layout.addLayout(form)

        elif action_type == ActionType.SET_STATUS:
            from utils.constants import TaskStatus
            form = QFormLayout()
            self._status_combo = QComboBox()
            for s in TaskStatus:
                self._status_combo.addItem(s.display_name, s.value)
            form.addRow("状态:", self._status_combo)
            self._params_layout.addLayout(form)

        elif action_type == ActionType.ADD_TAG:
            form = QFormLayout()
            self._tag_name_edit = QLineEdit()
            self._tag_name_edit.setPlaceholderText("标签名称")
            form.addRow("标签名:", self._tag_name_edit)

            from utils.constants import DEFAULT_TAG_COLORS
            self._tag_color_combo = QComboBox()
            for color in DEFAULT_TAG_COLORS[:5]:
                self._tag_color_combo.addItem(color, color)
            form.addRow("颜色:", self._tag_color_combo)
            self._params_layout.addLayout(form)

        elif action_type == ActionType.MOVE_TO_PROJECT:
            form = QFormLayout()
            self._project_combo = QComboBox()
            for proj in self.db.get_all_projects():
                self._project_combo.addItem(proj.name, proj.id)
            form.addRow("项目:", self._project_combo)
            self._params_layout.addLayout(form)

        elif action_type == ActionType.SEND_NOTIFICATION:
            form = QFormLayout()
            self._notif_title_edit = QLineEdit()
            self._notif_title_edit.setPlaceholderText("通知标题")
            self._notif_title_edit.setText("规则通知")
            form.addRow("标题:", self._notif_title_edit)

            self._notif_msg_edit = QTextEdit()
            self._notif_msg_edit.setPlaceholderText("通知内容 (可用 {task.title} 引用任务属性)")
            self._notif_msg_edit.setMaximumHeight(80)
            form.addRow("内容:", self._notif_msg_edit)
            self._params_layout.addLayout(form)

    def get_action(self) -> dict:
        action_type = self._type_combo.currentData()
        params = {}

        if action_type == ActionType.SET_PRIORITY:
            params["priority"] = self._priority_combo.currentData()
        elif action_type == ActionType.SET_STATUS:
            params["status"] = self._status_combo.currentData()
        elif action_type == ActionType.ADD_TAG:
            params["tag_name"] = self._tag_name_edit.text().strip()
            params["tag_color"] = self._tag_color_combo.currentData()
        elif action_type == ActionType.MOVE_TO_PROJECT:
            params["project_id"] = self._project_combo.currentData()
        elif action_type == ActionType.SEND_NOTIFICATION:
            params["title"] = self._notif_title_edit.text().strip()
            params["message"] = self._notif_msg_edit.toPlainText().strip()

        return {"type": action_type, "params": params}


class RuleView(QWidget):
    rule_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.db = DatabaseManager()
        self._build_ui()
        self._load_rules()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        header = QHBoxLayout()
        title = QLabel("自动化规则")
        title.setStyleSheet("font-size: 20px; font-weight: bold;")
        header.addWidget(title)
        header.addStretch()

        add_btn = QPushButton("新建规则")
        add_btn.setObjectName("primaryBtn")
        add_btn.clicked.connect(self._create_rule)
        header.addWidget(add_btn)

        layout.addLayout(header)

        self._table = QTableWidget()
        self._table.setColumnCount(4)
        self._table.setHorizontalHeaderLabels(["规则名称", "触发类型", "启用", "操作"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self._table)

    def _load_rules(self):
        rules = self.db.get_all_rules()
        self._table.setRowCount(len(rules))

        trigger_names = {
            TriggerType.TASK_CREATED: "任务创建时",
            TriggerType.TASK_STATUS_CHANGED: "状态变更时",
            TriggerType.TASK_DUE_DATE_REACHED: "到达截止日期时",
            TriggerType.SCHEDULED: "定时触发",
        }

        for row, rule in enumerate(rules):
            self._table.setItem(row, 0, QTableWidgetItem(rule.name))
            self._table.setItem(row, 1, QTableWidgetItem(trigger_names.get(rule.trigger_type, rule.trigger_type)))

            switch = QCheckBox()
            switch.setChecked(rule.enabled == 1)
            switch.toggled.connect(lambda checked, rid=rule.id: self._toggle_rule(rid, checked))
            self._table.setCellWidget(row, 2, switch)

            btn_widget = QWidget()
            btn_layout = QHBoxLayout(btn_widget)
            btn_layout.setContentsMargins(4, 4, 4, 4)

            edit_btn = QPushButton("编辑")
            edit_btn.clicked.connect(lambda checked, r=rule: self._edit_rule(r))
            btn_layout.addWidget(edit_btn)

            del_btn = QPushButton("删除")
            del_btn.clicked.connect(lambda checked, rid=rule.id: self._delete_rule(rid))
            btn_layout.addWidget(del_btn)

            self._table.setCellWidget(row, 3, btn_widget)

    def _create_rule(self):
        dialog = RuleDialog(parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._load_rules()
            self.rule_changed.emit()

    def _edit_rule(self, rule: Rule):
        dialog = RuleDialog(rule=rule, parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._load_rules()
            self.rule_changed.emit()

    def _delete_rule(self, rule_id: int):
        reply = QMessageBox.question(
            self, "确认删除", "确定要删除此规则吗?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_rule(rule_id)
            self._load_rules()
            self.rule_changed.emit()

    def _toggle_rule(self, rule_id: int, enabled: bool):
        self.db.toggle_rule(rule_id, 1 if enabled else 0)
        self.rule_changed.emit()

    def refresh(self):
        self._load_rules()
