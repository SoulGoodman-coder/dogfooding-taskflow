import sqlite3
import os
from datetime import datetime, date
from typing import Optional

from database.models import Project, Task, Tag, TaskTag, Rule, Notification, RecurringTask
from utils.constants import DB_NAME, TaskStatus


class DatabaseManager:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        db_dir = os.path.join(os.path.dirname(__file__), "..", "data")
        os.makedirs(db_dir, exist_ok=True)
        self.db_path = os.path.abspath(os.path.join(db_dir, DB_NAME))
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._create_tables()

    def _create_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                color TEXT DEFAULT '#2196F3',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS recurring_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                template_title TEXT NOT NULL,
                template_description TEXT DEFAULT '',
                template_priority INTEGER DEFAULT 2,
                template_project_id INTEGER,
                recurring_type TEXT NOT NULL,
                recurring_config TEXT NOT NULL,
                next_trigger_date TEXT,
                enabled INTEGER DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (template_project_id) REFERENCES projects(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                title TEXT NOT NULL,
                description TEXT DEFAULT '',
                priority INTEGER DEFAULT 2,
                status TEXT DEFAULT 'TODO',
                due_date TEXT,
                recurring_id INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL,
                FOREIGN KEY (recurring_id) REFERENCES recurring_tasks(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                color TEXT DEFAULT '#42a5f5'
            );

            CREATE TABLE IF NOT EXISTS task_tags (
                task_id INTEGER NOT NULL,
                tag_id INTEGER NOT NULL,
                PRIMARY KEY (task_id, tag_id),
                FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
                FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                trigger_type TEXT NOT NULL,
                condition_json TEXT NOT NULL,
                action_json TEXT NOT NULL,
                enabled INTEGER DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                notification_type TEXT DEFAULT 'info',
                related_task_id INTEGER,
                is_read INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (related_task_id) REFERENCES tasks(id) ON DELETE SET NULL
            );
        """)
        self.conn.commit()

    # ── Projects ──

    def create_project(self, project: Project) -> int:
        now = datetime.now().isoformat()
        cur = self.conn.execute(
            "INSERT INTO projects (name, description, color, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (project.name, project.description, project.color, now, now),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_all_projects(self) -> list[Project]:
        rows = self.conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
        return [Project(**dict(r)) for r in rows]

    def get_project(self, project_id: int) -> Optional[Project]:
        row = self.conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return Project(**dict(row)) if row else None

    def update_project(self, project: Project):
        now = datetime.now().isoformat()
        self.conn.execute(
            "UPDATE projects SET name=?, description=?, color=?, updated_at=? WHERE id=?",
            (project.name, project.description, project.color, now, project.id),
        )
        self.conn.commit()

    def delete_project(self, project_id: int):
        self.conn.execute("UPDATE tasks SET project_id = NULL WHERE project_id = ?", (project_id,))
        self.conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        self.conn.commit()

    # ── Tasks ──

    def create_task(self, task: Task) -> int:
        now = datetime.now().isoformat()
        cur = self.conn.execute(
            "INSERT INTO tasks (project_id, title, description, priority, status, due_date, recurring_id, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (task.project_id, task.title, task.description, task.priority, task.status, task.due_date, task.recurring_id, now, now),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_all_tasks(self, project_id: Optional[int] = None, status: Optional[str] = None) -> list[Task]:
        query = "SELECT * FROM tasks WHERE 1=1"
        params: list = []
        if project_id is not None:
            query += " AND project_id = ?"
            params.append(project_id)
        if status is not None:
            query += " AND status = ?"
            params.append(status)
        query += " ORDER BY priority DESC, created_at DESC"
        rows = self.conn.execute(query, params).fetchall()
        return [Task(**dict(r)) for r in rows]

    def get_task(self, task_id: int) -> Optional[Task]:
        row = self.conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return Task(**dict(row)) if row else None

    def update_task(self, task: Task):
        now = datetime.now().isoformat()
        self.conn.execute(
            "UPDATE tasks SET project_id=?, title=?, description=?, priority=?, status=?, due_date=?, recurring_id=?, updated_at=? WHERE id=?",
            (task.project_id, task.title, task.description, task.priority, task.status, task.due_date, task.recurring_id, now, task.id),
        )
        self.conn.commit()

    def update_task_status(self, task_id: int, status: str):
        now = datetime.now().isoformat()
        self.conn.execute(
            "UPDATE tasks SET status=?, updated_at=? WHERE id=?",
            (status, now, task_id),
        )
        self.conn.commit()

    def delete_task(self, task_id: int):
        self.conn.execute("DELETE FROM task_tags WHERE task_id = ?", (task_id,))
        self.conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        self.conn.commit()

    def search_tasks(self, keyword: str) -> list[Task]:
        like = f"%{keyword}%"
        rows = self.conn.execute(
            "SELECT DISTINCT t.* FROM tasks t "
            "LEFT JOIN task_tags tt ON t.id = tt.task_id "
            "LEFT JOIN tags tg ON tt.tag_id = tg.id "
            "LEFT JOIN projects p ON t.project_id = p.id "
            "WHERE t.title LIKE ? OR t.description LIKE ? OR tg.name LIKE ? OR p.name LIKE ? "
            "ORDER BY t.priority DESC, t.created_at DESC",
            (like, like, like, like),
        ).fetchall()
        return [Task(**dict(r)) for r in rows]

    def get_tasks_by_date(self, target_date: str) -> list[Task]:
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE due_date = ? ORDER BY priority DESC",
            (target_date,),
        ).fetchall()
        return [Task(**dict(r)) for r in rows]

    def get_tasks_for_month(self, year: int, month: int) -> list[Task]:
        start = f"{year:04d}-{month:02d}-01"
        if month == 12:
            end = f"{year + 1:04d}-01-01"
        else:
            end = f"{year:04d}-{month + 1:02d}-01"
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE due_date >= ? AND due_date < ? ORDER BY due_date, priority DESC",
            (start, end),
        ).fetchall()
        return [Task(**dict(r)) for r in rows]

    def get_overdue_tasks(self) -> list[Task]:
        today = date.today().isoformat()
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE due_date < ? AND status NOT IN (?, ?) ORDER BY due_date",
            (today, TaskStatus.DONE.value, TaskStatus.ARCHIVED.value),
        ).fetchall()
        return [Task(**dict(r)) for r in rows]

    def get_today_tasks(self) -> list[Task]:
        today = date.today().isoformat()
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE due_date = ? AND status NOT IN (?, ?) ORDER BY priority DESC",
            (today, TaskStatus.DONE.value, TaskStatus.ARCHIVED.value),
        ).fetchall()
        return [Task(**dict(r)) for r in rows]

    def get_recent_tasks(self, limit: int = 10) -> list[Task]:
        rows = self.conn.execute(
            "SELECT * FROM tasks ORDER BY updated_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [Task(**dict(r)) for r in rows]

    # ── Statistics ──

    def get_task_counts(self) -> dict[str, int]:
        today = date.today().isoformat()
        total = self.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        in_progress = self.conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE status = ?", (TaskStatus.IN_PROGRESS.value,)
        ).fetchone()[0]
        done = self.conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE status = ?", (TaskStatus.DONE.value,)
        ).fetchone()[0]
        overdue = self.conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE due_date < ? AND status NOT IN (?, ?)",
            (today, TaskStatus.DONE.value, TaskStatus.ARCHIVED.value),
        ).fetchone()[0]
        return {"total": total, "in_progress": in_progress, "done": done, "overdue": overdue}

    def get_project_progress(self, project_id: int) -> dict[str, int]:
        total = self.conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE project_id = ?", (project_id,)
        ).fetchone()[0]
        done = self.conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE project_id = ? AND status = ?",
            (project_id, TaskStatus.DONE.value),
        ).fetchone()[0]
        return {"total": total, "done": done}

    # ── Tags ──

    def create_tag(self, tag: Tag) -> int:
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO tags (name, color) VALUES (?, ?)",
            (tag.name, tag.color),
        )
        self.conn.commit()
        if cur.lastrowid:
            return cur.lastrowid
        row = self.conn.execute("SELECT id FROM tags WHERE name = ?", (tag.name,)).fetchone()
        return row[0]

    def get_all_tags(self) -> list[Tag]:
        rows = self.conn.execute("SELECT * FROM tags ORDER BY name").fetchall()
        return [Tag(**dict(r)) for r in rows]

    def delete_tag(self, tag_id: int):
        self.conn.execute("DELETE FROM task_tags WHERE tag_id = ?", (tag_id,))
        self.conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
        self.conn.commit()

    # ── Task-Tag relations ──

    def set_task_tags(self, task_id: int, tag_ids: list[int]):
        self.conn.execute("DELETE FROM task_tags WHERE task_id = ?", (task_id,))
        for tag_id in tag_ids:
            self.conn.execute(
                "INSERT OR IGNORE INTO task_tags (task_id, tag_id) VALUES (?, ?)",
                (task_id, tag_id),
            )
        self.conn.commit()

    def get_task_tags(self, task_id: int) -> list[Tag]:
        rows = self.conn.execute(
            "SELECT tg.* FROM tags tg JOIN task_tags tt ON tg.id = tt.tag_id WHERE tt.task_id = ? ORDER BY tg.name",
            (task_id,),
        ).fetchall()
        return [Tag(**dict(r)) for r in rows]

    # ── Settings ──

    def get_setting(self, key: str, default: str = "") -> str:
        row = self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row[0] if row else default

    def set_setting(self, key: str, value: str):
        self.conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value)
        )
        self.conn.commit()

    # ── Rules ──

    def create_rule(self, rule: Rule) -> int:
        now = datetime.now().isoformat()
        cur = self.conn.execute(
            "INSERT INTO rules (name, trigger_type, condition_json, action_json, enabled, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (rule.name, rule.trigger_type, rule.condition_json, rule.action_json, rule.enabled, now, now),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_all_rules(self) -> list[Rule]:
        rows = self.conn.execute("SELECT * FROM rules ORDER BY created_at DESC").fetchall()
        return [Rule(**dict(r)) for r in rows]

    def get_enabled_rules(self) -> list[Rule]:
        rows = self.conn.execute("SELECT * FROM rules WHERE enabled = 1 ORDER BY created_at DESC").fetchall()
        return [Rule(**dict(r)) for r in rows]

    def get_rule(self, rule_id: int) -> Optional[Rule]:
        row = self.conn.execute("SELECT * FROM rules WHERE id = ?", (rule_id,)).fetchone()
        return Rule(**dict(row)) if row else None

    def update_rule(self, rule: Rule):
        now = datetime.now().isoformat()
        self.conn.execute(
            "UPDATE rules SET name=?, trigger_type=?, condition_json=?, action_json=?, enabled=?, updated_at=? WHERE id=?",
            (rule.name, rule.trigger_type, rule.condition_json, rule.action_json, rule.enabled, now, rule.id),
        )
        self.conn.commit()

    def delete_rule(self, rule_id: int):
        self.conn.execute("DELETE FROM rules WHERE id = ?", (rule_id,))
        self.conn.commit()

    def toggle_rule(self, rule_id: int, enabled: int):
        now = datetime.now().isoformat()
        self.conn.execute(
            "UPDATE rules SET enabled=?, updated_at=? WHERE id=?",
            (enabled, now, rule_id),
        )
        self.conn.commit()

    # ── Notifications ──

    def create_notification(self, notification: Notification) -> int:
        cur = self.conn.execute(
            "INSERT INTO notifications (title, message, notification_type, related_task_id, is_read, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (notification.title, notification.message, notification.notification_type,
             notification.related_task_id, notification.is_read, notification.created_at),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_all_notifications(self, limit: int = 50) -> list[Notification]:
        rows = self.conn.execute(
            "SELECT * FROM notifications ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [Notification(**dict(r)) for r in rows]

    def get_unread_notifications(self) -> list[Notification]:
        rows = self.conn.execute(
            "SELECT * FROM notifications WHERE is_read = 0 ORDER BY created_at DESC"
        ).fetchall()
        return [Notification(**dict(r)) for r in rows]

    def get_unread_count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM notifications WHERE is_read = 0").fetchone()[0]

    def mark_notification_read(self, notification_id: int):
        self.conn.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notification_id,))
        self.conn.commit()

    def mark_all_notifications_read(self):
        self.conn.execute("UPDATE notifications SET is_read = 1 WHERE is_read = 0")
        self.conn.commit()

    def delete_notification(self, notification_id: int):
        self.conn.execute("DELETE FROM notifications WHERE id = ?", (notification_id,))
        self.conn.commit()

    def clear_all_notifications(self):
        self.conn.execute("DELETE FROM notifications")
        self.conn.commit()

    # ── Recurring Tasks ──

    def create_recurring_task(self, recurring: RecurringTask) -> int:
        now = datetime.now().isoformat()
        cur = self.conn.execute(
            "INSERT INTO recurring_tasks (template_title, template_description, template_priority, "
            "template_project_id, recurring_type, recurring_config, next_trigger_date, enabled, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (recurring.template_title, recurring.template_description, recurring.template_priority,
             recurring.template_project_id, recurring.recurring_type, recurring.recurring_config,
             recurring.next_trigger_date, recurring.enabled, now, now),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_all_recurring_tasks(self) -> list[RecurringTask]:
        rows = self.conn.execute("SELECT * FROM recurring_tasks ORDER BY created_at DESC").fetchall()
        return [RecurringTask(**dict(r)) for r in rows]

    def get_enabled_recurring_tasks(self) -> list[RecurringTask]:
        rows = self.conn.execute(
            "SELECT * FROM recurring_tasks WHERE enabled = 1 ORDER BY next_trigger_date"
        ).fetchall()
        return [RecurringTask(**dict(r)) for r in rows]

    def get_recurring_task(self, recurring_id: int) -> Optional[RecurringTask]:
        row = self.conn.execute("SELECT * FROM recurring_tasks WHERE id = ?", (recurring_id,)).fetchone()
        return RecurringTask(**dict(row)) if row else None

    def update_recurring_task(self, recurring: RecurringTask):
        now = datetime.now().isoformat()
        self.conn.execute(
            "UPDATE recurring_tasks SET template_title=?, template_description=?, template_priority=?, "
            "template_project_id=?, recurring_type=?, recurring_config=?, next_trigger_date=?, enabled=?, updated_at=? WHERE id=?",
            (recurring.template_title, recurring.template_description, recurring.template_priority,
             recurring.template_project_id, recurring.recurring_type, recurring.recurring_config,
             recurring.next_trigger_date, recurring.enabled, now, recurring.id),
        )
        self.conn.commit()

    def delete_recurring_task(self, recurring_id: int):
        self.conn.execute("UPDATE tasks SET recurring_id = NULL WHERE recurring_id = ?", (recurring_id,))
        self.conn.execute("DELETE FROM recurring_tasks WHERE id = ?", (recurring_id,))
        self.conn.commit()

    def close(self):
        self.conn.close()
