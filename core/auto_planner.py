from datetime import datetime, timedelta
import json
from ai_coach.brain import RakhshBrain
from core.database import DatabaseManager

class SmartAutoPlanner:
    def __init__(self, db: DatabaseManager, brain: RakhshBrain):
        self.db = db
        self.brain = brain
        self.draft_plan = []

    def generate_smart_plan(self, goal: str, scope: str = "daily", user_feedback: str = "") -> list[dict]:
        # تولید یا اصلاح خودکار برنامه روزانه، هفتگی یا سالانه بدون درگیر کردن کاربر
        scope_fa = {"daily": "روزانه (امروز و فردا)", "weekly": "هفتگی (۷ روز آینده)", "yearly": "سالانه (نقشه راه کلان)"}.get(scope, "روزانه")
        prev_draft = json.dumps(self.draft_plan, ensure_ascii=False) if self.draft_plan else "ندارد"

        sys_prompt = (
            "تو یک طراح برنامه آموزشی و کارفرمای دقیق هستی. بر اساس هدف کاربر، یک برنامه عملیاتی دقیق بساز. "
            "اگر کاربر بازخورد یا اصلاحی داده بود، پیش نویس قبلی را دقیقا طبق نظر او اصلاح کن. "
            "خروجی را فقط به صورت JSON با کلید 'plan' برگردان که آرایه ای از ۳ تا ۵ تسک است و هر آیتم دارای: "
            "'title' (عنوان دقیق فارسی)، 'deadline_days' (تعداد روز فرصت به عدد صحیح) و 'estimated_minutes' (زمان تخمینی به دقیقه) باشد."
        )
        prompt = (
            f"هدف اصلی: {goal}\n"
            f"بازه برنامه: {scope_fa}\n"
            f"پیش نویس قبلی: {prev_draft}\n"
            f"نظر و اصلاحیه کاربر (چه چیزی کم دارد؟): {user_feedback if user_feedback else 'تولید اولیه'}"
        )
        raw = self.brain._ask_ollama(self.brain.coach_model, prompt, sys_prompt, json_mode=True, keep_alive="2m")
        try:
            self.draft_plan = json.loads(raw).get("plan", [])
        except Exception:
            self.draft_plan = [{"title": f"مطالعه عمیق در راستای {goal}", "deadline_days": 1, "estimated_minutes": 90}]
        return self.draft_plan

    def approve_and_commit_plan(self, scope: str = "daily") -> int:
        # تایید نهایی برنامه پیشنهادی توسط کاربر و ثبت خودکار در دیتابیس
        count = 0
        with self.db._get_conn() as conn:
            for item in self.draft_plan:
                title = item.get("title", "وظیفه برنامه ریزی شده")
                days = int(item.get("deadline_days", 1))
                est = int(item.get("estimated_minutes", 60))
                dl = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
                conn.execute(
                    "INSERT INTO planner_tasks (title, scope, source, deadline, estimated_minutes, status) VALUES (?, ?, ?, ?, ?, ?)",
                    (title, scope, "ai_auto_planner", dl, est, "pending")
                )
                count += 1
        self.draft_plan = []
        return count

    def boss_deadline_audit(self, goal: str, today_study_minutes: float) -> dict:
        # ممیزی کارفرمایی: بررسی ددلاین های گذشته و مقایسه حجم یادگیری با زمان باقی مانده
        today = datetime.now().strftime("%Y-%m-%d")
        with self.db._get_conn() as conn:
            overdue = [dict(r) for r in conn.execute(
                "SELECT title, deadline, estimated_minutes FROM planner_tasks WHERE status != 'completed' AND deadline < ?",
                (today,)
            ).fetchall()]
            upcoming = [dict(r) for r in conn.execute(
                "SELECT title, deadline, estimated_minutes FROM planner_tasks WHERE status != 'completed' AND deadline >= ?",
                (today,)
            ).fetchall()]

        if not overdue and not upcoming:
            return {"has_warning": False, "message": ""}

        sys_prompt = (
            "تو یک کارفرمای بسیار جدی، نتیجه گرا و بدون تعارف هستی. "
            "لیست تسک های عقب افتاده (Overdue) و تسک های پیش رو را با میزان مطالعه امروز مقایسه کن. "
            "اگر تسک عقب افتاده دارد یا با این سرعت مطالعه قطعا به ددلاین های آینده نمی رسد، "
            "مثل یک کارفرما یقه اش را بگیر، حساب کتاب زمان را جلویش بگذار و بپرس چرا انجام نشده است (حداکثر ۴ جمله کوبنده)."
        )
        prompt = (
            f"هدف: {goal}\n"
            f"مطالعه مفید امروز: {today_study_minutes} دقیقه\n"
            f"تسک های ددلاین گذشته: {json.dumps(overdue, ensure_ascii=False)}\n"
            f"تسک های در جریان: {json.dumps(upcoming, ensure_ascii=False)}"
        )
        msg = self.brain._ask_ollama(self.brain.coach_model, prompt, sys_prompt, keep_alive="0")
        return {"has_warning": bool(overdue or len(upcoming) > 2), "overdue_count": len(overdue), "message": msg}
