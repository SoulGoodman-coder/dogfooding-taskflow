import sqlite3
import os
from datetime import datetime, date
from typing import Optional

from database.models import Project, Task, Tag, TaskTag, Rule, RecurrenceRule, Notification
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
        db_dir = os.path.join(os.path.expanduser("~"), ".taskflow")
        os.makedirs(db_dir, exist_ok=True)
        self.db_path = os.path.join(db_dir, DB_NAME)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._create_tables()
        self._detect_recurrence_column()

    def _detect_recurrence_column(self):
        cursor = self.conn.execute("PRAGMA table_info(tasks)")
        columns = [row[1] for row in cursor.fetchall()]
        if "recurrence_rule_id" in columns:
            self._recurrence_column = "recurrence_rule_id"
        elif "recurrence_rule" in columns:
            self._recurrence_column = "recurrence_rule"
        else:
            self._recurrence_column = "repeat_rule"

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

            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                title TEXT NOT NULL,
                description TEXT DEFAULT '',
                priority INTEGER DEFAULT 2,
                status TEXT DEFAULT 'TODO',
                due_date TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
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
                condition_json TEXT DEFAULT '{}',
                action_json TEXT DEFAULT '{}',
                enabled INTEGER DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS recurrence_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL,
                recurrence_type TEXT NOT NULL,
                cron_expression TEXT DEFAULT '',
                last_occurrence TEXT,
                next_occurrence TEXT,
                enabled INTEGER DEFAULT 1,
                created_at TEXT NOT NULL,
                FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                read INTEGER DEFAULT 0,
                task_id INTEGER,
                created_at TEXT NOT NULL,
                FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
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
        columns = f"project_id, title, description, priority, status, due_date, {self._recurrence_column}, created_at, updated_at"
        cur = self.conn.execute(
            f"INSERT INTO tasks ({columns}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (task.project_id, task.title, task.description, task.priority, task.status, task.due_date, task.recurrence_rule_id, now, now),
        )
        self.conn.commit()
        return cur.lastrowid

    def _map_task_row(self, row) -> Task:
        data = dict(row)
        
        if "recurrence_rule" in data and "recurrence_rule_id" not in data:
            data["recurrence_rule_id"] = data.pop("recurrence_rule")
        if "repeat_rule" in data:
            if "recurrence_rule_id" not in data:
                data["recurrence_rule_id"] = data.pop("repeat_rule")
            else:
                del data["repeat_rule"]
        
        task_fields = {f.name for f in Task.__dataclass_fields__.values()}
        filtered_data = {k: v for k, v in data.items() if k in task_fields}
        
        return Task(**filtered_data)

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
        return [self._map_task_row(r) for r in rows]

    def get_task(self, task_id: int) -> Optional[Task]:
        row = self.conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return self._map_task_row(row) if row else None

    def update_task(self, task: Task):
        now = datetime.now().isoformat()
        self.conn.execute(
            f"UPDATE tasks SET project_id=?, title=?, description=?, priority=?, status=?, due_date=?, {self._recurrence_column}=?, updated_at=? WHERE id=?",
            (task.project_id, task.title, task.description, task.priority, task.status, task.due_date, task.recurrence_rule_id, now, task.id),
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
        return [self._map_task_row(r) for r in rows]

    def get_tasks_by_date(self, target_date: str) -> list[Task]:
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE due_date = ? ORDER BY priority DESC",
            (target_date,),
        ).fetchall()
        return [self._map_task_row(r) for r in rows]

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
        return [self._map_task_row(r) for r in rows]

    def get_overdue_tasks(self) -> list[Task]:
        today = date.today().isoformat()
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE due_date < ? AND status NOT IN (?, ?) ORDER BY due_date",
            (today, TaskStatus.DONE.value, TaskStatus.ARCHIVED.value),
        ).fetchall()
        return [self._map_task_row(r) for r in rows]

    def get_today_tasks(self) -> list[Task]:
        today = date.today().isoformat()
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE due_date = ? AND status NOT IN (?, ?) ORDER BY priority DESC",
            (today, TaskStatus.DONE.value, TaskStatus.ARCHIVED.value),
        ).fetchall()
        return [self._map_task_row(r) for r in rows]

    def get_recent_tasks(self, limit: int = 10) -> list[Task]:
        rows = self.conn.execute(
            "SELECT * FROM tasks ORDER BY updated_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [self._map_task_row(r) for r in rows]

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
            (rule.name, rule.trigger_type, rule.condition_json, rule.action_json, 1 if rule.enabled else 0, now, now),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_all_rules(self, enabled_only: bool = False) -> list[Rule]:
        query = "SELECT * FROM rules"
        params = []
        if enabled_only:
            query += " WHERE enabled = 1"
        query += " ORDER BY created_at DESC"
        rows = self.conn.execute(query, params).fetchall()
        return [Rule(**dict(r)) for r in rows]

    def get_rules_by_trigger(self, trigger_type: str) -> list[Rule]:
        rows = self.conn.execute(
            "SELECT * FROM rules WHERE trigger_type = ? AND enabled = 1 ORDER BY created_at DESC",
            (trigger_type,),
        ).fetchall()
        return [Rule(**dict(r)) for r in rows]

    def update_rule(self, rule: Rule):
        now = datetime.now().isoformat()
        self.conn.execute(
            "UPDATE rules SET name=?, trigger_type=?, condition_json=?, action_json=?, enabled=?, updated_at=? WHERE id=?",
            (rule.name, rule.trigger_type, rule.condition_json, rule.action_json, 1 if rule.enabled else 0, now, rule.id),
        )
        self.conn.commit()

    def toggle_rule(self, rule_id: int, enabled: bool):
        self.conn.execute(
            "UPDATE rules SET enabled = ? WHERE id = ?",
            (1 if enabled else 0, rule_id),
        )
        self.conn.commit()

    def delete_rule(self, rule_id: int):
        self.conn.execute("DELETE FROM rules WHERE id = ?", (rule_id,))
        self.conn.commit()

    # ── Recurrence Rules ──

    def create_recurrence_rule(self, rule: RecurrenceRule) -> int:
        cur = self.conn.execute(
            "INSERT INTO recurrence_rules (task_id, recurrence_type, cron_expression, last_occurrence, next_occurrence, enabled, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (rule.task_id, rule.recurrence_type, rule.cron_expression, rule.last_occurrence, rule.next_occurrence, 1 if rule.enabled else 0, rule.created_at),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_all_recurrence_rules(self) -> list[RecurrenceRule]:
        rows = self.conn.execute("SELECT * FROM recurrence_rules WHERE enabled = 1 ORDER BY created_at DESC").fetchall()
        return [RecurrenceRule(**dict(r)) for r in rows]

    def get_recurrence_rule_for_task(self, task_id: int) -> Optional[RecurrenceRule]:
        row = self.conn.execute("SELECT * FROM recurrence_rules WHERE task_id = ?", (task_id,)).fetchone()
        return RecurrenceRule(**dict(row)) if row else None

    def update_recurrence_rule(self, rule: RecurrenceRule):
        self.conn.execute(
            "UPDATE recurrence_rules SET recurrence_type=?, cron_expression=?, last_occurrence=?, next_occurrence=?, enabled=? WHERE id=?",
            (rule.recurrence_type, rule.cron_expression, rule.last_occurrence, rule.next_occurrence, 1 if rule.enabled else 0, rule.id),
        )
        self.conn.commit()

    def delete_recurrence_rule(self, rule_id: int):
        self.conn.execute("DELETE FROM recurrence_rules WHERE id = ?", (rule_id,))
        self.conn.commit()

    # ── Notifications ──

    def create_notification(self, notification: Notification) -> int:
        cur = self.conn.execute(
            "INSERT INTO notifications (type, title, message, read, task_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (notification.type, notification.title, notification.message, 1 if notification.read else 0, notification.task_id, notification.created_at),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_unread_notifications_count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM notifications WHERE read = 0").fetchone()[0]

    def get_all_notifications(self, limit: int = 50) -> list[Notification]:
        rows = self.conn.execute("SELECT * FROM notifications ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [Notification(**dict(r)) for r in rows]

    def mark_notification_read(self, notification_id: int):
        self.conn.execute("UPDATE notifications SET read = 1 WHERE id = ?", (notification_id,))
        self.conn.commit()

    def mark_all_notifications_read(self):
        self.conn.execute("UPDATE notifications SET read = 1")
        self.conn.commit()

    def close(self):
        self.conn.close()
