from datetime import datetime, timedelta
from pathlib import Path
from ai_coach.brain import RakhshBrain
from core.database import DatabaseManager

class MediaTaskExtractor:
    def __init__(self, config: dict, db: DatabaseManager, brain: RakhshBrain):
        self.config = config
        self.db = db
        self.brain = brain

    def transcribe_media(self, file_path: str, model_size: str = "base") -> str:
        # تبدیل فایل صوتی یا ویدیویی به متن با استفاده از faster-whisper (کاملا آفلاین)
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            raise RuntimeError("کتابخانه faster-whisper نصب نیست. در ترمینال بزنید: pip install faster-whisper")

        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"فایل پیدا نشد: {file_path}")

        model = WhisperModel(model_size, device="cpu", compute_type="int8")
        segments, _ = model.transcribe(str(path), beam_size=5)
        return " ".join(seg.text.strip() for seg in segments)

    def process_media_to_tasks(self, file_path: str) -> dict:
        # فایل ویدیو/صوت -> متن کامل -> استخراج تسک و ددلاین -> ذخیره در دیتابیس
        transcript = self.transcribe_media(file_path)
        if not transcript.strip():
            return {"transcript": "", "tasks": []}

        extracted_tasks = self.brain.extract_tasks_from_text(transcript)
        saved_tasks = []

        with self.db._get_conn() as conn:
            for item in extracted_tasks:
                title = item.get("title", "وظیفه استخراج شده")
                days = int(item.get("deadline_days", 3))
                est_min = int(item.get("estimated_minutes", 60))
                deadline_date = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")

                conn.execute(
                    "INSERT INTO planner_tasks (title, scope, source, deadline, estimated_minutes, status) VALUES (?, ?, ?, ?, ?, ?)",
                    (title, "weekly", f"media:{Path(file_path).name}", deadline_date, est_min, "pending")
                )

                saved_tasks.append({
                    "title": title,
                    "deadline": deadline_date,
                    "estimated_minutes": est_min
                })

        return {"transcript": transcript, "tasks": saved_tasks}
