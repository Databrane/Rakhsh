import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "rakhsh.db"

class DatabaseManager:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_db(self) -> None:
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS study_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    profile_name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    app_name TEXT NOT NULL,
                    window_title TEXT,
                    duration_seconds INTEGER NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS planner_tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    scope TEXT CHECK(scope IN ('daily', 'weekly', 'yearly')) DEFAULT 'daily',
                    source TEXT DEFAULT 'manual',
                    deadline TEXT,
                    estimated_minutes INTEGER DEFAULT 60,
                    completed_minutes INTEGER DEFAULT 0,
                    status TEXT CHECK(status IN ('pending', 'in_progress', 'completed', 'missed')) DEFAULT 'pending',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS pet_status (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    name TEXT DEFAULT 'رخش',
                    theme TEXT DEFAULT 'mythical_horse',
                    level INTEGER DEFAULT 1,
                    xp INTEGER DEFAULT 0,
                    health INTEGER DEFAULT 100,
                    mood TEXT DEFAULT 'focused',
                    last_active_date TEXT
                )
            """)
            conn.execute("""
                INSERT OR IGNORE INTO pet_status (id, last_active_date)
                VALUES (1, ?)
            """, (datetime.now().strftime("%Y-%m-%d"),))
            conn.execute("""
                CREATE TABLE IF NOT EXISTS daily_reviews (
                    date TEXT PRIMARY KEY,
                    distraction_count INTEGER DEFAULT 0,
                    rest_agreements_count INTEGER DEFAULT 0,
                    ai_verdict TEXT,
                    user_reason TEXT
                )
            """)

    def get_today_summary(self) -> dict:
        today = datetime.now().strftime("%Y-%m-%d")
        with self._get_conn() as conn:
            study_row = conn.execute(
                "SELECT COALESCE(SUM(duration_seconds), 0) as total FROM study_logs WHERE date = ?",
                (today,)
            ).fetchone()
            pet_row = conn.execute("SELECT * FROM pet_status WHERE id = 1").fetchone()
            return {
                "date": today,
                "study_minutes": round(study_row["total"] / 60, 1),
                "pet": dict(pet_row) if pet_row else {}
            }

if __name__ == "__main__":
    db = DatabaseManager()
    print("✅ دیتابیس رخش با موفقیت ساخته شد!")
    print("📊 وضعیت اولیه:", db.get_today_summary())
