import json
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QScrollArea, QFrame, QCheckBox, QMenu
)
from PyQt6.QtCore import Qt, pyqtSignal

from database.db_manager import DatabaseManager
from database.models import Rule, TriggerType, ActionType
from widgets.rule_wizard import RuleWizard


class RuleCard(QFrame):
    rule_changed = pyqtSignal()

    def __init__(self, rule: Rule):
        super().__init__()
        self.rule = rule
        self.db = DatabaseManager()
        self._build_ui()

    def _build_ui(self):
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet("""
            QFrame {
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                background: white;
            }
            QFrame:hover {
                border-color: #2196F3;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        header = QHBoxLayout()

        title = QLabel(self.rule.name)
        title_font = title.font()
        title_font.setPointSize(11)
        title_font.setBold(True)
        title.setFont(title_font)
        header.addWidget(title, 1)

        self.enable_check = QCheckBox("启用")
        self.enable_check.setChecked(self.rule.enabled)
        self.enable_check.toggled.connect(self._on_toggle)
        header.addWidget(self.enable_check)

        layout.addLayout(header)

        info_layout = QHBoxLayout()

        trigger_text = TriggerType(self.rule.trigger_type).display_name
        trigger_label = QLabel(f"触发: {trigger_text}")
        trigger_label.setStyleSheet("color: #2196F3;")
        info_layout.addWidget(trigger_label)

        try:
            action = json.loads(self.rule.action_json)
            action_type = ActionType(action.get("type")).display_name
            action_label = QLabel(f"动作: {action_type}")
            action_label.setStyleSheet("color: #4CAF50;")
            info_layout.addWidget(action_label)
        except:
            pass

        info_layout.addStretch()

        edit_btn = QPushButton("编辑")
        edit_btn.setStyleSheet("color: #666; border: none;")
        edit_btn.clicked.connect(self._edit_rule)
        info_layout.addWidget(edit_btn)

        delete_btn = QPushButton("删除")
        delete_btn.setStyleSheet("color: #F44336; border: none;")
        delete_btn.clicked.connect(self._delete_rule)
        info_layout.addWidget(delete_btn)

        layout.addLayout(info_layout)

    def _on_toggle(self, checked: bool):
        self.db.toggle_rule(self.rule.id, checked)
        self.rule_changed.emit()

    def _edit_rule(self):
        wizard = RuleWizard(self.rule, self.window())
        if wizard.exec():
            self.rule_changed.emit()

    def _delete_rule(self):
        self.db.delete_rule(self.rule.id)
        self.rule_changed.emit()


class RulesView(QWidget):
    def __init__(self):
        super().__init__()
        self.db = DatabaseManager()
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(16)

        header = QHBoxLayout()

        title = QLabel("自动化规则")
        title_font = title.font()
        title_font.setPointSize(18)
        title_font.setBold(True)
        title.setFont(title_font)
        header.addWidget(title, 1)

        add_btn = QPushButton("+ 新建规则")
        add_btn.setStyleSheet("""
            QPushButton {
                background: #2196F3;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: #1976D2;
            }
        """)
        add_btn.clicked.connect(self._add_rule)
        header.addWidget(add_btn)

        layout.addLayout(header)

        desc = QLabel("创建自动化规则，减少重复操作。规则可以在任务创建、状态变更等时机自动执行动作。")
        desc.setStyleSheet("color: #666;")
        layout.addWidget(desc)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("border: none;")
        layout.addWidget(self.scroll)

    def _add_rule(self):
        wizard = RuleWizard(parent=self.window())
        if wizard.exec():
            self.refresh()

    def refresh(self):
        container = QWidget()
        cards_layout = QVBoxLayout(container)
        cards_layout.setContentsMargins(0, 0, 0, 0)
        cards_layout.setSpacing(12)

        rules = self.db.get_all_rules()

        if not rules:
            empty = QLabel("暂无自动化规则，点击上方按钮创建")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet("color: #888; padding: 60px;")
            cards_layout.addWidget(empty)
        else:
            for rule in rules:
                card = RuleCard(rule)
                card.rule_changed.connect(self.refresh)
                cards_layout.addWidget(card)

        cards_layout.addStretch()
        self.scroll.setWidget(container)
