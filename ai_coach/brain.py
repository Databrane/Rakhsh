import json
import subprocess
import urllib.request
from pathlib import Path

PERSONALITY_PROMPTS = {
    "strict_boss": "تو یک کارفرمای بسیار جدی، نتیجه گرا و سخت گیر هستی که فقط خروجی و پایبندی به ددلاین برایش مهم است و هیچ بهانه ای را نمی پذیرد.",
    "stoic_philosopher": "تو یک فیلسوف رواقی عمیق هستی که درباره ارزش گذرای عمر، کنترل ذهن و ساختن سرنوشت با جملات عمیق و بیدارکننده صحبت می کنی.",
    "roast_friend": "تو یک رفیق صمیمی اما بی رحم و طناز هستی که اگر کاربر کم کاری کند با طنز تلخ و کوبنده دیسش می کنی تا غیرتش بجوشد و برگردد سر کار.",
    "psychologist": "تو یک روانشناس بالینی و متخصص رفتارشناسی هستی که ریشه اهمال کاری و ترس کاربر را با سوالات دقیق و هوشمندانه می شکافی."
}

class RakhshBrain:
    def __init__(self, config: dict):
        self.config = config
        ollama_cfg = config.get("ollama", {})
        self.base_url = self._resolve_ollama_url(ollama_cfg.get("base_url", "http://localhost:11434"))
        self.fast_model = ollama_cfg.get("fast_model", "qwen2.5-coder:7b")
        self.coach_model = ollama_cfg.get("coach_model", "gemma3:12b")

    def _resolve_ollama_url(self, default_url: str) -> str:
        """اگر داخل WSL باشیم و Ollama روی ویندوز باشد، آدرس هاست ویندوز را خودکار پیدا می‌کند"""
        try:
            urllib.request.urlopen(f"{default_url}/api/tags", timeout=1.5)
            return default_url
        except Exception:
            try:
                win_ip = subprocess.check_output(
                    "ip route show | grep -i default | awk '{ print $3}'", shell=True
                ).decode().strip()
                wsl_url = f"http://{win_ip}:11434"
                urllib.request.urlopen(f"{wsl_url}/api/tags", timeout=1.5)
                return wsl_url
            except Exception:
                return default_url

    def _ask_ollama(self, model: str, prompt: str, system: str, json_mode: bool = False, keep_alive: str = "0") -> str:
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": model,
            "prompt": prompt,
            "system": system,
            "stream": False,
            "keep_alive": keep_alive,
            "options": {"temperature": 0.75}
        }
        if json_mode:
            payload["format"] = "json"

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data.get("response", "").strip()
        except Exception as e:
            return f"[خطا در ارتباط با Ollama ({self.base_url}): {e}]"

    def challenge_refusal(self, goal: str, distraction_app: str) -> str:
        """بازخواست فلسفی و کارفرمایی در لحظه رد کردن مطالعه"""
        sys_prompt = (
            "تو «رخش» هستی؛ ترکیبی از یک فیلسوف رواقی عمیق و یک کارفرمای سخت‌گیر و دلسوز. "
            "کاربر به جای مطالعه، سراغ حواس‌پرتی رفته و مطالعه را رد کرده است. "
            "به زبان فارسی محاوره‌ای اما کوبنده و تامل‌برانگیز، در حداکثر ۳ جمله کوتاه از او بازخواست کن "
            "و بپرس چرا آینده‌اش را برای سرگرمی ارزان می‌فروشد؟"
        )
        prompt = f"هدف اصلی کاربر: {goal}\nپنجره حواس‌پرتی فعلی: {distraction_app}"
        return self._ask_ollama(self.coach_model, prompt, sys_prompt, keep_alive="1m")

    def nightly_verdict_and_plan(self, summary: dict, goal: str) -> dict:
        """گزارش آخر شب: دیس کردن در صورت کم‌کاری یا تشویق در صورت پایبندی + برنامه فردا"""
        sys_prompt = (
            "تو «رخش» مربی عملکرد و کارفرمای سخت‌گیر کاربر هستی. آمار امروز را ببین. "
            "اگر ساعت مطالعه از هدف کمتر بود یا حواس‌پرتی زیاد داشت، بدون تعارف و با طنز تلخ دیسش کن تا به خودش بیاید. "
            "اگر عالی بود، تحسینش کن. خروجی را فقط به صورت JSON با دو کلید برگردان: "
            "'verdict' (متن فارسی دیس یا تشویق) و 'tomorrow_tasks' (آرایه‌ای از ۳ عنوان تسک فارسی برای فردا)."
        )
        prompt = f"هدف: {goal}\nآمار امروز: {json.dumps(summary, ensure_ascii=False)}"
        raw = self._ask_ollama(self.coach_model, prompt, sys_prompt, json_mode=True, keep_alive="0")
        try:
            return json.loads(raw)
        except Exception:
            return {"verdict": raw, "tomorrow_tasks": ["جبران مطالعه عقب‌مانده", "تمرین کدنویسی عمیق", "مرور نکات کلیدی"]}

    def extract_tasks_from_text(self, transcript: str) -> list[dict]:
        """تبدیل متن مصاحبه، جلسه یا فیلم به وظایف و ددلاین مشخص"""
        sys_prompt = (
            "متن زیر یک گفتگو، جلسه یا فیلم آموزشی است. تمام وظایف، تمرین‌ها و کارهایی که باید انجام شوند را استخراج کن. "
            "خروجی را فقط به صورت JSON با کلید 'tasks' برگردان که هر آیتم شامل: "
            "'title' (عنوان فارسی وظیفه)، 'deadline_days' (تعداد روز فرصت به عدد صحیح) و 'estimated_minutes' (زمان تخمینی به دقیقه) باشد."
        )
        raw = self._ask_ollama(self.fast_model, transcript, sys_prompt, json_mode=True, keep_alive="0")
        try:
            return json.loads(raw).get("tasks", [])
        except Exception:
            return []

if __name__ == "__main__":
    cfg = json.loads(Path("config.json").read_text(encoding="utf-8"))
    brain = RakhshBrain(cfg)
    print("🔗 آدرس فعال Ollama:", brain.base_url)
    print("\n🔥 تست چالش فلسفی و کارفرمایی رخش:")
    print(brain.challenge_refusal("تسلط بر پایتون و یادگیری ماشین", "chrome.exe - YouTube"))

    print("\n📋 تست تبدیل متن گفتگو به تسک و ددلاین:")
    sample_text = "در این جلسه قرار شد تا ۳ روز آینده API ثبت‌نام کاربران رو بنویسیم که حدود ۲ ساعت وقت می‌بره و تا هفته بعد هم داکیومنت پروژه رو کامل کنیم."
    print(brain.extract_tasks_from_text(sample_text))
