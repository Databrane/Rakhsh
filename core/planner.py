from datetime import datetime
from core.database import DatabaseManager

class RakhshPlanner:
    def __init__(self, db: DatabaseManager):
        self.db = db

    def add_task(self, title: str, scope: str = "daily", deadline: str = "", estimated_minutes: int = 60) -> None:
        if not deadline:
            deadline = datetime.now().strftime("%Y-%m-%d")
        with self.db._get_conn() as conn:
            conn.execute(
                "INSERT INTO planner_tasks (title, scope, source, deadline, estimated_minutes, status) VALUES (?, ?, ?, ?, ?, ?)",
                (title, scope, "manual", deadline, estimated_minutes, "pending")
            )

    def get_tasks(self, scope: str | None = None) -> list[dict]:
        with self.db._get_conn() as conn:
            if scope:
                rows = conn.execute("SELECT * FROM planner_tasks WHERE scope = ? ORDER BY deadline ASC, id DESC", (scope,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM planner_tasks ORDER BY deadline ASC, id DESC").fetchall()
            return [dict(r) for r in rows]

    def get_overdue_tasks(self) -> list[dict]:
        today = datetime.now().strftime("%Y-%m-%d")
        with self.db._get_conn() as conn:
            rows = conn.execute("SELECT * FROM planner_tasks WHERE status IN ('pending', 'in_progress') AND deadline < ?", (today,)).fetchall()
            return [dict(r) for r in rows]

    def mark_completed(self, task_id: int) -> None:
        with self.db._get_conn() as conn:
            conn.execute("UPDATE planner_tasks SET status = 'completed', completed_minutes = estimated_minutes WHERE id = ?", (task_id,))
