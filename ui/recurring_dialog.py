"""
周期性任务设置对话框
"""
from datetime import datetime, date
from typing import Optional

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QSpinBox, QLineEdit, QCheckBox, QDateEdit, QGroupBox, QFormLayout,
    QMessageBox, QDialogButtonBox
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal

from database.db_manager import DatabaseManager
from database.models import Task, RecurringTask
from utils.recurring_task_service import (
    RecurringTaskService, RecurrenceType, get_recurrence_options
)


class RecurringTaskDialog(QDialog):
    """周期性任务设置对话框"""
    
    settings_saved = pyqtSignal()
    
    def __init__(self, db: DatabaseManager, task: Task, parent=None):
        super().__init__(parent)
        self.db = db
        self.task = task
        self.recurring_service = RecurringTaskService(db)
        self.existing_config = self.recurring_service.get_recurring_task_for_task(task.id)
        
        self.setWindowTitle(f"设置周期性任务 - {task.title}")
        self.setMinimumSize(400, 300)
        self._build_ui()
        
        if self.existing_config:
            self._load_existing_config()
    
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        
        # 启用周期性
        self.enable_check = QCheckBox("启用周期性重复")
        self.enable_check.stateChanged.connect(self._on_enable_changed)
        layout.addWidget(self.enable_check)
        
        # 设置区域
        self.settings_group = QGroupBox("重复设置")
        settings_layout = QFormLayout(self.settings_group)
        
        # 重复类型
        self.type_combo = QComboBox()
        for value, name in get_recurrence_options():
            self.type_combo.addItem(name, value)
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        settings_layout.addRow("重复类型:", self.type_combo)
        
        # 间隔天数（用于每天类型）
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(1, 365)
        self.interval_spin.setValue(1)
        self.interval_spin.setSuffix(" 天")
        settings_layout.addRow("间隔:", self.interval_spin)
        
        # Cron表达式（用于自定义类型）
        self.cron_input = QLineEdit()
        self.cron_input.setPlaceholderText("0 0 * * *")
        self.cron_label = QLabel("Cron表达式:")
        settings_layout.addRow(self.cron_label, self.cron_input)
        
        # 结束日期
        self.end_date_check = QCheckBox("设置结束日期")
        self.end_date_check.stateChanged.connect(self._on_end_date_changed)
        settings_layout.addRow(self.end_date_check, QWidget())
        
        self.end_date_edit = QDateEdit()
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setDate(QDate.currentDate().addMonths(3))
        self.end_date_edit.setEnabled(False)
        settings_layout.addRow("结束日期:", self.end_date_edit)
        
        layout.addWidget(self.settings_group)
        
        # 说明文字
        info_label = QLabel("设置后，系统将在每个周期自动创建相同配置的新任务。")
        info_label.setWordWrap(True)
        info_label.setStyleSheet("color: #666; font-size: 12px;")
        layout.addWidget(info_label)
        
        # 按钮
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self._on_save)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
        
        # 初始状态
        self.settings_group.setEnabled(False)
        self._update_visibility()
    
    def _load_existing_config(self):
        """加载现有配置"""
        if not self.existing_config:
            return
        
        self.enable_check.setChecked(self.existing_config.enabled)
        
        # 设置类型
        idx = self.type_combo.findData(self.existing_config.recurrence_type)
        if idx >= 0:
            self.type_combo.setCurrentIndex(idx)
        
        # 设置间隔
        self.interval_spin.setValue(self.existing_config.interval_days)
        
        # 设置Cron表达式
        if self.existing_config.cron_expression:
            self.cron_input.setText(self.existing_config.cron_expression)
        
        # 设置结束日期
        if self.existing_config.end_date:
            self.end_date_check.setChecked(True)
            end_date = datetime.strptime(self.existing_config.end_date, "%Y-%m-%d").date()
            self.end_date_edit.setDate(QDate(end_date.year, end_date.month, end_date.day))
    
    def _on_enable_changed(self, state):
        """启用状态改变"""
        self.settings_group.setEnabled(state == Qt.CheckState.Checked.value)
    
    def _on_type_changed(self, index: int):
        """类型改变"""
        self._update_visibility()
    
    def _on_end_date_changed(self, state):
        """结束日期选项改变"""
        self.end_date_edit.setEnabled(state == Qt.CheckState.Checked.value)
    
    def _update_visibility(self):
        """更新控件可见性"""
        recurrence_type = self.type_combo.currentData()
        
        # Cron表达式只在自定义类型时显示
        is_custom = recurrence_type == RecurrenceType.CUSTOM
        self.cron_label.setVisible(is_custom)
        self.cron_input.setVisible(is_custom)
        
        # 间隔天数只在每天类型时显示
        is_daily = recurrence_type == RecurrenceType.DAILY
        self.interval_spin.setVisible(is_daily)
    
    def _on_save(self):
        """保存设置"""
        enabled = self.enable_check.isChecked()
        
        if not enabled:
            # 禁用现有配置
            if self.existing_config:
                self.existing_config.enabled = False
                self.recurring_service.update_recurring_task(self.existing_config)
            self.settings_saved.emit()
            self.accept()
            return
        
        recurrence_type = self.type_combo.currentData()
        interval_days = self.interval_spin.value()
        cron_expression = self.cron_input.text().strip() if recurrence_type == RecurrenceType.CUSTOM else None
        end_date = None
        if self.end_date_check.isChecked():
            qdate = self.end_date_edit.date()
            end_date = f"{qdate.year()}-{qdate.month():02d}-{qdate.day():02d}"
        
        try:
            if self.existing_config:
                # 更新现有配置
                self.existing_config.recurrence_type = recurrence_type
                self.existing_config.interval_days = interval_days
                self.existing_config.cron_expression = cron_expression
                self.existing_config.end_date = end_date
                self.existing_config.enabled = True
                self.recurring_service.update_recurring_task(self.existing_config)
            else:
                # 创建新配置
                self.recurring_service.create_recurring_task(
                    task_id=self.task.id,
                    recurrence_type=recurrence_type,
                    interval_days=interval_days,
                    end_date=end_date,
                    cron_expression=cron_expression,
                )
            
            self.settings_saved.emit()
            self.accept()
        except Exception as e:
            QMessageBox.warning(self, "保存失败", f"保存设置时出错: {str(e)}")


class RecurringIndicatorWidget(QLabel):
    """周期性任务指示器"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setText("🔄")
        self.setToolTip("这是一个周期性任务")
        self.setStyleSheet("""
            RecurringIndicatorWidget {
                font-size: 14px;
                padding: 2px;
            }
        """)
