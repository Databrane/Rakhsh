from datetime import datetime, timedelta
import json
from ai_coach.brain import RakhshBrain
from core.database import DatabaseManager

class RakhshInterrogator:
    def __init__(self, config: dict, db: DatabaseManager, brain: RakhshBrain):
        self.config = config
        self.db = db
        self.brain = brain
        self.step = 0
        self.dialogue_history = []
        self.agreement_until = None
        self.post_agreement_mode = False

    def start_interrogation(self, goal: str, current_app: str) -> dict:
        # شروع بازجویی تمام صفحه وقتی کاربر مطالعه را رد می کند
        self.step = 1
        self.dialogue_history = []
        sys_prompt = (
            "تو «رخش» هستی؛ ترکیبی از یک فیلسوف رواقی و روانشناس رفتاری. "
            "کاربر مطالعه را رد کرده است. در مرحله اول بازجویی، در حداکثر ۳ جمله کوتاه و کوبنده از او بپرس "
            "که آیا از عاقبت این انتخاب خبر دارد و چرا الان از هدفش فرار می کند؟ منتظر پاسخ او بمان."
        )
        q1 = self.brain._ask_ollama(
            self.brain.coach_model,
            f"هدف کاربر: {goal} | برنامه فعلی: {current_app}",
            sys_prompt,
            keep_alive="3m"
        )
        self.dialogue_history.append({"role": "ai", "text": q1})
        return {"step": self.step, "question": q1, "finished": False}

    def submit_user_answer(self, user_reply: str, goal: str) -> dict:
        # دریافت پاسخ کاربر و رفتن به مرحله بعدی بازجویی
        self.dialogue_history.append({"role": "user", "text": user_reply})
        self.step += 1

        history_text = "\n".join([f"{m['role']}: {m['text']}" for m in self.dialogue_history])

        if self.step == 2:
            sys_prompt = (
                "تو روانشناس متخصص اهمال کاری هستی. بهانه ای که کاربر در پیام قبلی آورد را تحلیل کن، "
                "دستش را رو کن و یک سوال چالشی عمیق درباره آینده اش بپرس (حداکثر ۳ جمله)."
            )
            q2 = self.brain._ask_ollama(self.brain.coach_model, f"هدف: {goal}\nتاریخچه گفتگو:\n{history_text}", sys_prompt, keep_alive="3m")
            self.dialogue_history.append({"role": "ai", "text": q2})
            return {"step": self.step, "question": q2, "finished": False}

        # مرحله ۳: ثبت عدم پایبندی و دادن ۱ ساعت مهلت با پیگیری شدید بعدی
        today = datetime.now().strftime("%Y-%m-%d")
        with self.db._get_conn() as conn:
            conn.execute(
                "INSERT INTO daily_reviews (date, distraction_count, rest_agreements_count, user_reason) VALUES (?, 1, 1, ?) ON CONFLICT(date) DO UPDATE SET rest_agreements_count = rest_agreements_count + 1, user_reason = COALESCE(user_reason, '') || ' | ' || ?",
                (today, user_reply, user_reply)
            )
            conn.execute("UPDATE pet_status SET health = MAX(0, health - 10), mood = 'broken' WHERE id = 1")

        self.agreement_until = datetime.now() + timedelta(hours=1)
        self.post_agreement_mode = True
        final_msg = (
            "ثبت شد! امروز به برنامه ات پایبند نبودی و سلامت رخش افت کرد. "
            "الان ۱ ساعت کامل به تو اجازه می دهم هر کاری می خواهی بکنی، اما سر دقیقه ۶۰ دوباره سراغت می آیم!"
        )
        return {"step": 3, "question": final_msg, "finished": True}

    def trigger_post_hour_roast(self, goal: str) -> str:
        # بازخواست و ایجاد عذاب وجدان منطقی دقیقا ۱ ساعت بعد از توافق
        self.post_agreement_mode = False
        self.agreement_until = None
        history_text = "\n".join([f"{m['role']}: {m['text']}" for m in self.dialogue_history])
        sys_prompt = (
            "تو یک کارفرمای سخت گیر و مربی بی رحم هستی. یک ساعت پیش کاربر بهانه آورد و مطالعه را رها کرد تا استراحت کند. "
            "الان یک ساعت گذشته است. با یادآوری بهانه های خودش و هدفی که دارد، طوری با او حرف بزن که دچار عذاب وجدان سازنده شود و فورا برگردد سر کار (حداکثر ۴ جمله)."
        )
        return self.brain._ask_ollama(self.brain.coach_model, f"هدف: {goal}\nبهانه های قبلی کاربر:\n{history_text}", sys_prompt, keep_alive="0")
