"""
规则管理对话框
支持: 列表展示、启用/禁用开关、创建/编辑向导式对话框
"""
import json
from typing import Optional

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QListWidget, QListWidgetItem, QComboBox, QCheckBox, QSpinBox,
    QStackedWidget, QWidget, QFormLayout, QGroupBox, QTextEdit,
    QMessageBox, QDialogButtonBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QSplitter, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from database.db_manager import DatabaseManager
from database.models import Rule
from utils.rule_engine import (
    TriggerType, ActionType, RuleConditionBuilder, RuleActionBuilder,
    RULE_TEMPLATES, create_rule_from_template
)
from utils.constants import TaskPriority, TaskStatus


class RuleWizardDialog(QDialog):
    """规则创建/编辑向导对话框"""
    
    rule_saved = pyqtSignal()
    
    def __init__(self, db: DatabaseManager, rule: Optional[Rule] = None, parent=None):
        super().__init__(parent)
        self.db = db
        self.rule = rule
        self.setWindowTitle("编辑规则" if rule else "创建规则")
        self.setMinimumSize(600, 500)
        self._build_ui()
        
        if rule:
            self._load_rule_data()
    
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        
        # 规则名称
        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("规则名称:"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("输入规则名称...")
        name_layout.addWidget(self.name_input)
        layout.addLayout(name_layout)
        
        # 模板选择（仅创建时显示）
        if not self.rule:
            template_layout = QHBoxLayout()
            template_layout.addWidget(QLabel("使用模板:"))
            self.template_combo = QComboBox()
            self.template_combo.addItem("不使用模板", None)
            for key, template in RULE_TEMPLATES.items():
                self.template_combo.addItem(template["name"], key)
            self.template_combo.currentIndexChanged.connect(self._on_template_changed)
            template_layout.addWidget(self.template_combo)
            layout.addLayout(template_layout)
        
        # 触发条件
        trigger_group = QGroupBox("触发条件")
        trigger_layout = QFormLayout(trigger_group)
        
        self.trigger_combo = QComboBox()
        self.trigger_combo.addItem("任务创建时", TriggerType.TASK_CREATED.value)
        self.trigger_combo.addItem("状态变更时", TriggerType.STATUS_CHANGED.value)
        self.trigger_combo.addItem("截止日期临近", TriggerType.DUE_DATE_APPROACHING.value)
        self.trigger_combo.addItem("定时触发", TriggerType.SCHEDULED.value)
        self.trigger_combo.currentIndexChanged.connect(self._on_trigger_changed)
        trigger_layout.addRow("触发类型:", self.trigger_combo)
        
        # 条件堆叠区域
        self.condition_stack = QStackedWidget()
        
        # 通用条件
        self.general_condition_widget = QWidget()
        general_cond_layout = QFormLayout(self.general_condition_widget)
        
        self.cond_project_combo = QComboBox()
        self.cond_project_combo.addItem("任意项目", None)
        for project in self.db.get_all_projects():
            self.cond_project_combo.addItem(project.name, project.id)
        general_cond_layout.addRow("项目:", self.cond_project_combo)
        
        self.cond_priority_combo = QComboBox()
        self.cond_priority_combo.addItem("任意优先级", None)
        for p in TaskPriority:
            self.cond_priority_combo.addItem(p.display_name, p.value)
        general_cond_layout.addRow("优先级:", self.cond_priority_combo)
        
        self.cond_title_input = QLineEdit()
        self.cond_title_input.setPlaceholderText("标题包含关键词...")
        general_cond_layout.addRow("标题包含:", self.cond_title_input)
        
        self.condition_stack.addWidget(self.general_condition_widget)
        
        # 状态变更条件
        self.status_condition_widget = QWidget()
        status_cond_layout = QFormLayout(self.status_condition_widget)
        
        self.old_status_combo = QComboBox()
        self.old_status_combo.addItem("任意状态", None)
        for s in TaskStatus:
            self.old_status_combo.addItem(s.display_name, s.value)
        status_cond_layout.addRow("原状态:", self.old_status_combo)
        
        self.new_status_combo = QComboBox()
        self.new_status_combo.addItem("任意状态", None)
        for s in TaskStatus:
            self.new_status_combo.addItem(s.display_name, s.value)
        status_cond_layout.addRow("新状态:", self.new_status_combo)
        
        self.condition_stack.addWidget(self.status_condition_widget)
        
        # 截止日期条件
        self.due_date_condition_widget = QWidget()
        due_date_cond_layout = QFormLayout(self.due_date_condition_widget)
        
        self.days_before_spin = QSpinBox()
        self.days_before_spin.setRange(0, 30)
        self.days_before_spin.setValue(1)
        due_date_cond_layout.addRow("提前天数:", self.days_before_spin)
        
        self.condition_stack.addWidget(self.due_date_condition_widget)
        
        # 定时触发条件
        self.scheduled_condition_widget = QWidget()
        scheduled_cond_layout = QFormLayout(self.scheduled_condition_widget)
        
        self.schedule_time_input = QLineEdit()
        self.schedule_time_input.setPlaceholderText("09:00")
        self.schedule_time_input.setText("09:00")
        scheduled_cond_layout.addRow("触发时间 (HH:MM):", self.schedule_time_input)
        
        self.condition_stack.addWidget(self.scheduled_condition_widget)
        
        trigger_layout.addRow("条件设置:", self.condition_stack)
        layout.addWidget(trigger_group)
        
        # 执行动作
        action_group = QGroupBox("执行动作")
        action_layout = QVBoxLayout(action_group)
        
        # 设置优先级
        priority_layout = QHBoxLayout()
        self.set_priority_check = QCheckBox("设置优先级为")
        self.action_priority_combo = QComboBox()
        for p in TaskPriority:
            self.action_priority_combo.addItem(p.display_name, p.value)
        self.action_priority_combo.setCurrentIndex(1)  # 默认中等
        priority_layout.addWidget(self.set_priority_check)
        priority_layout.addWidget(self.action_priority_combo)
        priority_layout.addStretch()
        action_layout.addLayout(priority_layout)
        
        # 添加标签
        tag_layout = QHBoxLayout()
        self.add_tag_check = QCheckBox("添加标签")
        self.action_tag_input = QLineEdit()
        self.action_tag_input.setPlaceholderText("标签名称...")
        tag_layout.addWidget(self.add_tag_check)
        tag_layout.addWidget(self.action_tag_input)
        tag_layout.addStretch()
        action_layout.addLayout(tag_layout)
        
        # 移动到项目
        move_layout = QHBoxLayout()
        self.move_project_check = QCheckBox("移动到项目")
        self.action_project_combo = QComboBox()
        self.action_project_combo.addItem("选择项目...", None)
        for project in self.db.get_all_projects():
            self.action_project_combo.addItem(project.name, project.id)
        move_layout.addWidget(self.move_project_check)
        move_layout.addWidget(self.action_project_combo)
        move_layout.addStretch()
        action_layout.addLayout(move_layout)
        
        # 发送通知
        self.send_notification_check = QCheckBox("发送通知")
        action_layout.addWidget(self.send_notification_check)
        
        notification_layout = QFormLayout()
        self.notification_title_input = QLineEdit()
        self.notification_title_input.setPlaceholderText("通知标题...")
        notification_layout.addRow("标题:", self.notification_title_input)
        
        self.notification_message_input = QTextEdit()
        self.notification_message_input.setPlaceholderText("通知内容...")
        self.notification_message_input.setMaximumHeight(60)
        notification_layout.addRow("内容:", self.notification_message_input)
        action_layout.addLayout(notification_layout)
        
        layout.addWidget(action_group)
        
        # 启用开关
        self.enabled_check = QCheckBox("启用此规则")
        self.enabled_check.setChecked(True)
        layout.addWidget(self.enabled_check)
        
        # 按钮
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self._on_save)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
    
    def _on_trigger_changed(self, index: int):
        """触发类型改变时更新条件区域"""
        trigger_type = self.trigger_combo.currentData()
        
        if trigger_type == TriggerType.STATUS_CHANGED.value:
            self.condition_stack.setCurrentIndex(1)
        elif trigger_type == TriggerType.DUE_DATE_APPROACHING.value:
            self.condition_stack.setCurrentIndex(2)
        elif trigger_type == TriggerType.SCHEDULED.value:
            self.condition_stack.setCurrentIndex(3)
        else:
            self.condition_stack.setCurrentIndex(0)
    
    def _on_template_changed(self, index: int):
        """模板选择改变"""
        template_key = self.template_combo.currentData()
        if not template_key:
            return
        
        template = RULE_TEMPLATES.get(template_key)
        if not template:
            return
        
        # 填充数据
        self.name_input.setText(template["name"])
        
        # 设置触发类型
        trigger_index = self.trigger_combo.findData(template["trigger_type"])
        if trigger_index >= 0:
            self.trigger_combo.setCurrentIndex(trigger_index)
        
        # 解析并设置条件和动作
        try:
            condition = json.loads(template["condition"])
            actions = json.loads(template["action"])
            
            # 设置条件
            if "title_contains" in condition:
                self.cond_title_input.setText(condition["title_contains"])
            if "priority" in condition:
                idx = self.cond_priority_combo.findData(condition["priority"])
                if idx >= 0:
                    self.cond_priority_combo.setCurrentIndex(idx)
            if "old_status" in condition:
                idx = self.old_status_combo.findData(condition["old_status"])
                if idx >= 0:
                    self.old_status_combo.setCurrentIndex(idx)
            if "new_status" in condition:
                idx = self.new_status_combo.findData(condition["new_status"])
                if idx >= 0:
                    self.new_status_combo.setCurrentIndex(idx)
            if "days_before" in condition:
                self.days_before_spin.setValue(condition["days_before"])
            
            # 设置动作
            for action in actions:
                action_type = action.get("type")
                if action_type == ActionType.SET_PRIORITY.value:
                    self.set_priority_check.setChecked(True)
                    idx = self.action_priority_combo.findData(action.get("priority", 2))
                    if idx >= 0:
                        self.action_priority_combo.setCurrentIndex(idx)
                elif action_type == ActionType.ADD_TAG.value:
                    self.add_tag_check.setChecked(True)
                    self.action_tag_input.setText(action.get("tag_name", ""))
                elif action_type == ActionType.MOVE_TO_PROJECT.value:
                    self.move_project_check.setChecked(True)
                    idx = self.action_project_combo.findData(action.get("project_id"))
                    if idx >= 0:
                        self.action_project_combo.setCurrentIndex(idx)
                elif action_type == ActionType.SEND_NOTIFICATION.value:
                    self.send_notification_check.setChecked(True)
                    self.notification_title_input.setText(action.get("title", ""))
                    self.notification_message_input.setText(action.get("message", ""))
        except json.JSONDecodeError:
            pass
    
    def _load_rule_data(self):
        """加载规则数据（编辑模式）"""
        if not self.rule:
            return
        
        self.name_input.setText(self.rule.name)
        self.enabled_check.setChecked(self.rule.enabled)
        
        # 设置触发类型
        trigger_index = self.trigger_combo.findData(self.rule.trigger_type)
        if trigger_index >= 0:
            self.trigger_combo.setCurrentIndex(trigger_index)
        
        # 解析条件和动作
        try:
            condition = json.loads(self.rule.condition_json)
            actions = json.loads(self.rule.action_json)
        except json.JSONDecodeError:
            return
        
        # 设置条件
        if "project_id" in condition:
            idx = self.cond_project_combo.findData(condition["project_id"])
            if idx >= 0:
                self.cond_project_combo.setCurrentIndex(idx)
        if "priority" in condition:
            idx = self.cond_priority_combo.findData(condition["priority"])
            if idx >= 0:
                self.cond_priority_combo.setCurrentIndex(idx)
        if "title_contains" in condition:
            self.cond_title_input.setText(condition["title_contains"])
        if "old_status" in condition:
            idx = self.old_status_combo.findData(condition["old_status"])
            if idx >= 0:
                self.old_status_combo.setCurrentIndex(idx)
        if "new_status" in condition:
            idx = self.new_status_combo.findData(condition["new_status"])
            if idx >= 0:
                self.new_status_combo.setCurrentIndex(idx)
        if "days_before" in condition:
            self.days_before_spin.setValue(condition["days_before"])
        if "time" in condition:
            self.schedule_time_input.setText(condition["time"])
        
        # 设置动作
        for action in actions:
            action_type = action.get("type")
            if action_type == ActionType.SET_PRIORITY.value:
                self.set_priority_check.setChecked(True)
                idx = self.action_priority_combo.findData(action.get("priority", 2))
                if idx >= 0:
                    self.action_priority_combo.setCurrentIndex(idx)
            elif action_type == ActionType.ADD_TAG.value:
                self.add_tag_check.setChecked(True)
                self.action_tag_input.setText(action.get("tag_name", ""))
            elif action_type == ActionType.MOVE_TO_PROJECT.value:
                self.move_project_check.setChecked(True)
                idx = self.action_project_combo.findData(action.get("project_id"))
                if idx >= 0:
                    self.action_project_combo.setCurrentIndex(idx)
            elif action_type == ActionType.SEND_NOTIFICATION.value:
                self.send_notification_check.setChecked(True)
                self.notification_title_input.setText(action.get("title", ""))
                self.notification_message_input.setText(action.get("message", ""))
    
    def _build_condition_json(self) -> str:
        """构建条件JSON"""
        trigger_type = self.trigger_combo.currentData()
        builder = RuleConditionBuilder()
        
        if trigger_type == TriggerType.TASK_CREATED.value:
            project_id = self.cond_project_combo.currentData()
            if project_id is not None:
                builder.project_id(project_id)
            priority = self.cond_priority_combo.currentData()
            if priority is not None:
                builder.priority(priority)
            title_keyword = self.cond_title_input.text().strip()
            if title_keyword:
                builder.title_contains(title_keyword)
        
        elif trigger_type == TriggerType.STATUS_CHANGED.value:
            old_status = self.old_status_combo.currentData()
            if old_status:
                builder.old_status(old_status)
            new_status = self.new_status_combo.currentData()
            if new_status:
                builder.new_status(new_status)
        
        elif trigger_type == TriggerType.DUE_DATE_APPROACHING.value:
            builder.days_before(self.days_before_spin.value())
        
        elif trigger_type == TriggerType.SCHEDULED.value:
            schedule_time = self.schedule_time_input.text().strip()
            if schedule_time:
                return json.dumps({"time": schedule_time})
        
        return builder.build()
    
    def _build_action_json(self) -> str:
        """构建动作JSON"""
        builder = RuleActionBuilder()
        
        if self.set_priority_check.isChecked():
            builder.set_priority(self.action_priority_combo.currentData())
        
        if self.add_tag_check.isChecked():
            tag_name = self.action_tag_input.text().strip()
            if tag_name:
                builder.add_tag(tag_name)
        
        if self.move_project_check.isChecked():
            project_id = self.action_project_combo.currentData()
            if project_id is not None:
                builder.move_to_project(project_id)
        
        if self.send_notification_check.isChecked():
            title = self.notification_title_input.text().strip() or "规则触发通知"
            message = self.notification_message_input.toPlainText().strip() or "任务触发了自动化规则"
            builder.send_notification(title, message)
        
        return builder.build()
    
    def _on_save(self):
        """保存规则"""
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "警告", "请输入规则名称")
            return
        
        trigger_type = self.trigger_combo.currentData()
        condition_json = self._build_condition_json()
        action_json = self._build_action_json()
        
        if action_json == "[]":
            QMessageBox.warning(self, "警告", "请至少选择一个执行动作")
            return
        
        if self.rule:
            # 更新现有规则
            self.rule.name = name
            self.rule.trigger_type = trigger_type
            self.rule.condition_json = condition_json
            self.rule.action_json = action_json
            self.rule.enabled = self.enabled_check.isChecked()
            self.db.update_rule(self.rule)
        else:
            # 创建新规则
            rule = Rule(
                name=name,
                trigger_type=trigger_type,
                condition_json=condition_json,
                action_json=action_json,
                enabled=self.enabled_check.isChecked(),
            )
            self.db.create_rule(rule)
        
        self.rule_saved.emit()
        self.accept()


class RuleManagerDialog(QDialog):
    """规则管理对话框"""
    
    def __init__(self, db: DatabaseManager, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("自动化规则管理")
        self.setMinimumSize(800, 500)
        self._build_ui()
        self._load_rules()
    
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        
        # 标题
        title_label = QLabel("自动化规则")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        layout.addWidget(title_label)
        
        # 说明文字
        desc_label = QLabel("创建自动化规则来减少重复操作。当满足触发条件时，系统将自动执行指定的动作。")
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)
        
        # 规则列表
        self.rule_table = QTableWidget()
        self.rule_table.setColumnCount(5)
        self.rule_table.setHorizontalHeaderLabels(["规则名称", "触发类型", "状态", "创建时间", "操作"])
        self.rule_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.rule_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.rule_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.rule_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.rule_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.rule_table.setColumnWidth(1, 120)
        self.rule_table.setColumnWidth(2, 80)
        self.rule_table.setColumnWidth(3, 150)
        self.rule_table.setColumnWidth(4, 150)
        self.rule_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.rule_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.rule_table)
        
        # 按钮区域
        button_layout = QHBoxLayout()
        
        self.create_btn = QPushButton("+ 创建规则")
        self.create_btn.clicked.connect(self._on_create_rule)
        button_layout.addWidget(self.create_btn)
        
        button_layout.addStretch()
        
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)
        
        layout.addLayout(button_layout)
    
    def _load_rules(self):
        """加载规则列表"""
        rules = self.db.get_all_rules()
        self.rule_table.setRowCount(len(rules))
        
        trigger_type_names = {
            TriggerType.TASK_CREATED.value: "任务创建",
            TriggerType.STATUS_CHANGED.value: "状态变更",
            TriggerType.DUE_DATE_APPROACHING.value: "截止日期临近",
            TriggerType.SCHEDULED.value: "定时触发",
        }
        
        for i, rule in enumerate(rules):
            # 名称
            name_item = QTableWidgetItem(rule.name)
            self.rule_table.setItem(i, 0, name_item)
            
            # 触发类型
            trigger_name = trigger_type_names.get(rule.trigger_type, rule.trigger_type)
            trigger_item = QTableWidgetItem(trigger_name)
            self.rule_table.setItem(i, 1, trigger_item)
            
            # 状态（启用/禁用）
            status_widget = QWidget()
            status_layout = QHBoxLayout(status_widget)
            status_layout.setContentsMargins(4, 0, 4, 0)
            status_checkbox = QCheckBox()
            status_checkbox.setChecked(rule.enabled)
            status_checkbox.stateChanged.connect(lambda checked, r=rule: self._on_toggle_rule(r, checked))
            status_layout.addWidget(status_checkbox)
            status_layout.addStretch()
            self.rule_table.setCellWidget(i, 2, status_widget)
            
            # 创建时间
            created_at = rule.created_at[:16] if rule.created_at else ""
            time_item = QTableWidgetItem(created_at)
            self.rule_table.setItem(i, 3, time_item)
            
            # 操作按钮
            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(4, 0, 4, 0)
            action_layout.setSpacing(8)
            
            edit_btn = QPushButton("编辑")
            edit_btn.setProperty("rule_id", rule.id)
            edit_btn.clicked.connect(lambda checked, r=rule: self._on_edit_rule(r))
            action_layout.addWidget(edit_btn)
            
            delete_btn = QPushButton("删除")
            delete_btn.setProperty("rule_id", rule.id)
            delete_btn.clicked.connect(lambda checked, r=rule: self._on_delete_rule(r))
            action_layout.addWidget(delete_btn)
            
            self.rule_table.setCellWidget(i, 4, action_widget)
    
    def _on_toggle_rule(self, rule: Rule, enabled: bool):
        """启用/禁用规则"""
        self.db.toggle_rule_enabled(rule.id, enabled)
        rule.enabled = bool(enabled)
    
    def _on_create_rule(self):
        """创建新规则"""
        dialog = RuleWizardDialog(self.db, parent=self)
        dialog.rule_saved.connect(self._load_rules)
        dialog.exec()
    
    def _on_edit_rule(self, rule: Rule):
        """编辑规则"""
        dialog = RuleWizardDialog(self.db, rule=rule, parent=self)
        dialog.rule_saved.connect(self._load_rules)
        dialog.exec()
    
    def _on_delete_rule(self, rule: Rule):
        """删除规则"""
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除规则 '{rule.name}' 吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_rule(rule.id)
            self._load_rules()
