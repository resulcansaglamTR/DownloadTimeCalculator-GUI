#!/usr/bin/env python3
import sys
import subprocess
import json
import os
import threading
import ctypes
import locale
import socket
import re
import random
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, timedelta
from configparser import ConfigParser

if sys.platform == "win32":
    import winreg

def ensure_packages():
    for module, package in [("requests", "requests"), ("PIL", "pillow"), ("pystray", "pystray")]:
        try:
            __import__(module)
        except ImportError:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", package])

ensure_packages()

import requests
from PIL import Image, ImageDraw, ImageTk
import pystray

REG_KEY = r"Software\DownloadFinishTime"

def load_settings():
    if sys.platform != "win32":
        cfg = os.path.join(os.path.expanduser("~"), ".download_finish_time.json")
        if os.path.exists(cfg):
            try:
                with open(cfg, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                pass
        return {
            "host": "http://localhost:8080",
            "username": "admin",
            "password": "",
            "refresh_interval": 1,
            "language": "english",
            "mode": "manual",
            "remember_password": False,
            "minimize_to_tray": False,
            "window_x": None,
            "window_y": None
        }

    defaults = {
        "host": "http://localhost:8080",
        "username": "admin",
        "password": "",
        "refresh_interval": 1,
        "language": "english",
        "mode": "manual",
        "remember_password": False,
        "minimize_to_tray": False,
        "window_x": None,
        "window_y": None
    }
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY)
        for i, (name, default) in enumerate(defaults.items()):
            try:
                value, _ = winreg.QueryValueEx(key, name)
                if name in ("refresh_interval",):
                    value = int(value)
                elif name in ("remember_password", "minimize_to_tray"):
                    value = bool(int(value))
                elif name in ("window_x", "window_y"):
                    value = int(value) if value is not None else None
                defaults[name] = value
            except:
                pass
        winreg.CloseKey(key)
    except:
        pass
    return defaults

def save_settings(settings_dict):
    if sys.platform != "win32":
        cfg = os.path.join(os.path.expanduser("~"), ".download_finish_time.json")
        try:
            with open(cfg, "w", encoding="utf-8") as f:
                json.dump(settings_dict, f, ensure_ascii=False, indent=2)
        except:
            pass
        return

    try:
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_KEY)
        for name, value in settings_dict.items():
            if name in ("window_x", "window_y") and value is not None:
                winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, value)
            elif name in ("remember_password", "minimize_to_tray"):
                winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, int(value))
            elif isinstance(value, int):
                winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, value)
            else:
                winreg.SetValueEx(key, name, 0, winreg.REG_SZ, str(value))
        winreg.CloseKey(key)
    except:
        pass

SETTINGS = load_settings()

# Status translations (kept as before)
TORRENT_STATUS_EN = {
    "downloading": "Downloading", "pausedup": "Paused", "pauseddl": "Paused",
    "stalledup": "Stalled (upload)", "stalldl": "Stalled (download)",
    "uploading": "Uploading", "queuedup": "Queued (upload)", "queueddl": "Queued (download)",
    "checkingup": "Checking (upload)", "checkingdl": "Checking (download)",
    "allocating": "Allocating", "meta dl": "Fetching metadata",
    "forcedup": "Forced upload", "forceddl": "Forced download",
    "moving": "Moving", "unknown": "Unknown", "missingfiles": "Missing files",
    "error": "Error", "stopped": "Download Completed", "stoppedup": "Download Completed"
}

TORRENT_STATUS_TR = {
    "downloading": "İndiriliyor", "pausedup": "Durduruldu", "pauseddl": "Durduruldu",
    "stalledup": "Duraklatıldı (yükleme)", "stalldl": "Duraklatıldı (indirme)",
    "uploading": "Yükleniyor", "queuedup": "Sırada (yükleme)", "queueddl": "Sırada (indirme)",
    "checkingup": "Kontrol ediliyor (yükleme)", "checkingdl": "Kontrol ediliyor (indirme)",
    "allocating": "Alan ayrılıyor", "meta dl": "Meta veri alınıyor",
    "forcedup": "Zorunlu yükleme", "forceddl": "Zorunlu indirme",
    "moving": "Taşınıyor", "unknown": "Bilinmiyor", "missingfiles": "Eksik dosyalar",
    "error": "Hata", "stopped": "İndirme Tamamlandı", "stoppedup": "İndirme Tamamlandı"
}

STRINGS = {
    "english": {
        "title": "Download Time Calculator",
        "qb_connecting": "qBittorrent Status: Connecting...",
        "qb_connected": "qBittorrent Status: Connected",
        "qb_disconnected": "qBittorrent Status: Connection failed",
        "qb_disconnected_user": "qBittorrent Status: Disconnected",
        "qb_no_torrents": "qBittorrent Status: No torrents",
        "torrent_label": "Torrent:",
        "manual_label": "Manual:",
        "hours": "h", "minutes": "m", "seconds": "s",
        "manual_mode": "(manual entry)", "qb_mode": "(qBittorrent)",
        "finish_label": "Finish at:",
        "time_left_label": "Time left:",
        "settings": "Settings", "settings_title": "Settings",
        "host": "Host:Port", "username": "Username", "password": "Password",
        "refresh": "Refresh (s) 1-10:", "save": "Save",
        "language": "Language:",
        "mode_label": "Mode:", "mode_manual": "Manual", "mode_torrent": "qBittorrent",
        "remember_password": "Remember password",
        "minimize_to_tray": "Minimize to tray",
        "pull_from_qb": "Pull from qBittorrent",
        "manual_tracking": "Manual tracking",
        "qb_eta": "qBittorrent ETA", "eta_unknown": "ETA unknown",
        "connection_error": "Connection error",
        "enter_duration": "Enter duration", "select_torrent": "Select torrent",
        "finished": "Finished!",
        "state_label": "State:", "progress": "Progress:",
        "trackers_label": "Trackers:",
        "disconnect_btn": "Disconnect", "reconnect_btn": "Reconnect",
        "error_refresh_range": "Refresh interval must be between 1 and 10.",
        "error_settings_write": "Could not write settings.",
        "tray_show": "Show", "tray_quit": "Quit",
        "tray_tooltip": "Download Finish Time",
        "password_not_retrieved": "The password could not be retrieved from the configuration file.\nIt may be stored as a hash. Please enter it manually.",
        "tray_notify_title": "Minimized to tray",
        "tray_notify_message": "App is running in the system tray.",
        "network_online": "Network: Online", "network_offline": "Network: Offline",
        "metrics_label": "Metrics:",
        "metrics_time": "Time",
        "metrics_speed_size": "Speed/Size",
        "speed_label": "Speed:",
        "size_label": "Size:",
        "speed_units": ["B/s", "KB/s", "MB/s", "GB/s"],
        "size_units": ["B", "KB", "MB", "GB"]
    },
    "turkish": {
        "title": "İndirme Zamanı Hesaplayıcı",
        "qb_connecting": "qBittorrent Durumu: Bağlanıyor...",
        "qb_connected": "qBittorrent Durumu: Bağlandı",
        "qb_disconnected": "qBittorrent Durumu: Bağlanamadı",
        "qb_disconnected_user": "qBittorrent Durumu: Bağlantı kesildi",
        "qb_no_torrents": "qBittorrent Durumu: Torrent yok",
        "torrent_label": "Torrent:",
        "manual_label": "Manuel:",
        "hours": "s", "minutes": "dk", "seconds": "sn",
        "manual_mode": "(manuel giriş)", "qb_mode": "(qBittorrent)",
        "finish_label": "Bitiş zamanı:",
        "time_left_label": "Kalan süre:",
        "settings": "Ayarlar", "settings_title": "Ayarlar",
        "host": "Host:Port", "username": "Kullanıcı adı", "password": "Şifre",
        "refresh": "Yenileme (sn) 1-10:", "save": "Kaydet",
        "language": "Dil:",
        "mode_label": "Mod:", "mode_manual": "Manuel", "mode_torrent": "qBittorrent",
        "remember_password": "Şifreyi hatırla",
        "minimize_to_tray": "Sistem tepsisine küçült",
        "pull_from_qb": "qBittorrent'ten al",
        "manual_tracking": "Manuel takip",
        "qb_eta": "qBittorrent ETA", "eta_unknown": "ETA bilinmiyor",
        "connection_error": "Bağlantı hatası",
        "enter_duration": "Süre girin", "select_torrent": "Torrent seçin",
        "finished": "Bitti!",
        "state_label": "Durum:", "progress": "İlerleme:",
        "trackers_label": "İzleyiciler:",
        "disconnect_btn": "Bağlantıyı kes", "reconnect_btn": "Yeniden bağlan",
        "error_refresh_range": "Yenileme aralığı 1-10 arasında olmalıdır.",
        "error_settings_write": "Ayarlar yazılamadı.",
        "tray_show": "Göster", "tray_quit": "Çık",
        "tray_tooltip": "İndirme Bitiş Zamanı",
        "password_not_retrieved": "Şifre yapılandırma dosyasından alınamadı.\nBir hash olarak saklanıyor olabilir. Lütfen manuel olarak girin.",
        "tray_notify_title": "Sistem tepsisine küçültüldü",
        "tray_notify_message": "Uygulama sistem tepsisinde çalışıyor.",
        "network_online": "Ağ: Çevrimiçi", "network_offline": "Ağ: Çevrimdışı",
        "metrics_label": "Metrik:",
        "metrics_time": "Süre",
        "metrics_speed_size": "Hız/Boyut",
        "speed_label": "Hız:",
        "size_label": "Boyut:",
        "speed_units": ["B/s", "KB/s", "MB/s", "GB/s"],
        "size_units": ["B", "KB", "MB", "GB"]
    }
}

class QBittorrent:
    def __init__(self, host="http://localhost:8080", username="", password=""):
        self.host = host.rstrip("/")
        self.session = requests.Session()
        if username or password:
            self.session.auth = (username, password)

    def test_connection(self):
        try:
            r = self.session.get(f"{self.host}/api/v2/app/version", timeout=3)
            return r.status_code == 200
        except:
            return False

    def get_torrents(self):
        try:
            r = self.session.get(f"{self.host}/api/v2/torrents/info", timeout=5)
            if r.status_code == 200:
                return r.json()
        except:
            pass
        return []

    def get_torrent_by_hash(self, torrent_hash):
        try:
            r = self.session.get(f"{self.host}/api/v2/torrents/info", params={"hashes": torrent_hash}, timeout=5)
            if r.status_code == 200:
                data = r.json()
                if data:
                    return data[0]
        except:
            pass
        return None

    def get_torrent_trackers(self, torrent_hash):
        try:
            r = self.session.get(f"{self.host}/api/v2/torrents/trackers", params={"hash": torrent_hash}, timeout=5)
            if r.status_code == 200:
                trackers = r.json()
                total = len(trackers)
                working = sum(1 for t in trackers if t.get("status") == 2)
                return total, working
        except:
            pass
        return 0, 0

class EtaApp:
    BG = "#2b2b2b"
    FG = "#ffffff"
    ENTRY_BG = "#3c3f41"
    HIGHLIGHT = "#4a90d9"
    WARN = "#ff6b6b"
    DIM = "#aaaaaa"

    def __init__(self, root):
        self.root = root
        self.tray_icon = None
        self._fetch_lock = threading.Lock()
        self._network_online = True
        self._manual_needs_update = True
        self._manual_metric = "time"

        try:
            locale.setlocale(locale.LC_ALL, '')
        except:
            pass

        self._lang = SETTINGS.get("language", "english")
        self.strings = STRINGS[self._lang]

        self.root.title(self.strings["title"])
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=self.BG)

        col = tuple(random.randint(0, 200) for _ in range(3))
        self.icon_img = Image.new("RGB", (16, 16), color=col)
        draw_icon = ImageDraw.Draw(self.icon_img)
        draw_icon.rectangle([4, 4, 11, 11], fill="white")
        self.icon_photo = ImageTk.PhotoImage(self.icon_img)
        self.root.iconphoto(True, self.icon_photo)

        if SETTINGS["window_x"] is not None and SETTINGS["window_y"] is not None:
            self.root.geometry(f"+{SETTINGS['window_x']}+{SETTINGS['window_y']}")
        else:
            self.root.update_idletasks()
            w = self.root.winfo_reqwidth()
            h = self.root.winfo_reqheight()
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            self.root.geometry(f"+{(sw - w) // 2}+{(sh - h) // 2}")

        saved_pw = SETTINGS["password"] if SETTINGS.get("remember_password", False) else ""
        self.qb = QBittorrent(SETTINGS["host"], SETTINGS["username"], saved_pw)

        self.torrent_list = []
        self.selected_torrent_hash = None
        self.tracking = False
        self.alert_played = False
        self.refresh_interval_ms = SETTINGS.get("refresh_interval", 1) * 1000
        self._current_mode = SETTINGS.get("mode", "manual")
        self.minimize_to_tray = SETTINGS.get("minimize_to_tray", False)
        self.connected_to_qb = False

        self._set_dark_titlebar(self.root)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground=self.ENTRY_BG, background=self.ENTRY_BG,
                        foreground=self.FG, arrowcolor=self.FG)
        style.map("TCombobox", fieldbackground=[("readonly", self.ENTRY_BG)], foreground=[("readonly", self.FG)])
        style.configure("TProgressbar", troughcolor=self.ENTRY_BG, background=self.HIGHLIGHT,
                        borderwidth=0, lightcolor=self.HIGHLIGHT, darkcolor=self.HIGHLIGHT)

        self._build_ui()
        self._apply_language()
        self._apply_initial_mode()
        self._shrink_window()
        self.root.after(50, self._shrink_window)

        self.root.protocol("WM_DELETE_WINDOW", self._quit_app)
        self.root.bind("<Unmap>", self._on_unmap)

        self._update_clock()
        self._check_network_status()

    @staticmethod
    def _set_dark_titlebar(window):
        if sys.platform != "win32":
            return
        try:
            window.update_idletasks()
            hwnd = window.winfo_id() if isinstance(window, tk.Toplevel) else ctypes.windll.user32.GetParent(window.winfo_id())
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), ctypes.sizeof(ctypes.c_int))
        except:
            pass

    def _shrink_window(self):
        self.root.update_idletasks()
        self.root.geometry("")

    def _apply_language(self):
        s = self.strings
        self.root.title(s["title"])
        self.config_btn.config(text=s["settings"])
        self.mode_label_widget.config(text=s["mode_label"])
        self.mode_combo['values'] = [s["mode_manual"], s["mode_torrent"]]
        self.mode_var.set(s["mode_manual"] if self._current_mode == "manual" else s["mode_torrent"])
        self.manual_title.config(text=s["manual_label"])
        self.hour_label.config(text=s["hours"])
        self.min_label.config(text=s["minutes"])
        self.sec_label.config(text=s["seconds"])
        self.finish_title.config(text=s["finish_label"])
        self.time_left_title.config(text=s["time_left_label"])
        self.torrent_label.config(text=s["torrent_label"])
        self.progress_label.config(text=s["progress"])
        self._update_toggle_button()
        if self._current_mode == "torrent":
            self.mode_label.config(text=s["qb_mode"])
        else:
            self.mode_label.pack_forget()
        if self.tray_icon:
            self.tray_icon.title = s["tray_tooltip"]
        self._update_network_label()
        self._update_qb_status_label()
        self.metrics_combo['values'] = [s["metrics_time"], s["metrics_speed_size"]]
        self.metrics_var.set(s["metrics_time"] if self._manual_metric == "time" else s["metrics_speed_size"])
        self.speed_unit_combo['values'] = s["speed_units"]
        self.size_unit_combo['values'] = s["size_units"]
        if not self.speed_unit_var.get():
            self.speed_unit_var.set(s["speed_units"][0])
        if not self.size_unit_var.get():
            self.size_unit_var.set(s["size_units"][0])

    def _update_toggle_button(self):
        self.toggle_btn.config(text=self.strings["disconnect_btn"] if self.connected_to_qb else self.strings["reconnect_btn"])

    def _update_network_label(self):
        icon = "🌐 " if self._network_online else "⚠ "
        self.network_label.config(
            text=f"{icon}{self.strings['network_online']}" if self._network_online else f"{icon}{self.strings['network_offline']}",
            fg=self.HIGHLIGHT if self._network_online else self.WARN
        )

    def _update_qb_status_label(self):
        if self.connected_to_qb:
            if not self.torrent_list:
                text, fg = self.strings["qb_no_torrents"], self.DIM
            else:
                text, fg = self.strings["qb_connected"], self.HIGHLIGHT
        else:
            text, fg = self.strings["qb_disconnected_user"], self.DIM
        self.bottom_status.config(text=text, fg=fg)

    def _build_ui(self):
        top = tk.LabelFrame(self.root, text="", bg=self.BG, fg=self.FG, font=("Segoe UI", 9), relief="groove", borderwidth=1)
        top.pack(fill="x", padx=5, pady=(5,0))

        left = tk.Frame(top, bg=self.BG)
        left.pack(side="left")

        self.config_btn = tk.Button(left, text=" ⚙  ", command=self._open_settings, bg=self.ENTRY_BG, fg=self.FG, font=("Segoe UI", 9))
        self.config_btn.pack(side="left", padx=(0,5))

        mode_frm = tk.Frame(left, bg=self.BG)
        mode_frm.pack(side="left")
        self.mode_label_widget = tk.Label(mode_frm, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9))
        self.mode_label_widget.pack(side="left")
        self.mode_var = tk.StringVar()
        self.mode_combo = ttk.Combobox(mode_frm, textvariable=self.mode_var, state="readonly", width=10, font=("Segoe UI", 9))
        self.mode_combo.pack(side="left", padx=2)
        self.mode_combo.bind("<<ComboboxSelected>>", self._on_mode_changed)

        self.torrent_frame = tk.Frame(top, bg=self.BG)
        self.torrent_label = tk.Label(self.torrent_frame, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9))
        self.torrent_label.pack(side="left")
        self.torrent_combo = ttk.Combobox(self.torrent_frame, state="readonly", width=22, font=("Segoe UI", 9))
        self.torrent_combo.pack(side="left", padx=(2,0))
        self.torrent_combo.bind("<<ComboboxSelected>>", self._on_torrent_selected)
        self.toggle_btn = tk.Button(self.torrent_frame, text="", command=self._toggle_connection, bg=self.WARN, fg=self.FG, font=("Segoe UI", 9))
        self.toggle_btn.pack(side="left", padx=(5,0))

        self.middle = tk.Frame(self.root, bg=self.BG)
        self.middle.pack(fill="x", padx=5, pady=(5,0))

        self.manual_frame = tk.LabelFrame(self.middle, text="", bg=self.BG, fg=self.FG, font=("Segoe UI", 9), relief="groove", borderwidth=1)

        metrics_frame = tk.Frame(self.manual_frame, bg=self.BG)
        metrics_frame.pack(fill="x", padx=5, pady=2)
        tk.Label(metrics_frame, text="Metrics:", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9)).pack(side="left")
        self.metrics_var = tk.StringVar(value="Time")
        self.metrics_combo = ttk.Combobox(metrics_frame, textvariable=self.metrics_var, state="readonly", width=12, font=("Segoe UI", 9))
        self.metrics_combo.pack(side="left", padx=2)
        self.metrics_combo.bind("<<ComboboxSelected>>", self._on_metrics_changed)

        self.time_entry_frame = tk.Frame(self.manual_frame, bg=self.BG)
        self.manual_title = tk.Label(self.time_entry_frame, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9))
        self.manual_title.pack(side="left", padx=(2,5), pady=2)
        entry_frm = tk.Frame(self.time_entry_frame, bg=self.BG)
        entry_frm.pack(side="left", pady=2)

        self.hour_label = tk.Label(entry_frm, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 8))
        self.hour_label.grid(row=0, column=0)
        self.hour_var = tk.StringVar(value="0")
        self.hour_entry = tk.Entry(entry_frm, textvariable=self.hour_var, width=4, font=("Segoe UI", 9), bg=self.ENTRY_BG, fg=self.FG, insertbackground=self.FG, justify="center")
        self.hour_entry.grid(row=1, column=0, padx=(0,1))

        self.min_label = tk.Label(entry_frm, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 8))
        self.min_label.grid(row=0, column=1)
        self.min_var = tk.StringVar(value="0")
        self.min_entry = tk.Entry(entry_frm, textvariable=self.min_var, width=4, font=("Segoe UI", 9), bg=self.ENTRY_BG, fg=self.FG, insertbackground=self.FG, justify="center")
        self.min_entry.grid(row=1, column=1, padx=1)

        self.sec_label = tk.Label(entry_frm, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 8))
        self.sec_label.grid(row=0, column=2)
        self.sec_var = tk.StringVar(value="0")
        self.sec_entry = tk.Entry(entry_frm, textvariable=self.sec_var, width=4, font=("Segoe UI", 9), bg=self.ENTRY_BG, fg=self.FG, insertbackground=self.FG, justify="center")
        self.sec_entry.grid(row=1, column=2, padx=(1,0))

        self.speed_size_frame = tk.Frame(self.manual_frame, bg=self.BG)

        speed_frm = tk.Frame(self.speed_size_frame, bg=self.BG)
        speed_frm.pack(fill="x", padx=5, pady=2)
        tk.Label(speed_frm, text="Speed:", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9)).pack(side="left")
        self.speed_var = tk.StringVar(value="1")
        self.speed_entry = tk.Entry(speed_frm, textvariable=self.speed_var, width=6, font=("Segoe UI", 9), bg=self.ENTRY_BG, fg=self.FG, insertbackground=self.FG, justify="center")
        self.speed_entry.pack(side="left", padx=2)
        self.speed_unit_var = tk.StringVar(value="MB/s")
        self.speed_unit_combo = ttk.Combobox(speed_frm, textvariable=self.speed_unit_var, state="readonly", width=5, font=("Segoe UI", 9))
        self.speed_unit_combo.pack(side="left")

        size_frm = tk.Frame(self.speed_size_frame, bg=self.BG)
        size_frm.pack(fill="x", padx=5, pady=2)
        tk.Label(size_frm, text="Size:", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9)).pack(side="left")
        self.size_var = tk.StringVar(value="1")
        self.size_entry = tk.Entry(size_frm, textvariable=self.size_var, width=6, font=("Segoe UI", 9), bg=self.ENTRY_BG, fg=self.FG, insertbackground=self.FG, justify="center")
        self.size_entry.pack(side="left", padx=2)
        self.size_unit_var = tk.StringVar(value="GB")
        self.size_unit_combo = ttk.Combobox(size_frm, textvariable=self.size_unit_var, state="readonly", width=5, font=("Segoe UI", 9))
        self.size_unit_combo.pack(side="left")

        self.mode_label = tk.Label(self.manual_frame, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9))

        for var in (self.hour_var, self.min_var, self.sec_var, self.speed_var, self.size_var):
            var.trace_add("write", lambda *a: self._on_manual_change())

        self.stats_frame = tk.LabelFrame(self.middle, text="", bg=self.BG, fg=self.FG, font=("Segoe UI", 9), relief="groove", borderwidth=1)
        self.speed_label = tk.Label(self.stats_frame, text="", bg=self.BG, fg=self.HIGHLIGHT, font=("Segoe UI", 9))
        self.speed_label.pack(side="left", padx=5, pady=2)
        self.seed_label = tk.Label(self.stats_frame, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9))
        self.seed_label.pack(side="left", padx=5, pady=2)
        self.leech_label = tk.Label(self.stats_frame, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9))
        self.leech_label.pack(side="left", padx=5, pady=2)
        self.tracker_label = tk.Label(self.stats_frame, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9))
        self.tracker_label.pack(side="left", padx=5, pady=2)

        self.progress_frame = tk.LabelFrame(self.middle, text="", bg=self.BG, fg=self.FG, font=("Segoe UI", 9), relief="groove", borderwidth=1)
        self.state_label = tk.Label(self.progress_frame, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9))
        self.state_label.pack(side="left", padx=5, pady=2)
        self.progress_label = tk.Label(self.progress_frame, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9))
        self.progress_label.pack(side="left", padx=(2,5), pady=2)
        self.progress_bar = ttk.Progressbar(self.progress_frame, orient="horizontal", length=150, mode="determinate")
        self.progress_bar.pack(side="left", pady=2)
        self.percent_label = tk.Label(self.progress_frame, text="", bg=self.BG, fg=self.HIGHLIGHT, font=("Segoe UI", 9))
        self.percent_label.pack(side="left", padx=5, pady=2)
        self.size_label = tk.Label(self.progress_frame, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9))
        self.size_label.pack(side="left", padx=5, pady=2)

        self.manual_frame.pack_forget()
        self.stats_frame.pack_forget()
        self.progress_frame.pack_forget()

        fin = tk.LabelFrame(self.root, text="", bg=self.BG, fg=self.FG, font=("Segoe UI", 9), relief="groove", borderwidth=1)
        fin.pack(fill="x", padx=5, pady=(5,0))

        self.left_fin_frame = tk.Frame(fin, bg=self.BG)
        self.time_left_title = tk.Label(self.left_fin_frame, text="", bg=self.BG, fg=self.FG, font=("Segoe UI", 9))
        self.time_left_title.pack(side="left", padx=5, pady=2)
        self.time_left_label = tk.Label(self.left_fin_frame, text="", bg=self.BG, fg=self.HIGHLIGHT, font=("Segoe UI", 11, "bold"))
        self.time_left_label.pack(side="left", pady=2)

        self.right_fin_frame = tk.Frame(fin, bg=self.BG)
        self.finish_title = tk.Label(self.right_fin_frame, text="", bg=self.BG, fg=self.FG, font=("Segoe UI", 9))
        self.finish_title.pack(side="left", padx=5, pady=2)
        self.finish_label = tk.Label(self.right_fin_frame, text="", bg=self.BG, fg=self.HIGHLIGHT, font=("Segoe UI", 11, "bold"))
        self.finish_label.pack(side="left", padx=(0,5), pady=2)

        bot = tk.Frame(self.root, bg=self.BG)
        bot.pack(fill="x", padx=5, pady=(5,0))
        self.bottom_status = tk.Label(bot, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9))
        self.bottom_status.pack(side="left", padx=5, pady=2)
        self.network_label = tk.Label(bot, text="", bg=self.BG, fg=self.DIM, font=("Segoe UI", 9))
        self.network_label.pack(side="right", padx=5, pady=2)

    def _on_metrics_changed(self, event=None):
        sel = self.metrics_var.get()
        if sel == self.strings["metrics_time"]:
            self._manual_metric = "time"
            self.time_entry_frame.pack(fill="x", expand=False, padx=5, pady=2)
            self.speed_size_frame.pack_forget()
        else:
            self._manual_metric = "speed_size"
            self.speed_size_frame.pack(fill="x", expand=False, padx=5, pady=2)
            self.time_entry_frame.pack_forget()
        self._on_manual_change()
        self._shrink_window()

    def _on_manual_change(self):
        self._manual_needs_update = True
        self._update_clock()

    def _apply_initial_mode(self):
        manual = self._current_mode == "manual"
        if not manual:
            self.connected_to_qb = True
            if self.qb.test_connection():
                self._refresh_torrents()
            else:
                self.connected_to_qb = False
                self.torrent_combo['values'] = []
        self._apply_mode_visibility(manual)
        self._update_qb_status_label()

    def _apply_mode_visibility(self, manual):
        if manual:
            self.torrent_frame.pack_forget()
            self.manual_frame.pack(fill="x", expand=False)
            self.stats_frame.pack_forget()
            self.progress_frame.pack_forget()
            self.left_fin_frame.pack_forget()
            self.right_fin_frame.pack(side="left", padx=5, pady=2)
            self.hour_entry.configure(state="normal")
            self.min_entry.configure(state="normal")
            self.sec_entry.configure(state="normal")
            self.time_left_label.config(text="")
            self.finish_label.config(text="")
            self.state_label.config(text="")
            self.mode_label.pack_forget()
            self._manual_needs_update = True
            self._on_metrics_changed()
        else:
            self.torrent_frame.pack(side="left", fill="x", expand=True)
            self.manual_frame.pack_forget()
            self.stats_frame.pack(fill="x", expand=False)
            self.progress_frame.pack(fill="x", expand=False, pady=(5,0))
            self.left_fin_frame.pack(side="left", padx=5, pady=2)
            self.right_fin_frame.pack(side="right", padx=5, pady=2)
            self.hour_entry.configure(state="disabled")
            self.min_entry.configure(state="disabled")
            self.sec_entry.configure(state="disabled")
            self.mode_label.pack(side="left", padx=5, pady=2)
        self._update_toggle_button()
        self._shrink_window()

    def _on_mode_changed(self, event=None):
        sel = self.mode_var.get()
        new_mode = "manual" if sel == self.strings["mode_manual"] else "torrent"
        if new_mode == self._current_mode:
            return
        self._current_mode = new_mode
        SETTINGS["mode"] = new_mode
        save_settings(SETTINGS)
        if new_mode == "manual":
            self._disconnect_from_qb()
        else:
            self._reconnect_to_qb()
        self._apply_mode_visibility(new_mode == "manual")

    def _toggle_connection(self):
        if self.connected_to_qb:
            self._disconnect_from_qb()
        else:
            self._reconnect_to_qb()

    def _disconnect_from_qb(self):
        self.tracking = False
        self.selected_torrent_hash = None
        self.connected_to_qb = False
        self.torrent_combo['values'] = []
        self.torrent_combo.set('')
        for lbl in (self.speed_label, self.seed_label, self.leech_label, self.tracker_label, self.state_label):
            lbl.config(text="")
        self.progress_bar['value'] = 0
        self.percent_label.config(text="")
        self.size_label.config(text="")
        self.time_left_label.config(text="")
        self.finish_label.config(text="")
        self._update_qb_status_label()
        self._update_toggle_button()

    def _reconnect_to_qb(self):
        self.connected_to_qb = False
        self._update_qb_status_label()
        if self.qb.test_connection():
            self.connected_to_qb = True
            self._refresh_torrents()
        else:
            self.torrent_combo['values'] = []
        self._update_qb_status_label()
        self._update_toggle_button()

    def _refresh_torrents(self):
        def task():
            torrents = self.qb.get_torrents()
            self.torrent_list = torrents
            self.root.after(0, lambda: self.torrent_combo.configure(values=[t['name'] for t in torrents]))
            self.root.after(0, self._update_qb_status_label)
        threading.Thread(target=task, daemon=True).start()

    def _on_torrent_selected(self, event=None):
        if not self.connected_to_qb:
            return
        idx = self.torrent_combo.current()
        if idx < 0 or idx >= len(self.torrent_list):
            return
        self.selected_torrent_hash = self.torrent_list[idx]['hash']
        self.tracking = True
        self.alert_played = False
        self._update_clock()

    def _create_tray_icon(self):
        menu = pystray.Menu(
            pystray.MenuItem(self.strings["tray_show"], self._restore_window, default=True),
            pystray.MenuItem(self.strings["tray_quit"], self._quit_app)
        )
        self.tray_icon = pystray.Icon("download_eta", self.icon_img, self.strings["tray_tooltip"], menu)
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def _on_unmap(self, event=None):
        if not self.minimize_to_tray:
            return
        if self.root.state() == 'iconic':
            self.root.deiconify()
            self._minimize_to_tray()

    def _minimize_to_tray(self):
        if not self.tray_icon:
            self._create_tray_icon()
            self.root.after(800, self._show_tray_notification)
        self.root.withdraw()

    def _show_tray_notification(self):
        if self.tray_icon:
            try:
                self.tray_icon.notify(self.strings["tray_notify_title"], self.strings["tray_notify_message"])
            except:
                pass

    def _restore_window(self, *args):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _quit_app(self, *args):
        self._disconnect_from_qb()
        if self.tray_icon:
            self.tray_icon.stop()
        SETTINGS["window_x"] = self.root.winfo_x()
        SETTINGS["window_y"] = self.root.winfo_y()
        save_settings(SETTINGS)
        self.root.destroy()

    def _check_network_status(self):
        threading.Thread(target=self._network_check_thread, daemon=True).start()
        self.root.after(10000, self._check_network_status)

    def _network_check_thread(self):
        try:
            socket.create_connection(("8.8.8.8", 53), timeout=2)
            online = True
        except:
            online = False
        self._network_online = online
        self.root.after(0, self._update_network_label)

    def _get_manual_duration(self):
        if self._manual_metric == "time":
            try:
                h = int(self.hour_var.get() or 0)
                m = int(self.min_var.get() or 0)
                s = int(self.sec_var.get() or 0)
                if h < 0 or m < 0 or s < 0:
                    return None
                return timedelta(hours=h, minutes=m, seconds=s)
            except ValueError:
                return None
        else:
            try:
                speed_val = float(self.speed_var.get() or 0)
                size_val = float(self.size_var.get() or 0)
                if speed_val <= 0 or size_val <= 0:
                    return None
                speed_unit = self.speed_unit_var.get()
                factor = {"B/s": 1, "KB/s": 1024, "MB/s": 1024**2, "GB/s": 1024**3}
                speed_byte = speed_val * factor.get(speed_unit, 1)
                size_unit = self.size_unit_var.get()
                factor_s = {"B": 1, "KB": 1024, "MB": 1024**2, "GB": 1024**3}
                size_byte = size_val * factor_s.get(size_unit, 1)
                seconds = size_byte / speed_byte
                return timedelta(seconds=seconds)
            except (ValueError, KeyError):
                return None

    def _update_clock(self):
        now = datetime.now()
        manual_active = self.hour_entry.cget("state") == "normal"

        if self._current_mode == "torrent" and not manual_active and self.selected_torrent_hash and self.connected_to_qb:
            if not self._fetch_lock.locked():
                threading.Thread(target=self._fetch_and_update_torrent, daemon=True).start()
        elif manual_active and self._manual_needs_update:
            duration = self._get_manual_duration()
            self._update_finish_time(now, duration, is_manual=True)
            self._manual_needs_update = False

        self.root.after(self.refresh_interval_ms, self._update_clock)

    def _fetch_and_update_torrent(self):
        with self._fetch_lock:
            tor = self.qb.get_torrent_by_hash(self.selected_torrent_hash)
            if tor is None:
                self.root.after(0, self._update_torrent_ui, None)
                return
            trackers = self.qb.get_torrent_trackers(self.selected_torrent_hash)
            self.root.after(0, self._update_torrent_ui, tor, trackers)

    def _update_torrent_ui(self, tor, trackers=None):
        if tor is None:
            self.time_left_label.config(text="")
            self.finish_label.config(text="?")
            for lbl in (self.state_label, self.speed_label, self.seed_label, self.leech_label, self.tracker_label):
                lbl.config(text="")
            self.progress_bar['value'] = 0
            self.percent_label.config(text="")
            self.size_label.config(text="")
            return

        now = datetime.now()
        eta = tor.get('eta', 8640000)
        duration = timedelta(seconds=eta) if eta < 8640000 else None

        dl = tor.get('dlspeed', 0)
        ul = tor.get('upspeed', 0)
        self.speed_label.config(text=f"↓ {self._human_readable_speed(dl)}  ↑ {self._human_readable_speed(ul)}")

        self.seed_label.config(text=f"Seeds: {tor.get('num_seeds', 0)}")
        self.leech_label.config(text=f"Leeches: {tor.get('num_leechs', 0)}")

        if trackers:
            total, working = trackers
            self.tracker_label.config(text=f"{self.strings['trackers_label']} {working}/{total}")
        else:
            self.tracker_label.config(text="")

        state_raw = tor.get('state', '').lower()
        progress = tor.get('progress', 0)

        # Choose the status map
        state_map = TORRENT_STATUS_TR if self._lang == "turkish" else TORRENT_STATUS_EN

        # Determine the display text for State based on progress and raw state
        if progress >= 1.0:
            if state_raw in ('uploading', 'forcedup'):
                # Download completed but still uploading
                completed_text = state_map.get('stopped', 'Download Completed')
                uploading_text = state_map.get('uploading', 'Uploading')
                state_text = f"{completed_text} ({uploading_text})"
            elif state_raw in ('stoppedup', 'stopped'):
                # Download completed and no upload
                state_text = state_map.get('stopped', 'Download Completed')
            else:
                # Fallback (should rarely happen)
                state_text = state_map.get(state_raw, state_raw.capitalize())
        else:
            # Normal status
            state_text = state_map.get(state_raw, state_raw.capitalize())

        self.state_label.config(text=f"{self.strings['state_label']} {state_text}")

        self.progress_bar['value'] = progress * 100
        self.percent_label.config(text=f"{progress * 100:.1f}%")

        completed = tor.get('completed', 0)
        total = tor.get('size', 0)
        self.size_label.config(text=f"{self._human_readable_size(completed)} / {self._human_readable_size(total)}")

        self._update_finish_time(now, duration, is_manual=False)

    def _update_finish_time(self, now, duration, is_manual):
        if duration and duration.total_seconds() > 0:
            finish = now + duration
            if not is_manual:
                remaining = finish - now
                total_sec = int(remaining.total_seconds())
                hrs, rem = divmod(total_sec, 3600)
                mins, secs = divmod(rem, 60)
                self.time_left_label.config(text=f"{hrs:02d}:{mins:02d}:{secs:02d}", fg=self.HIGHLIGHT)
            else:
                self.time_left_label.config(text="")
            self.finish_label.config(text=finish.strftime("%X %x"), fg=self.HIGHLIGHT)
            if now >= finish:
                self.bottom_status.config(text=self.strings["finished"], fg=self.HIGHLIGHT)
                if not self.alert_played:
                    self.root.bell()
                    self.alert_played = True
            else:
                if self.bottom_status.cget("text") != self.strings["finished"]:
                    self._update_qb_status_label()
        else:
            if is_manual:
                self.time_left_label.config(text="")
                self.finish_label.config(text="")
            elif not self.connected_to_qb:
                self.time_left_label.config(text="")
                self.finish_label.config(text="")
            else:
                self.time_left_label.config(text="")
                self.finish_label.config(text="?")

    @staticmethod
    def _human_readable_speed(bps):
        if bps < 1024:          return f"{bps:.0f} B/s"
        elif bps < 1024**2:     return f"{bps/1024:.1f} KB/s"
        elif bps < 1024**3:     return f"{bps/1024**2:.1f} MB/s"
        else:                   return f"{bps/1024**3:.2f} GB/s"

    @staticmethod
    def _human_readable_size(byte):
        if byte < 1024:         return f"{byte} B"
        elif byte < 1024**2:    return f"{byte/1024:.1f} KB"
        elif byte < 1024**3:    return f"{byte/1024**2:.1f} MB"
        else:                   return f"{byte/1024**3:.2f} GB"

    def _open_settings(self):
        win = tk.Toplevel(self.root)
        win.title(self.strings["settings_title"])
        win.resizable(False, False)
        win.configure(bg=self.BG)
        win.transient(self.root)
        win.grab_set()
        win.attributes("-topmost", True)

        container = tk.Frame(win, bg=self.BG, padx=5, pady=5)
        container.pack()

        lbl = ("Segoe UI", 9)
        ef = ("Segoe UI", 9)

        tk.Label(container, text=self.strings["host"], bg=self.BG, fg=self.FG, font=lbl).grid(row=0, column=0, padx=5, pady=2, sticky="e")
        host_var = tk.StringVar(value=self.qb.host)
        tk.Entry(container, textvariable=host_var, width=22, bg=self.ENTRY_BG, fg=self.FG, font=ef).grid(row=0, column=1, padx=5, pady=2)

        tk.Label(container, text=self.strings["username"], bg=self.BG, fg=self.FG, font=lbl).grid(row=1, column=0, padx=5, pady=2, sticky="e")
        user_var = tk.StringVar(value=self.qb.session.auth[0] if self.qb.session.auth else "")
        tk.Entry(container, textvariable=user_var, width=22, bg=self.ENTRY_BG, fg=self.FG, font=ef).grid(row=1, column=1, padx=5, pady=2)

        tk.Label(container, text=self.strings["password"], bg=self.BG, fg=self.FG, font=lbl).grid(row=2, column=0, padx=5, pady=2, sticky="e")
        saved_pw = SETTINGS["password"] if SETTINGS.get("remember_password", False) else ""
        pass_var = tk.StringVar(value=saved_pw)
        tk.Entry(container, textvariable=pass_var, width=22, show="*", bg=self.ENTRY_BG, fg=self.FG, font=ef).grid(row=2, column=1, padx=5, pady=2)

        remember_var = tk.BooleanVar(value=SETTINGS.get("remember_password", False))
        tk.Checkbutton(container, text=self.strings["remember_password"], variable=remember_var,
                       bg=self.BG, fg=self.FG, selectcolor=self.ENTRY_BG, font=lbl).grid(row=3, column=0, columnspan=2, padx=5, pady=2, sticky="w")

        minimize_var = tk.BooleanVar(value=self.minimize_to_tray)
        tk.Checkbutton(container, text=self.strings["minimize_to_tray"], variable=minimize_var,
                       bg=self.BG, fg=self.FG, selectcolor=self.ENTRY_BG, font=lbl).grid(row=4, column=0, columnspan=2, padx=5, pady=2, sticky="w")

        ref_frame = tk.Frame(container, bg=self.BG)
        ref_frame.grid(row=5, column=0, columnspan=2, padx=5, pady=2, sticky="w")
        tk.Label(ref_frame, text=self.strings["refresh"], bg=self.BG, fg=self.FG, font=lbl).pack(side="left")
        ref_var = tk.StringVar(value=str(SETTINGS.get("refresh_interval", 1)))
        vcmd = (win.register(lambda v: v == "" or (v.isdigit() and len(v) <= 2)), '%P')
        tk.Entry(ref_frame, textvariable=ref_var, width=4, bg=self.ENTRY_BG, fg=self.FG, font=ef, justify="center",
                 validate="key", validatecommand=vcmd).pack(side="left", padx=2)

        lang_frame = tk.Frame(container, bg=self.BG)
        lang_frame.grid(row=6, column=0, columnspan=2, padx=5, pady=2, sticky="w")
        tk.Label(lang_frame, text=self.strings["language"], bg=self.BG, fg=self.FG, font=lbl).pack(side="left")
        lang_var = tk.StringVar(value=self._lang)
        ttk.Combobox(lang_frame, textvariable=lang_var, values=["english", "turkish"], state="readonly", width=10, font=("Segoe UI", 9)).pack(side="left", padx=5)

        tk.Button(container, text=self.strings["pull_from_qb"], bg=self.ENTRY_BG, fg=self.FG, font=("Segoe UI", 9),
                  command=lambda: self._pull_qb_settings(host_var, user_var, pass_var)).grid(row=7, column=0, columnspan=2, pady=(5,0))

        def save():
            host = host_var.get().strip()
            user = user_var.get().strip()
            pw = pass_var.get()
            ref_str = ref_var.get().strip()
            lang = lang_var.get()
            rem = remember_var.get()
            min_tray = minimize_var.get()

            if not ref_str.isdigit() or not (1 <= int(ref_str) <= 10):
                messagebox.showerror("Hata", self.strings["error_refresh_range"])
                return
            ref = int(ref_str)

            self.qb.host = host
            self.qb.session.auth = (user, pw) if user or pw else None

            SETTINGS.update(host=host, username=user, remember_password=rem,
                            minimize_to_tray=min_tray, refresh_interval=ref, language=lang)
            if rem:
                SETTINGS["password"] = pw
            else:
                SETTINGS["password"] = ""

            self.refresh_interval_ms = ref * 1000
            self.minimize_to_tray = min_tray

            if lang != self._lang:
                self._lang = lang
                self.strings = STRINGS[lang]
                self._apply_language()

            save_settings(SETTINGS)
            win.destroy()
            if self._current_mode == "torrent":
                self._reconnect_to_qb()

        tk.Button(container, text=self.strings["save"], command=save, bg=self.HIGHLIGHT, fg="white", font=("Segoe UI", 9)).grid(row=8, column=0, columnspan=2, pady=8)

        win.update_idletasks()
        w = container.winfo_reqwidth() + 10
        h = container.winfo_reqheight() + 10
        x = self.root.winfo_rootx() + (self.root.winfo_width() // 2) - (w // 2)
        y = self.root.winfo_rooty() + (self.root.winfo_height() // 2) - (h // 2)
        win.geometry(f"{w}x{h}+{x}+{y}")
        win.after(100, lambda: self._set_dark_titlebar(win))

    def _pull_qb_settings(self, host_var, user_var, pass_var):
        if sys.platform == "win32":
            base = os.environ.get("APPDATA", "")
            paths = [os.path.join(base, "qBittorrent", "qBittorrent.ini")]
        else:
            home = os.path.expanduser("~")
            paths = [
                os.path.join(home, ".config", "qBittorrent", "qBittorrent.conf"),
                os.path.join(home, ".config", "qBittorrent", "qBittorrent.ini")
            ]
        cfg = None
        for p in paths:
            if os.path.exists(p):
                cfg = p
                break
        if not cfg:
            messagebox.showwarning("Pull from qBittorrent", "qBittorrent configuration file not found.")
            return
        try:
            parser = ConfigParser()
            parser.read(cfg)
            host, port, user, pw = "*", "8080", "admin", ""
            for section in ["Preferences", "WebUI"]:
                if parser.has_section(section):
                    for opt, legacy, default in [("WebUI\\Address", "Address", host),
                                                 ("WebUI\\Port", "Port", port),
                                                 ("WebUI\\Username", "Username", user),
                                                 ("WebUI\\Password", "Password", pw)]:
                        val = None
                        if parser.has_option(section, opt):
                            val = parser.get(section, opt)
                        elif parser.has_option(section, legacy):
                            val = parser.get(section, legacy)
                        if val is not None:
                            if "host" in opt.lower() or "address" in opt.lower():
                                host = val
                            elif "port" in opt.lower():
                                port = val
                            elif "username" in opt.lower():
                                user = val
                            elif "password" in opt.lower():
                                if val and len(val) < 64:
                                    pw = val
            if host in ("*", "0.0.0.0"):
                host = "localhost"
            host_var.set(f"http://{host}:{port}")
            user_var.set(user)
            if pw.strip():
                pass_var.set(pw)
            else:
                messagebox.showwarning(self.strings["pull_from_qb"], self.strings["password_not_retrieved"])
        except Exception as e:
            messagebox.showwarning("Pull from qBittorrent", f"Error reading configuration:\n{e}")

def main():
    root = tk.Tk()
    EtaApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()