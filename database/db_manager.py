import sqlite3
import os
from datetime import datetime, date
from typing import Optional

from database.models import Project, Task, Tag, TaskTag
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
            "INSERT INTO tasks (project_id, title, description, priority, status, due_date, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (task.project_id, task.title, task.description, task.priority, task.status, task.due_date, now, now),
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
            "UPDATE tasks SET project_id=?, title=?, description=?, priority=?, status=?, due_date=?, updated_at=? WHERE id=?",
            (task.project_id, task.title, task.description, task.priority, task.status, task.due_date, now, task.id),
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

    def get_tasks_by_date_range(self, start_date: str, end_date: str) -> list[Task]:
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE due_date >= ? AND due_date <= ? ORDER BY due_date, priority DESC",
            (start_date, end_date),
        ).fetchall()
        return [Task(**dict(r)) for r in rows]

    def get_completed_tasks_by_date_range(self, start_date: str, end_date: str) -> list[Task]:
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE status = ? AND updated_at >= ? AND updated_at <= ? ORDER BY updated_at",
            (TaskStatus.DONE.value, start_date, end_date),
        ).fetchall()
        return [Task(**dict(r)) for r in rows]

    def get_completion_trend_weekly(self, weeks: int = 4) -> list[dict]:
        from datetime import timedelta
        trends = []
        today = date.today()
        for i in range(weeks - 1, -1, -1):
            week_end = today - timedelta(days=i * 7)
            week_start = week_end - timedelta(days=6)
            count = self.conn.execute(
                "SELECT COUNT(*) FROM tasks WHERE status = ? AND date(updated_at) >= ? AND date(updated_at) <= ?",
                (TaskStatus.DONE.value, week_start.isoformat(), week_end.isoformat()),
            ).fetchone()[0]
            trends.append({
                "label": f"{week_start.strftime('%m/%d')}-{week_end.strftime('%m/%d')}",
                "count": count,
                "start": week_start.isoformat(),
                "end": week_end.isoformat(),
            })
        return trends

    def get_completion_trend_monthly(self, months: int = 6) -> list[dict]:
        from datetime import timedelta
        trends = []
        today = date.today()
        for i in range(months - 1, -1, -1):
            month_date = today - timedelta(days=i * 30)
            month_start = month_date.replace(day=1)
            if month_date.month == 12:
                month_end = month_date.replace(day=31)
            else:
                next_month = month_date.replace(month=month_date.month + 1, day=1)
                month_end = next_month - timedelta(days=1)
            count = self.conn.execute(
                "SELECT COUNT(*) FROM tasks WHERE status = ? AND date(updated_at) >= ? AND date(updated_at) <= ?",
                (TaskStatus.DONE.value, month_start.isoformat(), month_end.isoformat()),
            ).fetchone()[0]
            trends.append({
                "label": month_date.strftime("%Y-%m"),
                "count": count,
                "start": month_start.isoformat(),
                "end": month_end.isoformat(),
            })
        return trends

    def get_project_task_distribution(self) -> list[dict]:
        projects = self.get_all_projects()
        distribution = []
        for project in projects:
            count = self.conn.execute(
                "SELECT COUNT(*) FROM tasks WHERE project_id = ?", (project.id,)
            ).fetchone()[0]
            if count > 0:
                distribution.append({
                    "name": project.name,
                    "count": count,
                    "color": project.color,
                })
        no_project_count = self.conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE project_id IS NULL"
        ).fetchone()[0]
        if no_project_count > 0:
            distribution.append({
                "name": "未分类",
                "count": no_project_count,
                "color": "#9e9e9e",
            })
        return distribution

    def get_priority_distribution(self) -> list[dict]:
        from utils.constants import TaskPriority
        distribution = []
        for priority in TaskPriority:
            count = self.conn.execute(
                "SELECT COUNT(*) FROM tasks WHERE priority = ?", (priority.value,)
            ).fetchone()[0]
            distribution.append({
                "name": priority.display_name,
                "count": count,
                "color": priority.color,
                "value": priority.value,
            })
        return distribution

    def get_overdue_statistics(self, start_date: str | None = None, end_date: str | None = None) -> dict:
        today = date.today().isoformat()
        query = "SELECT COUNT(*) FROM tasks WHERE due_date < ? AND status NOT IN (?, ?)"
        params = [today, TaskStatus.DONE.value, TaskStatus.ARCHIVED.value]
        if start_date:
            query += " AND due_date >= ?"
            params.append(start_date)
        if end_date:
            query += " AND due_date <= ?"
            params.append(end_date)
        overdue_count = self.conn.execute(query, params).fetchone()[0]
        total_query = "SELECT COUNT(*) FROM tasks WHERE 1=1"
        total_params = []
        if start_date:
            total_query += " AND due_date >= ?"
            total_params.append(start_date)
        if end_date:
            total_query += " AND due_date <= ?"
            total_params.append(end_date)
        total_count = self.conn.execute(total_query, total_params).fetchone()[0]
        rate = (overdue_count / total_count * 100) if total_count > 0 else 0
        return {
            "overdue_count": overdue_count,
            "total_count": total_count,
            "rate": round(rate, 1),
        }

    def get_status_distribution(self, start_date: str | None = None, end_date: str | None = None) -> list[dict]:
        distribution = []
        for status in TaskStatus:
            query = "SELECT COUNT(*) FROM tasks WHERE status = ?"
            params = [status.value]
            if start_date:
                query += " AND due_date >= ?"
                params.append(start_date)
            if end_date:
                query += " AND due_date <= ?"
                params.append(end_date)
            count = self.conn.execute(query, params).fetchone()[0]
            distribution.append({
                "name": status.display_name,
                "count": count,
                "value": status.value,
            })
        return distribution

    def close(self):
        self.conn.close()
