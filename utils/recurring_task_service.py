"""
周期性任务服务
支持: 每天/每周/每月/自定义cron表达式
"""
import re
from datetime import datetime, date, timedelta
from typing import Optional

from PyQt6.QtCore import QTimer, QObject, pyqtSignal

from database.db_manager import DatabaseManager
from database.models import Task, RecurringTask
from utils.constants import TaskStatus


class RecurrenceType(str):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CUSTOM = "custom"


class RecurringTaskService(QObject):
    """周期性任务服务"""
    
    task_generated = pyqtSignal(int)  # 新创建的任务ID
    
    def __init__(self, db: DatabaseManager, parent=None):
        super().__init__(parent)
        self.db = db
        
        # 定时器 - 每小时检查一次
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._check_and_generate_recurring_tasks)
        self._timer.start(3600000)  # 1小时 = 3600000毫秒
        
        # 启动时立即检查一次
        self._check_and_generate_recurring_tasks()
    
    def _check_and_generate_recurring_tasks(self):
        """检查并生成周期性任务"""
        recurring_tasks = self.db.get_all_enabled_recurring_tasks()
        
        for recurring in recurring_tasks:
            self._process_recurring_task(recurring)
    
    def _process_recurring_task(self, recurring: RecurringTask):
        """处理单个周期性任务"""
        # 获取原始任务
        original_task = self.db.get_task(recurring.task_id)
        if not original_task:
            return
        
        # 检查是否已结束
        if recurring.end_date:
            end_date = datetime.strptime(recurring.end_date, "%Y-%m-%d").date()
            if date.today() > end_date:
                # 已过期，禁用
                recurring.enabled = False
                self.db.update_recurring_task(recurring)
                return
        
        # 计算下次截止日期
        next_due_date = self._calculate_next_due_date(recurring, original_task)
        if not next_due_date:
            return
        
        # 检查是否需要生成新任务
        if recurring.next_due_date:
            stored_next = datetime.strptime(recurring.next_due_date, "%Y-%m-%d").date()
            if date.today() < stored_next:
                return  # 还未到生成时间
        
        # 生成新任务
        new_task = self._create_recurring_task_instance(original_task, next_due_date)
        new_task_id = self.db.create_task(new_task)
        
        # 复制标签
        tags = self.db.get_task_tags(original_task.id)
        if tags:
            self.db.set_task_tags(new_task_id, [t.id for t in tags])
        
        # 更新周期性任务记录
        recurring.last_generated_at = datetime.now().isoformat()
        recurring.next_due_date = self._calculate_next_due_date_after(recurring, next_due_date)
        self.db.update_recurring_task(recurring)
        
        self.task_generated.emit(new_task_id)
    
    def _calculate_next_due_date(self, recurring: RecurringTask, original_task: Task) -> Optional[date]:
        """计算下次截止日期"""
        today = date.today()
        
        if recurring.recurrence_type == RecurrenceType.DAILY:
            return today + timedelta(days=recurring.interval_days)
        
        elif recurring.recurrence_type == RecurrenceType.WEEKLY:
            return today + timedelta(weeks=1)
        
        elif recurring.recurrence_type == RecurrenceType.MONTHLY:
            # 计算下个月的同一天
            if today.month == 12:
                next_month = date(today.year + 1, 1, today.day)
            else:
                try:
                    next_month = date(today.year, today.month + 1, today.day)
                except ValueError:
                    # 处理月末日期（如31日）
                    next_month = date(today.year, today.month + 2, 1) - timedelta(days=1)
            return next_month
        
        elif recurring.recurrence_type == RecurrenceType.CUSTOM and recurring.cron_expression:
            return self._parse_cron_expression(recurring.cron_expression, today)
        
        return None
    
    def _calculate_next_due_date_after(self, recurring: RecurringTask, current_due_date: date) -> Optional[str]:
        """计算当前截止日期之后的下一个截止日期"""
        if recurring.recurrence_type == RecurrenceType.DAILY:
            next_date = current_due_date + timedelta(days=recurring.interval_days)
        
        elif recurring.recurrence_type == RecurrenceType.WEEKLY:
            next_date = current_due_date + timedelta(weeks=1)
        
        elif recurring.recurrence_type == RecurrenceType.MONTHLY:
            if current_due_date.month == 12:
                next_date = date(current_due_date.year + 1, 1, current_due_date.day)
            else:
                try:
                    next_date = date(current_due_date.year, current_due_date.month + 1, current_due_date.day)
                except ValueError:
                    next_date = date(current_due_date.year, current_due_date.month + 2, 1) - timedelta(days=1)
        
        else:
            return None
        
        return next_date.isoformat()
    
    def _parse_cron_expression(self, cron_expr: str, base_date: date) -> Optional[date]:
        """解析cron表达式（简化版，只支持天级别）"""
        # 简化实现：支持格式 "0 0 */N * *" 表示每N天
        match = re.search(r"\*/(\d+)", cron_expr)
        if match:
            interval = int(match.group(1))
            return base_date + timedelta(days=interval)
        return None
    
    def _create_recurring_task_instance(self, original_task: Task, due_date: date) -> Task:
        """创建周期性任务的实例"""
        return Task(
            project_id=original_task.project_id,
            title=original_task.title,
            description=original_task.description,
            priority=original_task.priority,
            status=TaskStatus.TODO.value,
            due_date=due_date.isoformat(),
        )
    
    def create_recurring_task(self, task_id: int, recurrence_type: str, 
                               interval_days: int = 1, end_date: Optional[str] = None,
                               cron_expression: Optional[str] = None) -> int:
        """为任务创建周期性配置"""
        # 计算下次截止日期
        original_task = self.db.get_task(task_id)
        if not original_task:
            raise ValueError(f"Task not found: {task_id}")
        
        recurring = RecurringTask(
            task_id=task_id,
            recurrence_type=recurrence_type,
            interval_days=interval_days,
            end_date=end_date,
            cron_expression=cron_expression,
            enabled=True,
        )
        
        # 计算下次截止日期
        next_due = self._calculate_next_due_date(recurring, original_task)
        if next_due:
            recurring.next_due_date = next_due.isoformat()
        
        return self.db.create_recurring_task(recurring)
    
    def update_recurring_task(self, recurring: RecurringTask):
        """更新周期性任务配置"""
        self.db.update_recurring_task(recurring)
    
    def delete_recurring_task(self, recurring_id: int):
        """删除周期性任务配置"""
        self.db.delete_recurring_task(recurring_id)
    
    def get_recurring_task_for_task(self, task_id: int) -> Optional[RecurringTask]:
        """获取任务的周期性配置"""
        return self.db.get_recurring_task_by_task_id(task_id)
    
    def stop(self):
        """停止定时器"""
        self._timer.stop()


def get_recurrence_display_name(recurrence_type: str) -> str:
    """获取周期性类型的显示名称"""
    names = {
        RecurrenceType.DAILY: "每天",
        RecurrenceType.WEEKLY: "每周",
        RecurrenceType.MONTHLY: "每月",
        RecurrenceType.CUSTOM: "自定义",
    }
    return names.get(recurrence_type, recurrence_type)


def get_recurrence_options() -> list[tuple[str, str]]:
    """获取周期性选项列表"""
    return [
        (RecurrenceType.DAILY, "每天"),
        (RecurrenceType.WEEKLY, "每周"),
        (RecurrenceType.MONTHLY, "每月"),
        (RecurrenceType.CUSTOM, "自定义 (Cron)"),
    ]
