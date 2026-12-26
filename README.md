<div align="center">

# 🐎 Rakhsh | رخش
### Local-First AI Focus Guardian, Behavioral Coach & Adaptive Planner

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Ollama](https://img.shields.io/badge/Local_LLM-Ollama-000000?style=for-the-badge&logo=ollama&logoColor=white)](https://ollama.com)
[![SQLite](https://img.shields.io/badge/Database-SQLite_WAL-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://sqlite.org)
[![Whisper](https://img.shields.io/badge/ASR-Faster_Whisper-412991?style=for-the-badge)](https://github.com)
[![License](https://img.shields.io/badge/License-MIT-10B981?style=for-the-badge)](https://opensource.org)
[![Ollama](https://shields.io)](https://ollama.com)
[![SQLite](https://shields.io)](https://sqlite.org)
[![Whisper](https://shields.io)](https://github.com)
[![License](https://shields.io)](LICENSE)

**Rakhsh** is an open-source, privacy-first desktop productivity & focus assistant inspired by *Rakhsh*—the vigilant mythological steed from the Persian epic *Shahnameh*. It combines OS-level activity & hardware-idle monitoring, multi-model local LLMs via **Ollama**, behavioral psychology, offline speech-to-task extraction, and RPG pet evolution to eliminate procrastination.

[نسخه فارسی مستندات](#-معرفی-پروژه-رخش-rakhsh-os) • [Architecture](#-system-architecture) • [Features](#-core-features) • [Installation](#-installation--usage)

</div>

---

## 🧠 System Architecture

Rakhsh is built with a modular, zero-cloud-dependency architecture using Python standard libraries, SQLite (WAL mode), and a local Glassmorphism Web UI:

```mermaid
graph TD
    A[OS Monitor & Hardware Idle Hook] -->|Active Window & Idle Sec| B(Guardian Loop - main.py)
    B -->|Study Verified| C[(SQLite WAL Database)]
    B -->|Distraction / Refusal| D[3-Stage Behavioral Interrogator]
    D <-->|Local Inference| E[Ollama Multi-Model Router]
    E -->|gemma3:12b| F[Stoic Coach & Boss Auditor]
    E -->|qwen2.5-coder:7b| G[Auto-Planner & JSON Extractor]
    H[Audio / Video Files] -->|CPU int8| I[Faster-Whisper ASR]
    I -->|Transcript| G
    C <--> J[Local Web Dashboard :8585]
```

---

## ✨ Core Features

* **Hardware-Aware Activity & Idle Detection (`core/monitor.py`):** Tracks active foreground windows (with native Windows & WSL-to-Windows bridge support), detects real keyboard/mouse inactivity (`GetLastInputInfo`) so AFK time is never counted as study, and blocks unauthorized games during workdays.
* **3-Stage Behavioral Interrogation & 1-Hour Rest Agreement (`core/interrogator.py`):** Instead of passive popups, rejecting study triggers a fullscreen 3-step dialogue powered by a local LLM acting as a **Stoic Philosopher**, **Behavioral Psychologist**, and **Strict Boss**. If the user insists on resting, Rakhsh grants a 1-hour conscious break and automatically locks the screen at minute 60 for accountability.
* **Interactive AI Auto-Planner & Boss Deadline Audit (`core/auto_planner.py`):** Generates daily, weekly, and yearly study roadmaps based on user goals, refines drafts via natural-language feedback, and audits overdue tasks against current study velocity.
* **Offline Media-to-Task Pipeline (`media_to_task/extractor.py`):** Drag-and-drop meeting recordings, interviews, or lecture videos (`MP4`, `MP3`, `WAV`, `MKV`). Uses `faster-whisper` locally to transcribe speech and extracts actionable tasks with deadlines into SQLite.
* **Dual Jalali (Persian) & Gregorian Calendar + Time Machine (`ui/index.html`):** Full support for simultaneous Persian and Gregorian dates, resource URL attachments per task, and a deadline offset calculator.
* **Pet Evolution & XP Economy (`core/profile_pet_manager.py`):** Rakhsh evolves across 4 tiers (*Foal → Swift Steed → Armored Charger → Mythical Legend*) based on verified study hours, while distractions damage health.

---

## 🚀 Installation & Usage

### Prerequisites
1. **Python 3.10+**
2. **[Ollama](https://ollama.com)** running locally with your preferred models pulled:
   ```bash
   ollama pull gemma3:12b
   ollama pull qwen2.5-coder:7b
   ```

### Setup
```bash
git clone https://github.com/Databrane/Rakhsh.git
cd Rakhsh
pip install psutil faster-whisper
python main.py
```
Open **`http://localhost:8585`** in your browser.

---

<div dir="rtl">

## 🇮🇷 معرفی پروژه رخش (Rakhsh)

**رخش (Rakhsh)** یک دستیار دسکتاپ هوشمند و کاملاً آفلاین برای مدیریت تمرکز، برنامه‌ریزی هوشمند و غلبه بر اهمال‌کاری است. این پروژه بدون ارسال هیچ داده‌ای به سرورهای ابری و با تکیه بر مدل‌های هوش مصنوعی لوکال (**Ollama**)، پایش سطح سیستم‌عامل و روانشناسی رفتاری طراحی شده است.

### قابلیت‌های کلیدی نسخه فارسی
* **تشخیص بیکاری واقعی و پایش هوشمند:** تشخیص پنجره فعال و توقف شمارش زمان هنگام عدم حرکت ماوس و کیبورد تا آمار مطالعه کاملاً واقعی ثبت شود.
* **بازجویی فلسفی-کارفرمایی و توافق استراحت ۱ ساعته:** در صورت رد کردن مطالعه، رخش در ۳ مرحله (فیلسوف رواقی، روانشناس رفتاری و کارفرمای سخت‌گیر) دلیل شما را به چالش می‌کشد و در صورت اصرار، ۱ ساعت مهلت آزاد با پیگیری دقیق در پایان ساعت ثبت می‌کند.
* **پلنر خودکار تعاملی و ممیزی ددلاین‌ها:** تولید خودکار برنامه روزانه، هفتگی و سالانه، اصلاح برنامه طبق بازخورد شما و بازخواست کارفرمایی در صورت عقب ماندن از ددلاین‌ها.
* **تبدیل صدا و ویدیو به تسک (Whisper + Ollama):** آپلود فایل صوتی یا ویدیویی جلسات و فیلم‌ها و استخراج خودکار وظایف و ددلاین‌ها.
* **تقویم دوگانه شمسی و میلادی + ماشین زمان:** نمایش هم‌زمان تاریخ شمسی و میلادی، ثبت لینک منبع برای هر تسک و محاسبه دقیق تاریخ‌های آینده.
* **تکامل پت مجازی «رخش»:** رشد سطح و تجهیزات رخش با ساعات مطالعه مفید و افت سلامت آن در اثر حواس‌پرتی.

</div>
