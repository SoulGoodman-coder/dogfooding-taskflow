"""
自动化规则引擎
支持触发条件: 任务创建时 / 状态变更时 / 到达截止日期时 / 定时触发
支持动作: 自动设置优先级 / 自动打标签 / 自动移动到项目 / 发送通知
"""
import json
from datetime import datetime, date, timedelta
from typing import Optional, Callable
from enum import Enum

from database.db_manager import DatabaseManager
from database.models import Task, Rule, Notification, Tag
from utils.constants import TaskStatus, TaskPriority


class TriggerType(str, Enum):
    TASK_CREATED = "task_created"
    STATUS_CHANGED = "status_changed"
    DUE_DATE_APPROACHING = "due_date_approaching"
    SCHEDULED = "scheduled"


class ActionType(str, Enum):
    SET_PRIORITY = "set_priority"
    ADD_TAG = "add_tag"
    MOVE_TO_PROJECT = "move_to_project"
    SEND_NOTIFICATION = "send_notification"


class RuleEngine:
    """自动化规则引擎"""
    
    def __init__(self, db: DatabaseManager):
        self.db = db
        self._task_created_handlers: list[Callable] = []
        self._status_changed_handlers: list[Callable] = []
    
    def register_task_created_handler(self, handler: Callable):
        """注册任务创建处理器"""
        self._task_created_handlers.append(handler)
    
    def register_status_changed_handler(self, handler: Callable):
        """注册状态变更处理器"""
        self._status_changed_handlers.append(handler)
    
    def on_task_created(self, task: Task):
        """任务创建时触发"""
        # 调用外部处理器
        for handler in self._task_created_handlers:
            handler(task)
        
        # 执行匹配的规则
        rules = self.db.get_enabled_rules()
        for rule in rules:
            if rule.trigger_type == TriggerType.TASK_CREATED.value:
                if self._check_condition(rule, task):
                    self._execute_actions(rule, task)
    
    def on_status_changed(self, task: Task, old_status: str, new_status: str):
        """状态变更时触发"""
        # 调用外部处理器
        for handler in self._status_changed_handlers:
            handler(task, old_status, new_status)
        
        # 执行匹配的规则
        rules = self.db.get_enabled_rules()
        for rule in rules:
            if rule.trigger_type == TriggerType.STATUS_CHANGED.value:
                if self._check_condition(rule, task, old_status=old_status, new_status=new_status):
                    self._execute_actions(rule, task)
    
    def check_due_date_approaching(self):
        """检查即将到期的任务（定时调用）"""
        rules = self.db.get_enabled_rules()
        due_date_rules = [r for r in rules if r.trigger_type == TriggerType.DUE_DATE_APPROACHING.value]
        
        if not due_date_rules:
            return
        
        # 获取所有未完成的任务
        all_tasks = self.db.get_all_tasks()
        incomplete_tasks = [t for t in all_tasks if t.status not in [TaskStatus.DONE.value, TaskStatus.ARCHIVED.value]]
        
        today = date.today()
        for task in incomplete_tasks:
            if not task.due_date:
                continue
            
            due_date = datetime.strptime(task.due_date, "%Y-%m-%d").date()
            days_until_due = (due_date - today).days
            
            for rule in due_date_rules:
                condition = json.loads(rule.condition_json)
                days_threshold = condition.get("days_before", 1)
                
                if days_until_due <= days_threshold and days_until_due >= 0:
                    if self._check_condition(rule, task, days_until_due=days_until_due):
                        self._execute_actions(rule, task)
    
    def check_scheduled_rules(self):
        """检查定时触发的规则"""
        rules = self.db.get_enabled_rules()
        scheduled_rules = [r for r in rules if r.trigger_type == TriggerType.SCHEDULED.value]
        
        now = datetime.now()
        for rule in scheduled_rules:
            condition = json.loads(rule.condition_json)
            schedule_time = condition.get("time", "00:00")
            
            # 检查是否到达触发时间
            current_time = now.strftime("%H:%M")
            if current_time == schedule_time:
                # 获取所有任务并执行动作
                all_tasks = self.db.get_all_tasks()
                for task in all_tasks:
                    if self._check_condition(rule, task):
                        self._execute_actions(rule, task)
    
    def _check_condition(self, rule: Rule, task: Task, **kwargs) -> bool:
        """检查规则条件是否匹配"""
        try:
            condition = json.loads(rule.condition_json)
        except json.JSONDecodeError:
            return True  # 无条件时默认匹配
        
        if not condition:
            return True
        
        # 检查项目条件
        if "project_id" in condition:
            if task.project_id != condition["project_id"]:
                return False
        
        # 检查优先级条件
        if "priority" in condition:
            if task.priority != condition["priority"]:
                return False
        
        # 检查状态条件
        if "status" in condition:
            if task.status != condition["status"]:
                return False
        
        # 检查标题包含关键词
        if "title_contains" in condition:
            if condition["title_contains"] not in task.title:
                return False
        
        # 检查描述包含关键词
        if "description_contains" in condition:
            if condition["description_contains"] not in task.description:
                return False
        
        # 检查状态变更条件
        if "old_status" in kwargs and "old_status" in condition:
            if kwargs["old_status"] != condition["old_status"]:
                return False
        
        if "new_status" in kwargs and "new_status" in condition:
            if kwargs["new_status"] != condition["new_status"]:
                return False
        
        # 检查截止日期条件
        if "days_until_due" in kwargs and "days_before" in condition:
            if kwargs["days_until_due"] > condition["days_before"]:
                return False
        
        return True
    
    def _execute_actions(self, rule: Rule, task: Task):
        """执行规则动作"""
        try:
            actions = json.loads(rule.action_json)
        except json.JSONDecodeError:
            return
        
        if not actions:
            return
        
        for action in actions:
            action_type = action.get("type")
            
            if action_type == ActionType.SET_PRIORITY.value:
                priority = action.get("priority", 2)
                task.priority = priority
                self.db.update_task(task)
            
            elif action_type == ActionType.ADD_TAG.value:
                tag_name = action.get("tag_name", "")
                if tag_name:
                    # 创建或获取标签
                    tag = Tag(name=tag_name)
                    tag_id = self.db.create_tag(tag)
                    # 添加标签到任务
                    current_tags = self.db.get_task_tags(task.id)
                    tag_ids = [t.id for t in current_tags]
                    if tag_id not in tag_ids:
                        tag_ids.append(tag_id)
                    self.db.set_task_tags(task.id, tag_ids)
            
            elif action_type == ActionType.MOVE_TO_PROJECT.value:
                project_id = action.get("project_id")
                if project_id is not None:
                    task.project_id = project_id
                    self.db.update_task(task)
            
            elif action_type == ActionType.SEND_NOTIFICATION.value:
                title = action.get("title", f"规则触发: {rule.name}")
                message = action.get("message", f"任务 '{task.title}' 触发了规则 '{rule.name}'")
                notification = Notification(
                    title=title,
                    message=message,
                    notification_type="rule_triggered",
                    related_task_id=task.id,
                    related_rule_id=rule.id,
                )
                self.db.create_notification(notification)


class RuleConditionBuilder:
    """规则条件构建器"""
    
    def __init__(self):
        self.condition = {}
    
    def project_id(self, project_id: int):
        self.condition["project_id"] = project_id
        return self
    
    def priority(self, priority: int):
        self.condition["priority"] = priority
        return self
    
    def status(self, status: str):
        self.condition["status"] = status
        return self
    
    def title_contains(self, keyword: str):
        self.condition["title_contains"] = keyword
        return self
    
    def description_contains(self, keyword: str):
        self.condition["description_contains"] = keyword
        return self
    
    def old_status(self, status: str):
        self.condition["old_status"] = status
        return self
    
    def new_status(self, status: str):
        self.condition["new_status"] = status
        return self
    
    def days_before(self, days: int):
        self.condition["days_before"] = days
        return self
    
    def build(self) -> str:
        return json.dumps(self.condition)


class RuleActionBuilder:
    """规则动作构建器"""
    
    def __init__(self):
        self.actions = []
    
    def set_priority(self, priority: int):
        self.actions.append({"type": ActionType.SET_PRIORITY.value, "priority": priority})
        return self
    
    def add_tag(self, tag_name: str):
        self.actions.append({"type": ActionType.ADD_TAG.value, "tag_name": tag_name})
        return self
    
    def move_to_project(self, project_id: int):
        self.actions.append({"type": ActionType.MOVE_TO_PROJECT.value, "project_id": project_id})
        return self
    
    def send_notification(self, title: str, message: str):
        self.actions.append({
            "type": ActionType.SEND_NOTIFICATION.value,
            "title": title,
            "message": message
        })
        return self
    
    def build(self) -> str:
        return json.dumps(self.actions)


# 预定义规则模板
RULE_TEMPLATES = {
    "high_priority_bug": {
        "name": "高优先级Bug自动标记",
        "description": "标题包含'bug'或'错误'的任务自动设置为高优先级并添加Bug标签",
        "trigger_type": TriggerType.TASK_CREATED.value,
        "condition": RuleConditionBuilder().title_contains("bug").build(),
        "action": RuleActionBuilder()
            .set_priority(TaskPriority.HIGH.value)
            .add_tag("Bug")
            .send_notification("高优先级Bug创建", "检测到高优先级Bug任务已创建")
            .build(),
    },
    "urgent_due_soon": {
        "name": "紧急任务到期提醒",
        "description": "高优先级任务在截止日期前1天发送提醒",
        "trigger_type": TriggerType.DUE_DATE_APPROACHING.value,
        "condition": RuleConditionBuilder().priority(TaskPriority.HIGH.value).days_before(1).build(),
        "action": RuleActionBuilder()
            .send_notification("紧急任务即将到期", "您有高优先级任务将在明天到期")
            .build(),
    },
    "auto_archive_done": {
        "name": "已完成任务自动归档",
        "description": "任务标记为已完成时自动添加'已归档'标签",
        "trigger_type": TriggerType.STATUS_CHANGED.value,
        "condition": RuleConditionBuilder().new_status(TaskStatus.DONE.value).build(),
        "action": RuleActionBuilder()
            .add_tag("已归档")
            .send_notification("任务已完成", "任务已标记为完成并归档")
            .build(),
    },
    "daily_summary": {
        "name": "每日任务摘要",
        "description": "每天9:00发送今日任务摘要",
        "trigger_type": TriggerType.SCHEDULED.value,
        "condition": json.dumps({"time": "09:00"}),
        "action": RuleActionBuilder()
            .send_notification("今日任务摘要", "您今天有任务需要处理")
            .build(),
    },
}


def create_rule_from_template(template_key: str, **overrides) -> Rule:
    """从模板创建规则"""
    template = RULE_TEMPLATES.get(template_key)
    if not template:
        raise ValueError(f"Unknown template: {template_key}")
    
    return Rule(
        name=overrides.get("name", template["name"]),
        trigger_type=template["trigger_type"],
        condition_json=overrides.get("condition", template["condition"]),
        action_json=overrides.get("action", template["action"]),
        enabled=True,
    )
