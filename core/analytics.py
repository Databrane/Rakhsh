from datetime import datetime, timedelta
from core.database import DatabaseManager

class RakhshAnalytics:
    def __init__(self, db: DatabaseManager):
        self.db = db

    def get_weekly_chart_data(self, daily_target_minutes: int = 240) -> list[dict]:
        # استخراج آمار مطالعه واقعی ۷ روز گذشته برای رسم نمودار در داشبورد
        today = datetime.now().date()
        result = []
        with self.db._get_conn() as conn:
            for i in range(6, -1, -1):
                day = today - timedelta(days=i)
                day_str = day.strftime("%Y-%m-%d")
                row = conn.execute(
                    "SELECT COALESCE(SUM(duration_seconds), 0) as total FROM study_logs WHERE date = ?",
                    (day_str,)
                ).fetchone()
                rev = conn.execute(
                    "SELECT distraction_count FROM daily_reviews WHERE date = ?",
                    (day_str,)
                ).fetchone()
                mins = round(row["total"] / 60, 1)
                pct = min(100, round((mins / max(1, daily_target_minutes)) * 100))
                result.append({
                    "date": day_str,
                    "minutes": mins,
                    "target_pct": pct,
                    "distractions": rev["distraction_count"] if rev else 0
                })
        return result

    def get_app_breakdown(self) -> list[dict]:
        # تفکیک زمان مطالعه به ازای هر نرم افزار
        with self.db._get_conn() as conn:
            rows = conn.execute(
                "SELECT app_name, SUM(duration_seconds) as sec FROM study_logs GROUP BY app_name ORDER BY sec DESC LIMIT 6"
            ).fetchall()
            return [{"app": r["app_name"], "minutes": round(r["sec"] / 60, 1)} for r in rows]
