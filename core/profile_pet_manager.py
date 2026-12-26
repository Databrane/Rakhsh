import json
from pathlib import Path
from core.database import DatabaseManager

CONFIG_PATH = Path("config.json")

class ProfileAndPetManager:
    def __init__(self, db: DatabaseManager):
        self.db = db

    def load_config(self) -> dict:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    def save_config(self, cfg: dict) -> None:
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")

    def create_or_update_profile(self, key: str, label: str, goal: str, personality: str, target_minutes: int) -> dict:
        cfg = self.load_config()
        base_apps = cfg["profiles"].get(cfg["active_profile"], {}).get("allowed_apps", ["code.exe", "obsidian.exe"])
        cfg["profiles"][key] = {
            "label": label,
            "goal": goal,
            "personality": personality,
            "daily_target_minutes": int(target_minutes),
            "allowed_apps": base_apps
        }
        cfg["active_profile"] = key
        self.save_config(cfg)
        return cfg

    def modify_list_item(self, list_type: str, item: str, action: str = "add") -> dict:
        # افزودن یا حذف برنامه مجاز، سایت حواس پرتی یا بازی ممنوعه
        cfg = self.load_config()
        item_clean = item.strip().lower()
        if not item_clean:
            return cfg

        if list_type == "allowed_apps":
            prof = cfg["active_profile"]
            apps = cfg["profiles"][prof]["allowed_apps"]
            if action == "add" and item_clean not in [a.lower() for a in apps]:
                apps.append(item_clean)
            elif action == "remove":
                cfg["profiles"][prof]["allowed_apps"] = [a for a in apps if a.lower() != item_clean]
        elif list_type in ("distraction_keywords", "blocked_games"):
            target_list = cfg.setdefault(list_type, [])
            if action == "add" and item_clean not in [x.lower() for x in target_list]:
                target_list.append(item_clean)
            elif action == "remove":
                cfg[list_type] = [x for x in target_list if x.lower() != item_clean]

        self.save_config(cfg)
        return cfg

    def get_pet_evolution(self) -> dict:
        # محاسبه مرحله تکامل رخش بر اساس سطح و سلامت
        with self.db._get_conn() as conn:
            pet = dict(conn.execute("SELECT * FROM pet_status WHERE id = 1").fetchone())

        lvl = pet.get("level", 1)
        hp = pet.get("health", 100)

        if hp < 30:
            stage = "رخشِ زخمی و خسته (نیازمند مطالعه فوری برای مداوا)"
            badge = "🩹"
        elif lvl < 5:
            stage = "رخشِ کره (آغاز سفر یادگیری)"
            badge = "🐴"
        elif lvl < 15:
            stage = "رخشِ تیزرو (مرزبان تمرکز)"
            badge = "🐎"
        elif lvl < 30:
            stage = "رخشِ زره‌پوش (جنگجوی نظم)"
            badge = "🛡️"
        else:
            stage = "رخشِ افسانه‌ای (اسطوره اراده)"
            badge = "👑"

        pet["stage_title"] = stage
        pet["stage_badge"] = badge
        return pet

    def buy_pet_item(self, item_code: str) -> dict:
        # خرید تجهیزات و تغذیه رخش با امتیاز مطالعه (XP)
        costs = {"golden_apple": 300, "steel_armor": 900, "fire_horseshoe": 1500}
        cost = costs.get(item_code, 300)

        with self.db._get_conn() as conn:
            pet = dict(conn.execute("SELECT * FROM pet_status WHERE id = 1").fetchone())
            if pet["xp"] < cost:
                return {"ok": False, "message": f"امتیاز XP کافی نیست! (نیاز به {cost} XP داری)"}

            new_xp = pet["xp"] - cost
            new_hp = min(100, pet["health"] + 25) if item_code == "golden_apple" else pet["health"]
            new_theme = item_code if item_code != "golden_apple" else pet["theme"]

            conn.execute(
                "UPDATE pet_status SET xp = ?, health = ?, theme = ?, mood = 'legendary' WHERE id = 1",
                (new_xp, new_hp, new_theme)
            )
        return {"ok": True, "message": "تجهیزات با موفقیت برای رخش فعال شد!"}
