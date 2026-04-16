import json
from PyQt6.QtWidgets import (
    QWizard, QWizardPage, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QComboBox, QSpinBox, QCheckBox, QGroupBox,
    QFormLayout, QTextEdit
)
from PyQt6.QtCore import Qt

from database.models import Rule, TriggerType, ActionType, RecurrenceType
from database.db_manager import DatabaseManager


class RuleWizard(QWizard):
    def __init__(self, rule: Rule = None, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self.rule = rule or Rule()
        self._setup_pages()
        self.setWindowTitle("创建自动化规则" if not rule else "编辑自动化规则")
        self.setFixedSize(600, 500)

    def _setup_pages(self):
        self.addPage(BasicInfoPage(self.rule))
        self.addPage(TriggerPage(self.rule))
        self.addPage(ConditionPage(self.rule))
        self.addPage(ActionPage(self.rule))

    def accept(self):
        name = self.field("name")
        trigger_type = self.field("trigger_type")

        condition = {}
        if self.field("cond_priority"):
            condition["priority_ge"] = self.field("cond_priority_value")
        if self.field("cond_project"):
            condition["project_id"] = self.field("cond_project_id")
        if self.field("cond_title"):
            condition["title_contains"] = self.field("cond_title_text")
        if self.field("cond_status_from"):
            condition["status_changed_to"] = self.field("cond_status_value")

        action = {
            "type": self.field("action_type")
        }
        if self.field("action_type") == ActionType.SET_PRIORITY.value:
            action["priority"] = self.field("action_priority")
        elif self.field("action_type") == ActionType.ADD_TAG.value:
            action["tag_id"] = self.field("action_tag_id")
        elif self.field("action_type") == ActionType.MOVE_TO_PROJECT.value:
            action["project_id"] = self.field("action_project_id")
        elif self.field("action_type") == ActionType.SEND_NOTIFICATION.value:
            action["title"] = self.field("action_notif_title")
            action["message"] = self.field("action_notif_msg")

        self.rule.name = name
        self.rule.trigger_type = trigger_type
        self.rule.condition_json = json.dumps(condition)
        self.rule.action_json = json.dumps(action)
        self.rule.enabled = True

        if self.rule.id:
            self.db.update_rule(self.rule)
        else:
            self.db.create_rule(self.rule)

        super().accept()


class BasicInfoPage(QWizardPage):
    def __init__(self, rule: Rule):
        super().__init__()
        self.rule = rule
        self.setTitle("基本信息")
        self.setSubTitle("设置规则名称和基本描述")

        layout = QFormLayout(self)

        self.name_edit = QLineEdit(rule.name)
        layout.addRow("规则名称:", self.name_edit)

        self.registerField("name*", self.name_edit)


class TriggerPage(QWizardPage):
    def __init__(self, rule: Rule):
        super().__init__()
        self.rule = rule
        self.setTitle("选择触发条件")
        self.setSubTitle("选择何时触发此自动化规则")

        layout = QVBoxLayout(self)

        self.trigger_combo = QComboBox()
        for trigger in TriggerType:
            self.trigger_combo.addItem(trigger.display_name, trigger.value)

        if rule.trigger_type:
            idx = self.trigger_combo.findData(rule.trigger_type)
            if idx >= 0:
                self.trigger_combo.setCurrentIndex(idx)

        layout.addWidget(QLabel("触发时机:"))
        layout.addWidget(self.trigger_combo)

        desc_label = QLabel(
            "• 任务创建时：当新建任务时自动触发\n"
            "• 状态变更时：当任务状态改变时触发\n"
            "• 到达截止日期时：当任务到截止日期时触发\n"
            "• 定时触发：按照固定时间触发"
        )
        desc_label.setStyleSheet("color: #666; margin-top: 20px;")
        layout.addWidget(desc_label)
        layout.addStretch()

        self.registerField("trigger_type", self.trigger_combo, "currentData")


class ConditionPage(QWizardPage):
    def __init__(self, rule: Rule):
        super().__init__()
        self.rule = rule
        self.db = DatabaseManager()
        self.setTitle("设置过滤条件")
        self.setSubTitle("设置规则生效的条件（可选，不设置则全部匹配）")

        condition = {}
        if rule.condition_json:
            try:
                condition = json.loads(rule.condition_json)
            except:
                pass

        layout = QVBoxLayout(self)

        group = QGroupBox("条件设置")
        form = QFormLayout(group)

        self.priority_check = QCheckBox("优先级大于等于")
        self.priority_check.setChecked("priority_ge" in condition)
        self.priority_spin = QSpinBox()
        self.priority_spin.setRange(1, 4)
        self.priority_spin.setValue(condition.get("priority_ge", 2))
        row1 = QHBoxLayout()
        row1.addWidget(self.priority_check)
        row1.addWidget(self.priority_spin)
        form.addRow(row1)

        self.project_check = QCheckBox("属于指定项目")
        self.project_check.setChecked("project_id" in condition)
        self.project_combo = QComboBox()
        self.project_combo.addItem("选择项目", None)
        for p in self.db.get_all_projects():
            self.project_combo.addItem(p.name, p.id)
            if condition.get("project_id") == p.id:
                self.project_combo.setCurrentIndex(self.project_combo.count() - 1)
        row2 = QHBoxLayout()
        row2.addWidget(self.project_check)
        row2.addWidget(self.project_combo)
        form.addRow(row2)

        self.title_check = QCheckBox("标题包含文字")
        self.title_check.setChecked("title_contains" in condition)
        self.title_edit = QLineEdit(condition.get("title_contains", ""))
        row3 = QHBoxLayout()
        row3.addWidget(self.title_check)
        row3.addWidget(self.title_edit)
        form.addRow(row3)

        self.status_check = QCheckBox("状态变更为")
        self.status_check.setChecked("status_changed_to" in condition)
        self.status_combo = QComboBox()
        from utils.constants import TaskStatus
        for s in TaskStatus:
            self.status_combo.addItem(s.display_name, s.value)
            if condition.get("status_changed_to") == s.value:
                self.status_combo.setCurrentIndex(self.status_combo.count() - 1)
        row4 = QHBoxLayout()
        row4.addWidget(self.status_check)
        row4.addWidget(self.status_combo)
        form.addRow(row4)

        layout.addWidget(group)
        layout.addStretch()

        self.registerField("cond_priority", self.priority_check)
        self.registerField("cond_priority_value", self.priority_spin)
        self.registerField("cond_project", self.project_check)
        self.registerField("cond_project_id", self.project_combo, "currentData")
        self.registerField("cond_title", self.title_check)
        self.registerField("cond_title_text", self.title_edit)
        self.registerField("cond_status_from", self.status_check)
        self.registerField("cond_status_value", self.status_combo, "currentData")


class ActionPage(QWizardPage):
    def __init__(self, rule: Rule):
        super().__init__()
        self.rule = rule
        self.db = DatabaseManager()
        self.setTitle("设置执行动作")
        self.setSubTitle("选择规则触发时要执行的操作")

        action = {}
        if rule.action_json:
            try:
                action = json.loads(rule.action_json)
            except:
                pass

        layout = QVBoxLayout(self)

        self.action_combo = QComboBox()
        for act in ActionType:
            self.action_combo.addItem(act.display_name, act.value)
            if action.get("type") == act.value:
                self.action_combo.setCurrentIndex(self.action_combo.count() - 1)
        self.action_combo.currentIndexChanged.connect(self._on_action_changed)

        layout.addWidget(QLabel("执行动作:"))
        layout.addWidget(self.action_combo)

        self.settings_widget = QWidget()
        self.settings_layout = QVBoxLayout(self.settings_widget)
        self.settings_layout.setContentsMargins(0, 16, 0, 0)
        layout.addWidget(self.settings_widget)

        layout.addStretch()

        self.registerField("action_type", self.action_combo, "currentData")
        self._on_action_changed()

    def _on_action_changed(self):
        for i in reversed(range(self.settings_layout.count())):
            self.settings_layout.itemAt(i).widget().setParent(None)

        action_type = self.action_combo.currentData()

        if action_type == ActionType.SET_PRIORITY.value:
            self._add_priority_settings()
        elif action_type == ActionType.ADD_TAG.value:
            self._add_tag_settings()
        elif action_type == ActionType.MOVE_TO_PROJECT.value:
            self._add_project_settings()
        elif action_type == ActionType.SEND_NOTIFICATION.value:
            self._add_notif_settings()

    def _add_priority_settings(self):
        form = QFormLayout()
        spin = QSpinBox()
        spin.setRange(1, 4)
        spin.setValue(2)
        form.addRow("设置优先级:", spin)
        self.settings_layout.addLayout(form)
        self.registerField("action_priority", spin)

    def _add_tag_settings(self):
        form = QFormLayout()
        combo = QComboBox()
        combo.addItem("选择标签", None)
        tags = self.db.get_all_tags()
        for t in tags:
            combo.addItem(t.name, t.id)
        form.addRow("添加标签:", combo)
        self.settings_layout.addLayout(form)
        self.registerField("action_tag_id", combo, "currentData")

    def _add_project_settings(self):
        form = QFormLayout()
        combo = QComboBox()
        combo.addItem("选择项目", None)
        for p in self.db.get_all_projects():
            combo.addItem(p.name, p.id)
        form.addRow("移动到项目:", combo)
        self.settings_layout.addLayout(form)
        self.registerField("action_project_id", combo, "currentData")

    def _add_notif_settings(self):
        form = QFormLayout()
        title_edit = QLineEdit("自动化规则通知")
        msg_edit = QTextEdit("任务满足了自动化规则条件")
        form.addRow("通知标题:", title_edit)
        form.addRow("通知内容:", msg_edit)
        self.settings_layout.addLayout(form)
        self.registerField("action_notif_title", title_edit)
        self.registerField("action_notif_msg", msg_edit, "plainText")
