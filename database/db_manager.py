import sqlite3
import os
from datetime import datetime, date, timedelta
from typing import Optional, Dict, List, Any

from database.models import Project, Task, Tag, TaskTag
from utils.constants import DB_NAME, TaskStatus, TaskPriority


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

    def get_tasks_by_date_range(self, start_date: str, end_date: str) -> List[Task]:
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE created_at >= ? AND created_at <= ? ORDER BY created_at",
            (start_date + "T00:00:00", end_date + "T23:59:59"),
        ).fetchall()
        return [Task(**dict(r)) for r in rows]

    def get_task_completion_trend(self, period: str = "weekly") -> List[Dict[str, Any]]:
        if period == "weekly":
            date_format = "%Y-%W"
        else:
            date_format = "%Y-%m"
        
        rows = self.conn.execute(f"""
            SELECT 
                strftime('{date_format}', updated_at) as period,
                COUNT(*) as total,
                SUM(CASE WHEN status = 'DONE' THEN 1 ELSE 0 END) as completed
            FROM tasks 
            GROUP BY period
            ORDER BY period
        """).fetchall()
        return [{"period": r[0], "total": r[1], "completed": r[2]} for r in rows]

    def get_tasks_by_project(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute("""
            SELECT 
                p.id, p.name, p.color,
                COUNT(t.id) as task_count
            FROM projects p
            LEFT JOIN tasks t ON p.id = t.project_id
            GROUP BY p.id, p.name, p.color
            ORDER BY task_count DESC
        """).fetchall()
        return [
            {"id": r[0], "name": r[1], "color": r[2], "count": r[3]}
            for r in rows if r[3] > 0
        ]

    def get_tasks_by_priority(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute("""
            SELECT priority, COUNT(*) as count
            FROM tasks
            GROUP BY priority
            ORDER BY priority DESC
        """).fetchall()
        result = []
        for r in rows:
            try:
                priority = TaskPriority(r[0])
                result.append({
                    "priority": priority.display_name,
                    "color": priority.color,
                    "count": r[1]
                })
            except ValueError:
                continue
        return result

    def get_overdue_statistics(self) -> Dict[str, Any]:
        today = date.today().isoformat()
        total = self.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        overdue = self.conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE due_date < ? AND status NOT IN (?, ?)",
            (today, TaskStatus.DONE.value, TaskStatus.ARCHIVED.value),
        ).fetchone()[0]
        rate = (overdue / total * 100) if total > 0 else 0
        return {
            "total": total,
            "overdue": overdue,
            "rate": round(rate, 2),
            "on_time": total - overdue
        }

    def get_completion_rate(self) -> Dict[str, Any]:
        total = self.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        done = self.conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE status = ?", (TaskStatus.DONE.value,)
        ).fetchone()[0]
        rate = (done / total * 100) if total > 0 else 0
        return {
            "total": total,
            "completed": done,
            "rate": round(rate, 2),
            "pending": total - done
        }

    def get_this_week_range(self) -> tuple[str, str]:
        today = date.today()
        start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=6)
        return start.isoformat(), end.isoformat()

    def get_this_month_range(self) -> tuple[str, str]:
        today = date.today()
        start = date(today.year, today.month, 1)
        if today.month == 12:
            end = date(today.year + 1, 1, 1) - timedelta(days=1)
        else:
            end = date(today.year, today.month + 1, 1) - timedelta(days=1)
        return start.isoformat(), end.isoformat()

    def close(self):
        self.conn.close()
