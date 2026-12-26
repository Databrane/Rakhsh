from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
import urllib.parse
import webbrowser

from ai_coach.brain import RakhshBrain
from core.analytics import RakhshAnalytics
from core.auto_planner import SmartAutoPlanner
from core.database import DatabaseManager
from core.interrogator import RakhshInterrogator
from core.monitor import SystemMonitor
from core.planner import RakhshPlanner
from core.profile_pet_manager import ProfileAndPetManager
from media_to_task.extractor import MediaTaskExtractor

db = DatabaseManager()
pm = ProfileAndPetManager(db)
config = pm.load_config()
monitor = SystemMonitor(config)
brain = RakhshBrain(config)
planner = RakhshPlanner(db)
auto_planner = SmartAutoPlanner(db, brain)
interrogator = RakhshInterrogator(config, db, brain)
analytics = RakhshAnalytics(db)
extractor = MediaTaskExtractor(config, db, brain)

STATE = {
    "checkin_due": False,
    "interrogation_active": False,
    "interrogation_data": {},
    "post_hour_roast": "",
    "distraction_streak": 0,
    "study_seconds_since_checkin": 0,
    "live_status": "در حال پایش هوشمند...",
    "current_window": ""
}

def guardian_loop():
    tick = 5
    while True:
        try:
            cfg = pm.load_config()
            monitor.config = cfg
            now = datetime.now()
            prof = cfg["active_profile"]
            goal = cfg["profiles"][prof]["goal"]
            checkin_limit = cfg.get("system", {}).get("checkin_interval_minutes", 45) * 60

            if interrogator.agreement_until and now < interrogator.agreement_until:
                rem = int((interrogator.agreement_until - now).total_seconds() // 60)
                STATE["live_status"] = f"مهلت توافق استراحت ({rem} دقیقه باقی مانده)"
                time.sleep(tick)
                continue
            elif interrogator.agreement_until and now >= interrogator.agreement_until:
                STATE["post_hour_roast"] = interrogator.trigger_post_hour_roast(goal)
                STATE["interrogation_active"] = True
                STATE["interrogation_data"] = {"step": 3, "question": STATE["post_hour_roast"], "finished": True}
                webbrowser.open("http://localhost:8585")

            sys_state = monitor.get_system_state()
            activity = monitor.classify_activity(sys_state)
            STATE["current_window"] = f"{sys_state.get('proc_name')} - {sys_state.get('title')}"

            if activity == "study":
                STATE["distraction_streak"] = 0
                STATE["study_seconds_since_checkin"] += tick
                STATE["live_status"] = f"مطالعه فعال: {sys_state.get('proc_name')}"
                with db._get_conn() as conn:
                    conn.execute(
                        "INSERT INTO study_logs (date, profile_name, category, app_name, window_title, duration_seconds) VALUES (?, ?, ?, ?, ?, ?)",
                        (now.strftime("%Y-%m-%d"), prof, "focus", sys_state.get("proc_name", ""), sys_state.get("title", ""), tick)
                    )
                    conn.execute("UPDATE pet_status SET xp = xp + 1, level = 1 + (xp / 3600), health = MIN(100, health + 1) WHERE id = 1")

                if STATE["study_seconds_since_checkin"] >= checkin_limit and not STATE["checkin_due"]:
                    STATE["checkin_due"] = True
                    STATE["study_seconds_since_checkin"] = 0
                    webbrowser.open("http://localhost:8585")

            elif activity == "idle":
                STATE["live_status"] = "کاربر بیکار است (توقف ثبت زمان)"
            else:
                STATE["distraction_streak"] += 1
                STATE["live_status"] = f"هشدار حواس پرتی ({STATE['distraction_streak']}/3)"
                if STATE["distraction_streak"] >= 3 and not STATE["interrogation_active"]:
                    if hasattr(db, "record_distraction"):
                        db.record_distraction()
                    STATE["interrogation_active"] = True
                    STATE["interrogation_data"] = interrogator.start_interrogation(goal, STATE["current_window"])
                    webbrowser.open("http://localhost:8585")
        except Exception as e:
            STATE["live_status"] = f"وضعیت: {e}"
        time.sleep(tick)

class RakhshHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, data: dict):
        try:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception:
            pass

    def do_GET(self):
        if self.path == "/api/state":
            cfg = pm.load_config()
            prof = cfg["active_profile"]
            target = cfg["profiles"][prof].get("daily_target_minutes", 240)
            self._send_json({
                "config": cfg,
                "summary": db.get_today_summary(),
                "pet": pm.get_pet_evolution(),
                "tasks": planner.get_tasks(),
                "draft_plan": auto_planner.draft_plan,
                "weekly_chart": analytics.get_weekly_chart_data(target),
                "checkin_due": STATE["checkin_due"],
                "interrogation_active": STATE["interrogation_active"],
                "interrogation_data": STATE["interrogation_data"],
                "live_status": STATE["live_status"]
            })
        else:
            try:
                content = Path("ui/index.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            except Exception:
                pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        cfg = pm.load_config()
        prof = cfg["active_profile"]
        goal = cfg["profiles"][prof]["goal"]

        if self.path == "/api/upload_media":
            try:
                fname = Path(urllib.parse.unquote(self.headers.get("X-Filename", "audio.mp4"))).name
                up = Path("temp_uploads")
                up.mkdir(exist_ok=True)
                fpath = up / fname
                fpath.write_bytes(self.rfile.read(length))
                res = extractor.process_media_to_tasks(str(fpath))
                if fpath.exists():
                    fpath.unlink()
                self._send_json({"ok": True, "count": len(res["tasks"]), "transcript": res["transcript"]})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)})
            return

        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}

        if self.path == "/api/checkin":
            STATE["checkin_due"] = False
            if body.get("confirmed"):
                with db._get_conn() as conn:
                    conn.execute("UPDATE pet_status SET xp = xp + 50, health = MIN(100, health + 5) WHERE id = 1")
                self._send_json({"ok": True})
            else:
                STATE["interrogation_active"] = True
                STATE["interrogation_data"] = interrogator.start_interrogation(goal, STATE["current_window"])
                self._send_json({"ok": True})
        elif self.path == "/api/test_checkin":
            STATE["checkin_due"] = True
            self._send_json({"ok": True})
        elif self.path == "/api/interrogate_reply":
            res = interrogator.submit_user_answer(body.get("reply", ""), goal)
            STATE["interrogation_data"] = res
            self._send_json(res)
        elif self.path == "/api/close_interrogation":
            STATE["interrogation_active"] = False
            STATE["distraction_streak"] = 0
            self._send_json({"ok": True})
        elif self.path == "/api/auto_plan":
            plan = auto_planner.generate_smart_plan(goal, body.get("scope", "daily"), body.get("feedback", ""))
            self._send_json({"plan": plan})
        elif self.path == "/api/approve_plan":
            c = auto_planner.approve_and_commit_plan(body.get("scope", "daily"))
            self._send_json({"ok": True, "count": c})
        elif self.path == "/api/boss_audit":
            summary = db.get_today_summary()
            res = auto_planner.boss_deadline_audit(goal, summary["study_minutes"])
            self._send_json(res)
        elif self.path == "/api/tasks":
            title = body["title"]
            if body.get("link"):
                title = f"{title} | {body['link']}"
            dl = (datetime.now() + timedelta(days=int(body.get("days", 1)))).strftime("%Y-%m-%d")
            planner.add_task(title, body.get("scope", "daily"), dl)
            self._send_json({"ok": True})
        elif self.path == "/api/complete":
            planner.mark_completed(int(body["id"]))
            self._send_json({"ok": True})
        elif self.path == "/api/review":
            summary = db.get_today_summary()
            res = brain.nightly_verdict_and_plan(summary, goal)
            for t in res.get("tomorrow_tasks", []):
                tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
                planner.add_task(t, "daily", tomorrow)
            self._send_json(res)
        elif self.path == "/api/extract":
            tasks = brain.extract_tasks_from_text(body.get("text", ""))
            for item in tasks:
                dl = (datetime.now() + timedelta(days=int(item.get("deadline_days", 3)))).strftime("%Y-%m-%d")
                planner.add_task(item.get("title", "تسک جدید"), "weekly", dl, int(item.get("estimated_minutes", 60)))
            self._send_json({"ok": True, "count": len(tasks)})
        elif self.path == "/api/profile_switch":
            cfg["active_profile"] = body["profile"]
            pm.save_config(cfg)
            self._send_json({"ok": True})
        elif self.path == "/api/profile_create":
            pm.create_or_update_profile(body["key"], body["label"], body["goal"], body["personality"], body["target"])
            self._send_json({"ok": True})
        elif self.path == "/api/list_modify":
            pm.modify_list_item(body["list_type"], body["item"], body["action"])
            self._send_json({"ok": True})
        elif self.path == "/api/pet_buy":
            self._send_json(pm.buy_pet_item(body["item"]))

if __name__ == "__main__":
    threading.Thread(target=guardian_loop, daemon=True).start()
    print("🐎 رخش (Rakhsh OS) نسخه کامل فعال شد: http://localhost:8585")
    webbrowser.open("http://localhost:8585")
    ThreadingHTTPServer(("0.0.0.0", 8585), RakhshHandler).serve_forever()
