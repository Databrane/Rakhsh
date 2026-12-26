import ctypes
from ctypes import wintypes
import json
import os
import platform
import subprocess
from datetime import datetime

class SystemMonitor:
    def __init__(self, config: dict):
        self.config = config
        self.os_type = platform.system().lower()
        self.is_wsl = "microsoft" in platform.uname().release.lower() if self.os_type == "linux" else False
        self.idle_timeout = config.get("system", {}).get("idle_timeout_seconds", 60)

    def get_system_state(self) -> dict:
        """
        برگرداندن وضعیت لحظه‌ای سیستم:
        - proc_name: نام برنامه فعال
        - title: عنوان پنجره فعال
        - idle_seconds: مدت زمان بیکاری ماوس و کیبورد
        - running_games: لیست بازی‌های غیرمجاز در حال اجرا
        """
        if self.os_type == "windows":
            return self._get_native_windows_state()
        elif self.is_wsl:
            return self._get_wsl_bridge_state()
        else:
            return self._get_linux_state()

    def _get_wsl_bridge_state(self) -> dict:
        """خواندن پنجره فعال، بیکاری و بستن بازی‌های ویندوز از داخل محیط WSL"""
        blocked = [g.lower().replace(".exe", "") for g in self.config.get("blocked_games", [])]
        is_friday = (datetime.now().weekday() == 4)
        blocked_str = ",".join(f"'{b}'" for b in blocked)

        ps_script = f"""
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type @"
using System;
using System.Runtime.InteropServices;
using System.Text;

public class WinAPI {{
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int count);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
    [StructLayout(LayoutKind.Sequential)] public struct LASTINPUTINFO {{ public uint cbSize; public uint dwTime; }}
    [DllImport("user32.dll")] public static extern bool GetLastInputInfo(ref LASTINPUTINFO plii);
    [DllImport("kernel32.dll")] public static extern uint GetTickCount();
}}
"@

$hwnd = [WinAPI]::GetForegroundWindow()
$sb = New-Object System.Text.StringBuilder 512
[void][WinAPI]::GetWindowText($hwnd, $sb, 512)
$title = $sb.ToString()

$pidOut = 0
[void][WinAPI]::GetWindowThreadProcessId($hwnd, [ref]$pidOut)
$procName = ""
if ($pidOut -gt 0) {{
    $p = Get-Process -Id $pidOut -ErrorAction SilentlyContinue
    if ($p) {{ $procName = $p.ProcessName.ToLower() + ".exe" }}
}}

$lii = New-Object WinAPI+LASTINPUTINFO
$lii.cbSize = [System.Runtime.InteropServices.Marshal]::SizeOf($lii)
$idleSec = 0
if ([WinAPI]::GetLastInputInfo([ref]$lii)) {{
    $idleSec = ([WinAPI]::GetTickCount() - $lii.dwTime) / 1000.0
}}

$killed = @()
if (-not ${str(is_friday).lower()}) {{
    $games = @({blocked_str})
    Get-Process | Where-Object {{ $games -contains $_.ProcessName.ToLower() }} | ForEach-Object {{
        $killed += $_.ProcessName
        Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
    }}
}}

@{{
    proc_name = $procName
    title = $title
    idle_seconds = [math]::Round($idleSec, 1)
    killed_games = $killed
}} | ConvertTo-Json -Compress
"""
        try:
            res = subprocess.check_output(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                stderr=subprocess.DEVNULL
            ).decode("utf-8", errors="ignore").strip()
            return json.loads(res)
        except Exception:
            return {"proc_name": "", "title": "", "idle_seconds": 0.0, "killed_games": []}

    def _get_native_windows_state(self) -> dict:
        import psutil
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32

        hwnd = user32.GetForegroundWindow()
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value or ""

        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        proc_name = psutil.Process(pid.value).name().lower() if pid.value else ""

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
        lii = LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
        idle_sec = 0.0
        if user32.GetLastInputInfo(ctypes.byref(lii)):
            idle_sec = (kernel32.GetTickCount() - lii.dwTime) / 1000.0

        return {"proc_name": proc_name, "title": title, "idle_seconds": round(idle_sec, 1), "killed_games": []}

    def _get_linux_state(self) -> dict:
        return {"proc_name": "linux_terminal", "title": "Linux Session", "idle_seconds": 0.0, "killed_games": []}

    def classify_activity(self, state: dict) -> str:
        """
        تشخیص وضعیت فعالیت:
        - 'idle': کاربر پشت سیستم نیست
        - 'study': در حال مطالعه یا کدنویسی مجاز
        - 'distraction': حواس‌پرتی یا برنامه غیرمجاز
        """
        if state.get("idle_seconds", 0) >= self.idle_timeout:
            return "idle"

        proc_name = state.get("proc_name", "").lower()
        title_low = state.get("title", "").lower()
        if not proc_name:
            return "idle"

        active_prof = self.config.get("active_profile", "programmer")
        allowed_apps = {a.lower() for a in self.config["profiles"][active_prof]["allowed_apps"]}
        browsers = {b.lower() for b in self.config.get("browsers", [])}
        distractions = [k.lower() for k in self.config.get("distraction_keywords", [])]

        if proc_name in browsers:
            if any(k in title_low for k in distractions):
                return "distraction"
            return "study"

        if proc_name in allowed_apps:
            return "study"

        return "distraction"

if __name__ == "__main__":
    cfg = json.loads(open("config.json", encoding="utf-8").read())
    mon = SystemMonitor(cfg)
    state = mon.get_system_state()
    status = mon.classify_activity(state)
    print("🖥️ وضعیت لحظه‌ای سیستم:", state)
    print("🎯 تشخیص رخش:", status)
