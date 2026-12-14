import os
import sys
import json
import uuid
import locale
import subprocess
import webbrowser
import threading
import re
import urllib.request
import zipfile
import shutil
import ctypes
from io import BytesIO
from html.parser import HTMLParser
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, colorchooser

try:
    import winreg
except ImportError:
    winreg = None

import pystray
from PIL import Image, ImageDraw, ImageTk


APP_NAME = "QuickNote"
APP_VERSION = "1.1.0"
WEBSITE_URL = "https://uaserver.pp.ua/quicknote/"
# У UA Project Manager має існувати проєкт зі slug quicknote та активний
# рекламний блок, прив'язаний до цього проєкту.
AD_API_URL = "https://uaserver.pp.ua/wp-json/uapm/v1/ad/quicknote"
GITHUB_RELEASE_API = "https://api.github.com/repos/portallcomua/QuickNote/releases/latest"


def check_for_updates(app):
    try:
        request = urllib.request.Request(
            GITHUB_RELEASE_API,
            headers={"Accept": "application/vnd.github+json", "User-Agent": "QuickNote-Updater"},
        )
        with urllib.request.urlopen(request, timeout=8) as response:
            release = json.loads(response.read().decode("utf-8"))
        latest = str(release.get("tag_name", "")).lstrip("vV").split("+", 1)[0]
        current = APP_VERSION.split("+", 1)[0]
        latest_parts = tuple(int(x) for x in re.findall(r"\d+", latest))
        current_parts = tuple(int(x) for x in re.findall(r"\d+", current))
        if latest_parts > current_parts:
            url = str(release.get("html_url") or "https://github.com/portallcomua/QuickNote/releases/latest")
            notes = str(release.get("body") or "").strip()

            def ask_user():
                message = f"Доступна QuickNote {latest}. Встановлена версія: {APP_VERSION}.\n\nВідкрити сторінку оновлення?"
                if notes:
                    message += "\n\n" + notes[:1200]
                if messagebox.askyesno(APP_NAME, message):
                    webbrowser.open(url, new=2)

            app.root.after(0, ask_user)
    except Exception:
        pass


if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
    EXE_PATH = sys.executable
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    EXE_PATH = os.path.abspath(__file__)


def _prepare_data_dir():
    portable_dir = os.path.join(APP_DIR, "QuickNoteData")
    legacy_tasks = os.path.join(APP_DIR, "tasks_data.json")
    legacy_config = os.path.join(APP_DIR, "config.json")
    candidates = [
        portable_dir,
        os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "QuickNote"),
    ]
    for candidate in candidates:
        try:
            os.makedirs(candidate, exist_ok=True)
            probe = os.path.join(candidate, ".write-test")
            with open(probe, "w", encoding="utf-8") as test_file:
                test_file.write("ok")
            os.remove(probe)
            for old_path, name in ((legacy_tasks, "tasks_data.json"), (legacy_config, "config.json")):
                new_path = os.path.join(candidate, name)
                if (
                    os.path.abspath(old_path) != os.path.abspath(new_path)
                    and os.path.exists(old_path)
                    and not os.path.exists(new_path)
                ):
                    shutil.copy2(old_path, new_path)
            return candidate
        except OSError:
            continue
    raise OSError("QuickNote cannot create a writable data directory")


DATA_DIR = _prepare_data_dir()
DATA_FILE = os.path.join(DATA_DIR, "tasks_data.json")
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")


TRANSLATIONS = {
    "uk": {
        "title": "Швидка Нотатка",
        "new_task": "+ Нова задача",
        "task_title_ph": "Назва задачі...",
        "task_text_ph": "Опис задачі...",
        "add_btn": "Додати",
        "cancel_btn": "Скасувати",
        "active_tab": "Активні",
        "archive_tab": "Архів",
        "done_btn": "✔ В архів",
        "compact_btn": "Швидка нотатка",
        "collapse_btn": "Згорнути",
        "close_btn": "×",
        "tray_archive": "Архів задач",
        "restore_btn": "↺ Відновити",
        "delete_btn": "✖ Видалити назавжди",
        "created": "Створено:",
        "completed": "Завершено:",
        "restored": "Відновлено:",
        "tray_show": "Відкрити / Сховати",
        "tray_admin": "Адмінка (колір і реклама)",
        "tray_lang": "Мова: Українська (змінити на EN)",
        "tray_autostart": "Автозапуск Windows",
        "tray_site": "Сайт програми",
        "tray_uninstall": "Видалити програму",
        "tray_exit": "Вихід",
        "uninstall_confirm": "Ви впевнені? Програма та папка з усіма даними будуть повністю видалені з комп'ютера.",
        "empty_active": "Немає активних задач",
        "empty_archive": "Архів порожній",
        "edit_btn": "✎ Редагувати",
        "backup_btn": "Резервна копія",
        "backup_export": "Експортувати всі дані",
        "backup_import": "Імпортувати резервну копію",
        "save_changes": "Зберегти зміни",
        "admin_title": "Адмінка QuickNote",
        "admin_bg": "Колір фону:",
        "admin_choose_bg": "Обрати колір фону",
        "admin_accent": "Акцентний колір:",
        "admin_choose_accent": "Обрати акцент",
        "admin_auto_text": "Колір тексту підібрано автоматично (WCAG контраст):",
        "admin_radius": "Заокруглення кутів (px):",
        "admin_uapm_show": "Показувати блок реклами UA Project Manager у розгорнутій нотатці",
        "admin_uapm_url": "URL API UA Project Manager:",
        "admin_uapm_fallback_title": "Резервний заголовок UAPM:",
        "admin_uapm_fallback_link": "Посилання UAPM:",
        "admin_reset_pos": "Скинути позицію кнопки",
        "admin_save": "Застосувати і зберегти",
        "ad_header": "Реклама · UA Project Manager",
        "ad_open": "Відкрити сайт",
        "open_link": "Відкрити посилання",
        "paste_btn": "Вставити",
        "copy_btn": "Копіювати",
    },
    "en": {
        "title": "QuickNote",
        "new_task": "+ New Task",
        "task_title_ph": "Task title...",
        "task_text_ph": "Task description...",
        "add_btn": "Add",
        "cancel_btn": "Cancel",
        "active_tab": "Active",
        "archive_tab": "Archive",
        "done_btn": "✔ Archive",
        "compact_btn": "Quick Note",
        "collapse_btn": "Minimize",
        "close_btn": "×",
        "tray_archive": "Task archive",
        "restore_btn": "↺ Restore",
        "delete_btn": "✖ Delete Forever",
        "created": "Created:",
        "completed": "Completed:",
        "restored": "Restored:",
        "tray_show": "Show / Hide",
        "tray_admin": "Admin (Theme & Ads)",
        "tray_lang": "Language: English (switch to UA)",
        "tray_autostart": "Windows Autostart",
        "tray_site": "Website",
        "tray_uninstall": "Uninstall App",
        "tray_exit": "Exit",
        "uninstall_confirm": "Are you sure? The app and its folder with all data will be permanently deleted.",
        "empty_active": "No active tasks",
        "empty_archive": "Archive is empty",
        "edit_btn": "✎ Edit",
        "backup_btn": "Backup",
        "backup_export": "Export all data",
        "backup_import": "Import backup",
        "save_changes": "Save changes",
        "admin_title": "QuickNote Admin",
        "admin_bg": "Background color:",
        "admin_choose_bg": "Pick background color",
        "admin_accent": "Accent color:",
        "admin_choose_accent": "Pick accent color",
        "admin_auto_text": "Auto-selected contrast text color:",
        "admin_radius": "Corner radius (px):",
        "admin_uapm_show": "Show UA Project Manager ad block in expanded notes",
        "admin_uapm_url": "UA Project Manager API URL:",
        "admin_uapm_fallback_title": "Fallback UAPM Title:",
        "admin_uapm_fallback_link": "Fallback UAPM Link:",
        "admin_reset_pos": "Reset button position",
        "admin_save": "Apply & Save",
        "ad_header": "Sponsored · UA Project Manager",
        "ad_open": "Open website",
        "open_link": "Open link",
        "paste_btn": "Paste",
        "copy_btn": "Copy",
    },
}


# ---------------------------------------------------------------------------
# Automatic Contrast & Adaptive Color Engine
# ---------------------------------------------------------------------------

def normalize_hex(value, fallback="#1e1e2e"):
    if not isinstance(value, str):
        return fallback
    cleaned = value.strip().lstrip("#")
    if re.fullmatch(r"[0-9a-fA-F]{3}", cleaned):
        cleaned = "".join(c * 2 for c in cleaned)
    if re.fullmatch(r"[0-9a-fA-F]{6}", cleaned):
        return "#" + cleaned.lower()
    return fallback


def hex_to_rgb(hex_color):
    norm = normalize_hex(hex_color)
    return int(norm[1:3], 16), int(norm[3:5], 16), int(norm[5:7], 16)


def rgb_to_hex(r, g, b):
    clamp = lambda v: max(0, min(255, int(round(v))))
    return "#{:02x}{:02x}{:02x}".format(clamp(r), clamp(g), clamp(b))


def mix_colors(hex_a, hex_b, weight_b):
    r1, g1, b1 = hex_to_rgb(hex_a)
    r2, g2, b2 = hex_to_rgb(hex_b)
    w = max(0.0, min(1.0, float(weight_b)))
    return rgb_to_hex(
        r1 * (1 - w) + r2 * w,
        g1 * (1 - w) + g2 * w,
        b1 * (1 - w) + b2 * w,
    )


def relative_luminance(hex_color):
    def to_lin(ch):
        s = ch / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = hex_to_rgb(hex_color)
    return 0.2126 * to_lin(r) + 0.7152 * to_lin(g) + 0.0722 * to_lin(b)


def contrast_ratio(hex_a, hex_b):
    la = relative_luminance(hex_a)
    lb = relative_luminance(hex_b)
    lighter = max(la, lb)
    darker = min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


def pick_best_ink(bg_hex, light_candidates=("#f8fafc", "#ffffff"), dark_candidates=("#0f172a", "#09090b")):
    best_color = dark_candidates[0]
    best_ratio = 0.0
    is_light = False
    for c in light_candidates:
        ratio = contrast_ratio(bg_hex, c)
        if ratio > best_ratio:
            best_ratio = ratio
            best_color = c
            is_light = True
    for c in dark_candidates:
        ratio = contrast_ratio(bg_hex, c)
        if ratio > best_ratio:
            best_ratio = ratio
            best_color = c
            is_light = False
    return best_color, is_light, round(best_ratio, 2)


def ensure_min_contrast(candidate, bg_a, bg_b, target_ink, min_ratio=4.6):
    for step in range(11):
        mixed = mix_colors(candidate, target_ink, step / 10.0)
        if contrast_ratio(mixed, bg_a) >= min_ratio and contrast_ratio(mixed, bg_b) >= min_ratio:
            return mixed
    return target_ink


def compute_adaptive_colors(bg_hex="#1e1e2e", accent_hex="#89b4fa"):
    bg = normalize_hex(bg_hex, "#1e1e2e")
    text, is_dark, ratio = pick_best_ink(bg)

    if is_dark:
        card = mix_colors(bg, "#ffffff", 0.07)
        card_hover = mix_colors(bg, "#ffffff", 0.13)
        input_bg = mix_colors(bg, "#000000", 0.22)
        border = mix_colors(bg, "#ffffff", 0.18)
    else:
        card = mix_colors(bg, "#0f172a", 0.05)
        card_hover = mix_colors(bg, "#0f172a", 0.10)
        input_bg = mix_colors("#ffffff", bg, 0.18)
        border = mix_colors(bg, "#0f172a", 0.15)

    subtext = ensure_min_contrast(mix_colors(text, bg, 0.32), bg, card, text, 4.6)

    accent = normalize_hex(accent_hex, "#89b4fa")
    if contrast_ratio(accent, card) < 2.3:
        accent = "#93c5fd" if is_dark else "#1d4ed8"
    accent_text, _, _ = pick_best_ink(accent, ("#ffffff", "#f8fafc"), ("#0f172a", "#09090b"))

    success = "#4ade80" if is_dark else "#16a34a"
    success_text, _, _ = pick_best_ink(success, ("#ffffff",), ("#052e16", "#09090b"))
    danger = "#fb7185" if is_dark else "#dc2626"
    danger_text, _, _ = pick_best_ink(danger, ("#ffffff",), ("#450a0a", "#09090b"))

    return {
        "is_dark": is_dark,
        "bg": bg,
        "card": card,
        "card_hover": card_hover,
        "input_bg": input_bg,
        "border": border,
        "text": text,
        "subtext": subtext,
        "accent": accent,
        "accent_text": accent_text,
        "success": success,
        "success_text": success_text,
        "danger": danger,
        "danger_text": danger_text,
        "contrast_ratio": ratio,
    }


COLORS = compute_adaptive_colors("#1e1e2e", "#89b4fa")


def apply_windows_rounded_corners(tk_window, radius=14):
    """Apply native rounded corners on Windows 11 DWM when supported."""
    if sys.platform != "win32":
        return
    try:
        tk_window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(tk_window.winfo_id()) or tk_window.winfo_id()
        DWMWA_WINDOW_CORNER_PREFERENCE = 33
        DWMWCP_ROUND = 2 if radius >= 8 else 3
        pref = ctypes.c_int(DWMWCP_ROUND)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd,
            DWMWA_WINDOW_CORNER_PREFERENCE,
            ctypes.byref(pref),
            ctypes.sizeof(pref),
        )
    except Exception:
        pass


def draw_rounded_rect(canvas, x1, y1, x2, y2, radius, **kwargs):
    r = max(0, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **kwargs)


def get_system_lang():
    try:
        lang = locale.getlocale()[0]
        if lang and lang.lower().startswith(("uk", "ru")):
            return "uk"
    except Exception:
        pass
    return "en"


def set_autostart(enable=True):
    if winreg is None:
        return False
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enable:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{EXE_PATH}"')
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def check_autostart():
    if winreg is None:
        return False
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ
        ) as key:
            winreg.QueryValueEx(key, APP_NAME)
        return True
    except OSError:
        return False


def resource_path(relative_path):
    base = getattr(sys, "_MEIPASS", APP_DIR)
    return os.path.join(base, relative_path)


def attach_clipboard_menu(widget, root_window=None, editable=True):
    """
    Layout-independent Ctrl+C / Ctrl+V / Ctrl+X / Ctrl+A support for Windows
    (works on Ukrainian, Russian, and English layouts even with overrideredirect).
    """

    def focus_widget(event=None):
        try:
            if root_window is not None:
                root_window.focus_force()
            widget.focus_set()
        except Exception:
            pass

    def selected_text():
        try:
            if isinstance(widget, tk.Entry):
                return widget.selection_get() if widget.selection_present() else ""
            if widget.tag_ranges("sel"):
                return widget.get("sel.first", "sel.last")
        except tk.TclError:
            pass
        return ""

    def copy(event=None):
        value = selected_text()
        if value:
            try:
                widget.clipboard_clear()
                widget.clipboard_append(value)
                widget.update_idletasks()
            except tk.TclError:
                pass
        return "break"

    def cut(event=None):
        if not editable:
            return "break"
        value = selected_text()
        if value:
            copy()
            try:
                widget.delete("sel.first", "sel.last")
            except tk.TclError:
                pass
        return "break"

    def paste(event=None):
        if not editable:
            return "break"
        try:
            value = widget.clipboard_get()
        except (tk.TclError, OSError):
            return "break"
        if not value:
            return "break"
        try:
            if isinstance(widget, tk.Entry):
                if widget.selection_present():
                    widget.delete("sel.first", "sel.last")
                widget.insert(tk.INSERT, value.replace("\r\n", " ").replace("\n", " "))
            else:
                try:
                    widget.delete("sel.first", "sel.last")
                except tk.TclError:
                    pass
                widget.insert(tk.INSERT, value)
        except tk.TclError:
            pass
        return "break"

    def select_all(event=None):
        try:
            if isinstance(widget, tk.Entry):
                widget.select_range(0, tk.END)
                widget.icursor(tk.END)
            else:
                widget.tag_add("sel", "1.0", "end-1c")
        except tk.TclError:
            pass
        return "break"

    def on_ctrl_keypress(event):
        # Windows hardware keycodes: A=65, C=67, V=86, X=88 (independent of layout!)
        code = getattr(event, "keycode", 0)
        sym = (getattr(event, "keysym", "") or "").lower()
        if code == 67 or sym == "c":
            return copy()
        if code == 65 or sym == "a":
            return select_all()
        if editable and (code == 86 or sym == "v"):
            return paste()
        if editable and (code == 88 or sym == "x"):
            return cut()
        return None

    menu = tk.Menu(widget, tearoff=0)
    if editable:
        menu.add_command(label="Вирізати (Ctrl+X)", command=cut)
    menu.add_command(label="Копіювати (Ctrl+C)", command=copy)
    if editable:
        menu.add_command(label="Вставити (Ctrl+V)", command=paste)
    menu.add_separator()
    menu.add_command(label="Виділити все (Ctrl+A)", command=select_all)

    widget.bind("<Button-1>", focus_widget, add="+")
    widget.bind("<Control-KeyPress>", on_ctrl_keypress)
    widget.bind("<<Copy>>", copy)
    widget.bind("<Control-c>", copy)
    widget.bind("<Control-C>", copy)
    widget.bind("<Control-a>", select_all)
    widget.bind("<Control-A>", select_all)
    if editable:
        widget.bind("<<Paste>>", paste)
        widget.bind("<<Cut>>", cut)
        widget.bind("<Control-v>", paste)
        widget.bind("<Control-V>", paste)
        widget.bind("<Control-x>", cut)
        widget.bind("<Control-X>", cut)

    def show_menu(event):
        focus_widget()
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    widget.bind("<Button-3>", show_menu)


class AdvertisementParser(HTMLParser):
    """Extract clickable image or readable text from the UA Project Manager banner."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.image_url = ""
        self.link_url = ""
        self.text_parts = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag.lower() == "a":
            self.link_url = attrs.get("href", self.link_url)
        elif tag.lower() == "img":
            self.image_url = attrs.get("src", self.image_url)
            self.link_url = self.link_url or attrs.get("href", "")

    def handle_data(self, data):
        value = data.strip()
        if value:
            self.text_parts.append(value)


def create_tray_icon():
    icon_file = resource_path("icon.png")
    if os.path.exists(icon_file):
        return Image.open(icon_file).resize((64, 64), Image.Resampling.LANCZOS)
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    dc = ImageDraw.Draw(img)
    dc.rounded_rectangle([4, 4, 60, 60], radius=14, fill="#89b4fa")
    dc.line([18, 32, 28, 42, 46, 22], fill="#11111b", width=6)
    return img


class TaskApp:
    def __init__(self):
        self.config = self.load_config()
        self.lang = self.config.get("lang", get_system_lang())
        if self.lang not in TRANSLATIONS:
            self.lang = get_system_lang()

        self.refresh_colors_from_config()

        self.data_recovery_path = ""
        self.editing_task_id = None
        self.tasks = self.load_tasks()
        self.current_tab = "active"
        self.expanded_ids = set()
        self.is_maximized = False
        self.prev_geometry = None
        self.admin_window = None

        self.ad_active = False
        self.ad_url = ""
        self.ad_text = ""
        self.ad_image_bytes = None
        self.ad_note_photos = []

        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=COLORS["bg"])

        # Clamp and restore exact saved floating button position
        saved_x, saved_y = self.get_clamped_position(
            self.config.get("window_x"),
            self.config.get("window_y"),
            196,
            46,
        )
        self.config["window_x"] = saved_x
        self.config["window_y"] = saved_y
        self.root.geometry(f"196x46+{saved_x}+{saved_y}")

        self.setup_ui()
        self.render_tasks()
        self.setup_tray()
        apply_windows_rounded_corners(self.root, self.get_corner_radius())

        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)
        self.root.report_callback_exception = self._report_callback_exception
        if self.data_recovery_path:
            self.root.after(500, self.show_data_recovery_notice)

    def get_corner_radius(self):
        try:
            r = int(self.config.get("border_radius", 14))
            return max(4, min(24, r))
        except (TypeError, ValueError):
            return 14

    def refresh_colors_from_config(self):
        global COLORS
        bg = self.config.get("bg_color", "#1e1e2e")
        accent = self.config.get("accent_color", "#89b4fa")
        COLORS = compute_adaptive_colors(bg, accent)

    def get_clamped_position(self, raw_x, raw_y, width, height):
        screen_w = max(640, self.root.winfo_screenwidth())
        screen_h = max(480, self.root.winfo_screenheight())
        try:
            x = int(raw_x)
            y = int(raw_y)
        except (TypeError, ValueError):
            x = screen_w - width - 24
            y = 24
        x = max(8, min(x, screen_w - width - 8))
        y = max(8, min(y, screen_h - height - 8))
        return x, y

    def _report_callback_exception(self, exc, value, tb):
        try:
            import traceback
            log_path = os.path.join(DATA_DIR, "QuickNote-error.log")
            with open(log_path, "a", encoding="utf-8") as log:
                log.write("\n[" + datetime.now().isoformat() + "]\n")
                traceback.print_exception(exc, value, tb, file=log)
        except Exception:
            pass
        try:
            messagebox.showerror(
                APP_NAME,
                "Сталася помилка. Журнал: " + os.path.join(DATA_DIR, "QuickNote-error.log"),
            )
        except Exception:
            pass

    def t(self, key):
        return TRANSLATIONS[self.lang].get(key, key)

    def load_config(self):
        defaults = {
            "lang": get_system_lang(),
            "first_run": False,
            "bg_color": "#1e1e2e",
            "accent_color": "#89b4fa",
            "border_radius": 14,
        }
        if not os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "w", encoding="utf-8") as file:
                json.dump(defaults, file, ensure_ascii=False, indent=2)
            set_autostart(True)
            return defaults
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as file:
                loaded = json.load(file)
            if isinstance(loaded, dict):
                defaults.update(loaded)
            return defaults
        except (OSError, json.JSONDecodeError):
            return defaults

    def save_config(self):
        self.config["lang"] = self.lang
        temp_file = CONFIG_FILE + ".tmp"
        with open(temp_file, "w", encoding="utf-8") as file:
            json.dump(self.config, file, ensure_ascii=False, indent=2)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_file, CONFIG_FILE)

    def load_tasks(self):
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as file:
                    data = json.load(file)
                if isinstance(data, list):
                    return data
                raise json.JSONDecodeError("Expected a JSON list", "", 0)
            except json.JSONDecodeError:
                backup = DATA_FILE + ".corrupt-" + datetime.now().strftime("%Y%m%d-%H%M%S")
                try:
                    os.replace(DATA_FILE, backup)
                    self.data_recovery_path = backup
                except OSError:
                    pass
                return []
            except OSError:
                return []
        return []

    def show_data_recovery_notice(self):
        if not self.data_recovery_path:
            return
        if self.lang == "uk":
            message = "Файл задач пошкоджений або має неправильний формат. QuickNote зберіг його копію тут:\n" + self.data_recovery_path
            title = "Відновлення даних"
        else:
            message = "The task file is damaged or has an invalid format. QuickNote preserved a copy here:\n" + self.data_recovery_path
            title = "Data recovery"
        messagebox.showwarning(title, message)

    def save_tasks(self):
        temp_file = DATA_FILE + ".tmp"
        with open(temp_file, "w", encoding="utf-8") as file:
            json.dump(self.tasks, file, ensure_ascii=False, indent=2)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_file, DATA_FILE)

    def setup_ui(self):
        self.main_container = tk.Frame(
            self.root, bg=COLORS["bg"], highlightbackground=COLORS["border"], highlightthickness=1
        )
        main_container = self.main_container

        # Верхня панель: перетягування (з фіксацією позиції) та кнопки вікна.
        self.header = tk.Frame(main_container, bg=COLORS["card"], height=38)
        self.header.pack(fill="x")
        self.header.bind("<ButtonPress-1>", self.start_move)
        self.header.bind("<B1-Motion>", self.do_move)
        self.header.bind("<ButtonRelease-1>", self.finish_move)

        self.title_lbl = tk.Label(
            self.header,
            text=self.t("title"),
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=("Segoe UI", 10, "bold"),
        )
        self.title_lbl.pack(side="left", padx=10, pady=6)
        self.title_lbl.bind("<ButtonPress-1>", self.start_move)
        self.title_lbl.bind("<B1-Motion>", self.do_move)
        self.title_lbl.bind("<ButtonRelease-1>", self.finish_move)

        self.btn_close = tk.Button(
            self.header,
            text=self.t("close_btn"),
            bg=COLORS["card"],
            fg=COLORS["danger"],
            bd=0,
            font=("Segoe UI", 12, "bold"),
            command=self.close_to_tray,
            cursor="hand2",
        )
        self.btn_close.pack(side="right", padx=5)

        self.btn_collapse = tk.Button(
            self.header,
            text=self.t("collapse_btn"),
            bg=COLORS["card"],
            fg=COLORS["text"],
            bd=0,
            font=("Segoe UI", 8),
            command=self.collapse_tasks,
            cursor="hand2",
        )
        self.btn_collapse.pack(side="right", padx=4)

        self.btn_max = tk.Button(
            self.header,
            text="▢",
            bg=COLORS["card"],
            fg=COLORS["text"],
            bd=0,
            font=("Segoe UI", 10),
            command=self.toggle_maximize,
            cursor="hand2",
        )
        self.btn_max.pack(side="right", padx=3)

        self.btn_admin = tk.Button(
            self.header,
            text="⚙",
            bg=COLORS["card"],
            fg=COLORS["accent"],
            bd=0,
            font=("Segoe UI", 11),
            command=self.open_admin_settings,
            cursor="hand2",
        )
        self.btn_admin.pack(side="right", padx=4)

        # Панель навігації.
        self.nav_frame = tk.Frame(main_container, bg=COLORS["bg"])
        self.nav_frame.pack(fill="x", padx=10, pady=8)

        self.btn_new = tk.Button(
            self.nav_frame,
            text=self.t("new_task"),
            bg=COLORS["accent"],
            fg=COLORS["accent_text"],
            font=("Segoe UI", 9, "bold"),
            bd=0,
            padx=10,
            pady=5,
            cursor="hand2",
            command=self.toggle_add_form,
        )
        self.btn_new.pack(side="left")

        self.btn_tab = tk.Button(
            self.nav_frame,
            text=self.t("archive_tab"),
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=("Segoe UI", 8, "bold"),
            bd=0,
            padx=8,
            pady=5,
            cursor="hand2",
            command=self.switch_tab,
        )
        self.btn_tab.pack(side="left", padx=(6, 0))

        self.backup_menu = tk.Menu(self.root, tearoff=0)
        self.backup_menu.add_command(label=self.t("backup_export"), command=self.export_backup)
        self.backup_menu.add_command(label=self.t("backup_import"), command=self.import_backup)
        self.btn_backup = tk.Button(
            self.nav_frame,
            text=self.t("backup_btn"),
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=("Segoe UI", 8),
            bd=0,
            padx=8,
            pady=5,
            cursor="hand2",
            command=lambda: self.backup_menu.tk_popup(
                self.btn_backup.winfo_rootx(),
                self.btn_backup.winfo_rooty() + self.btn_backup.winfo_height(),
            ),
        )
        self.btn_backup.pack(side="right")

        # Форма створення / редагування задачі з надійним Ctrl+C / Ctrl+V.
        self.add_frame = tk.Frame(main_container, bg=COLORS["card"], padx=10, pady=10)

        self.entry_title = tk.Entry(
            self.add_frame,
            bg=COLORS["input_bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            font=("Segoe UI", 10),
            bd=0,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"],
        )
        self.entry_title.pack(fill="x", pady=(0, 6), ipady=5)

        self.text_desc = tk.Text(
            self.add_frame,
            bg=COLORS["input_bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            font=("Segoe UI", 9),
            height=4,
            bd=0,
            wrap="word",
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"],
        )
        self.text_desc.pack(fill="x", pady=(0, 8))

        attach_clipboard_menu(self.entry_title, root_window=self.root, editable=True)
        attach_clipboard_menu(self.text_desc, root_window=self.root, editable=True)

        self.form_btns = tk.Frame(self.add_frame, bg=COLORS["card"])
        self.form_btns.pack(fill="x")

        self.btn_save_task = tk.Button(
            self.form_btns,
            text=self.t("add_btn"),
            bg=COLORS["success"],
            fg=COLORS["success_text"],
            font=("Segoe UI", 9, "bold"),
            bd=0,
            padx=12,
            pady=4,
            cursor="hand2",
            command=self.add_task,
        )
        self.btn_save_task.pack(side="left")

        self.btn_paste_desc = tk.Button(
            self.form_btns,
            text=self.t("paste_btn"),
            bg=COLORS["input_bg"],
            fg=COLORS["text"],
            font=("Segoe UI", 8),
            bd=0,
            padx=8,
            pady=4,
            cursor="hand2",
            command=self.paste_into_focused_field,
        )
        self.btn_paste_desc.pack(side="left", padx=(6, 0))

        self.btn_cancel_task = tk.Button(
            self.form_btns,
            text=self.t("cancel_btn"),
            bg=COLORS["border"],
            fg=COLORS["text"],
            font=("Segoe UI", 9),
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=self.toggle_add_form,
        )
        self.btn_cancel_task.pack(side="right")

        # Список задач зі смугою прокручування.
        self.canvas = tk.Canvas(main_container, bg=COLORS["bg"], highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(main_container, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg=COLORS["bg"])

        self.scrollable_frame.bind(
            "<Configure>",
            lambda event: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas_window = self.canvas.create_window(
            (0, 0), window=self.scrollable_frame, anchor="nw"
        )
        self.canvas.bind(
            "<Configure>",
            lambda event: self.canvas.itemconfig(self.canvas_window, width=event.width),
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=(0, 10))
        self.scrollbar.pack(side="right", fill="y", pady=(0, 10))

        self.canvas.bind_all(
            "<MouseWheel>",
            lambda event: self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units"),
        )

        # Завантаження реклами з UA Project Manager у фоні.
        self.root.after(800, self.load_advertisement)

        # Компактна плаваюча кнопка із заокругленими кутами.
        self.compact_frame = tk.Frame(self.root, bg=COLORS["bg"])
        self.compact_canvas = tk.Canvas(
            self.compact_frame,
            width=196,
            height=46,
            bg=COLORS["bg"],
            highlightthickness=0,
            cursor="hand2",
        )
        self.compact_canvas.pack(fill="both", expand=True)
        self._draw_compact_button()

        self.compact_canvas.bind("<ButtonPress-1>", self.start_compact_interaction)
        self.compact_canvas.bind("<B1-Motion>", self.move_compact_button)
        self.compact_canvas.bind("<ButtonRelease-1>", self.finish_compact_interaction)

        self.compact_frame.pack(fill="both", expand=True)
        self.main_container.pack_forget()

    def _draw_compact_button(self):
        self.compact_canvas.delete("all")
        radius = self.get_corner_radius()
        self.compact_canvas.configure(bg=COLORS["bg"])
        draw_rounded_rect(
            self.compact_canvas,
            2,
            2,
            194,
            44,
            radius,
            fill=COLORS["accent"],
            outline=COLORS["border"],
            width=1,
        )
        self.compact_canvas.create_text(
            98,
            23,
            text=self.t("compact_btn"),
            fill=COLORS["accent_text"],
            font=("Segoe UI", 10, "bold"),
        )

    def paste_into_focused_field(self):
        try:
            clip = self.root.clipboard_get()
        except Exception:
            return
        focused = self.root.focus_get()
        target = self.text_desc if focused == self.text_desc else self.entry_title
        self.root.focus_force()
        target.focus_set()
        if isinstance(target, tk.Entry):
            target.insert(tk.INSERT, clip.replace("\r\n", " ").replace("\n", " "))
        else:
            target.insert(tk.INSERT, clip)

    # Перетягування та гарантована фіксація позиції кнопки.
    def start_compact_interaction(self, event):
        self.compact_drag_start = (event.x_root, event.y_root)
        self.compact_window_start = (self.root.winfo_x(), self.root.winfo_y())
        self.compact_dragged = False
        return "break"

    def move_compact_button(self, event):
        start_x, start_y = self.compact_drag_start
        dx, dy = event.x_root - start_x, event.y_root - start_y
        if abs(dx) + abs(dy) >= 4:
            self.compact_dragged = True
        if self.compact_dragged:
            origin_x, origin_y = self.compact_window_start
            nx, ny = self.get_clamped_position(origin_x + dx, origin_y + dy, 196, 46)
            self.root.geometry(f"196x46+{nx}+{ny}")
        return "break"

    def finish_compact_interaction(self, event):
        if self.compact_dragged:
            self.root.update_idletasks()
            self.save_window_position()
        else:
            self.open_tasks()
        return "break"

    def save_window_position(self):
        self.root.update_idletasks()
        x, y = self.get_clamped_position(
            self.root.winfo_x(), self.root.winfo_y(), 196, 46
        )
        self.config["window_x"] = x
        self.config["window_y"] = y
        self.save_config()

    def start_move(self, event):
        if not self.is_maximized:
            self.drag_origin_ptr = (event.x_root, event.y_root)
            self.drag_origin_win = (self.root.winfo_x(), self.root.winfo_y())
            self.header_dragged = False

    def do_move(self, event):
        if not self.is_maximized and hasattr(self, "drag_origin_ptr"):
            dx = event.x_root - self.drag_origin_ptr[0]
            dy = event.y_root - self.drag_origin_ptr[1]
            if abs(dx) + abs(dy) >= 3:
                self.header_dragged = True
            nx, ny = self.get_clamped_position(
                self.drag_origin_win[0] + dx,
                self.drag_origin_win[1] + dy,
                self.root.winfo_width(),
                self.root.winfo_height(),
            )
            self.root.geometry(f"+{nx}+{ny}")

    def finish_move(self, event):
        if getattr(self, "header_dragged", False):
            self.save_window_position()
            self.header_dragged = False

    def toggle_maximize(self):
        if not self.is_maximized:
            self.prev_geometry = self.root.geometry()
            screen_w = self.root.winfo_screenwidth()
            screen_h = self.root.winfo_screenheight()
            self.root.geometry(f"{screen_w}x{screen_h - 40}+0+0")
            self.is_maximized = True
        else:
            if self.prev_geometry:
                self.root.geometry(self.prev_geometry)
            self.is_maximized = False

    def open_tasks(self, tab="active"):
        self.compact_frame.pack_forget()
        self.current_tab = tab
        self.render_tasks()
        self.main_container.pack(fill="both", expand=True)
        wx, wy = self.get_clamped_position(
            self.config.get("window_x", self.root.winfo_x()),
            self.config.get("window_y", self.root.winfo_y()),
            360,
            520,
        )
        self.root.geometry(f"360x520+{wx}+{wy}")
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        apply_windows_rounded_corners(self.root, self.get_corner_radius())

    def collapse_tasks(self):
        self.main_container.pack_forget()
        self.compact_frame.pack(fill="both", expand=True)
        bx, by = self.get_clamped_position(
            self.config.get("window_x", self.root.winfo_x()),
            self.config.get("window_y", self.root.winfo_y()),
            196,
            46,
        )
        self.root.geometry(f"196x46+{bx}+{by}")
        self._draw_compact_button()
        self.root.deiconify()
        self.root.lift()
        apply_windows_rounded_corners(self.root, self.get_corner_radius())

    def close_to_tray(self):
        self.save_window_position()
        self.root.withdraw()

    def hide_window(self):
        self.close_to_tray()

    def toggle_window(self):
        if self.root.state() == "withdrawn":
            self.root.deiconify()
            self.collapse_tasks()
        else:
            self.close_to_tray()

    def open_archive_from_tray(self):
        self.root.after(0, lambda: self.open_tasks("archive"))

    def toggle_add_form(self):
        if self.add_frame.winfo_ismapped():
            self.add_frame.pack_forget()
        else:
            self.editing_task_id = None
            self.btn_save_task.config(text=self.t("add_btn"))
            self.entry_title.delete(0, tk.END)
            self.text_desc.delete("1.0", tk.END)
            self.add_frame.pack(fill="x", padx=10, pady=(0, 8), before=self.canvas)
            self.root.focus_force()
            self.entry_title.focus_set()

    def add_task(self):
        title = self.entry_title.get().strip()
        description = self.text_desc.get("1.0", tk.END).strip()
        if not title:
            self.root.focus_force()
            self.entry_title.focus_set()
            return
        if self.editing_task_id:
            for task in self.tasks:
                if task.get("id") == self.editing_task_id:
                    task["title"] = title
                    task["text"] = description
                    task["updated_at"] = datetime.now().strftime("%d-%m-%Y %H:%M")
                    break
            self.editing_task_id = None
        else:
            now_str = datetime.now().strftime("%d-%m-%Y %H:%M")
            self.tasks.insert(
                0,
                {
                    "id": str(uuid.uuid4()),
                    "title": title,
                    "text": description,
                    "created_at": now_str,
                    "completed_at": None,
                    "restored_at": None,
                    "status": "active",
                },
            )
        self.save_tasks()
        self.add_frame.pack_forget()
        self.btn_save_task.config(text=self.t("add_btn"))
        self.render_tasks()

    def edit_task(self, task_id):
        task = next((item for item in self.tasks if item.get("id") == task_id), None)
        if not task:
            return
        self.editing_task_id = task_id
        self.entry_title.delete(0, tk.END)
        self.entry_title.insert(0, task.get("title", ""))
        self.text_desc.delete("1.0", tk.END)
        self.text_desc.insert("1.0", task.get("text", ""))
        self.btn_save_task.config(text=self.t("save_changes"))
        if not self.add_frame.winfo_ismapped():
            self.add_frame.pack(fill="x", padx=10, pady=(0, 8), before=self.canvas)
        self.root.focus_force()
        self.entry_title.focus_set()

    def switch_tab(self):
        self.current_tab = "archive" if self.current_tab == "active" else "active"
        self.btn_tab.config(
            text=self.t("active_tab") if self.current_tab == "archive" else self.t("archive_tab")
        )
        self.render_tasks()

    def toggle_expand(self, task_id):
        if task_id in self.expanded_ids:
            self.expanded_ids.remove(task_id)
        else:
            self.expanded_ids.add(task_id)
        self.render_tasks()

    def complete_task(self, task_id):
        for task in self.tasks:
            if task.get("id") == task_id:
                task["status"] = "archive"
                task["completed_at"] = datetime.now().strftime("%d-%m-%Y %H:%M")
                break
        self.expanded_ids.discard(task_id)
        self.save_tasks()
        self.render_tasks()

    def restore_task(self, task_id):
        for task in self.tasks:
            if task.get("id") == task_id:
                task["status"] = "active"
                task["restored_at"] = datetime.now().strftime("%d-%m-%Y %H:%M")
                break
        self.expanded_ids.discard(task_id)
        self.save_tasks()
        self.render_tasks()

    def delete_forever(self, task_id):
        self.tasks = [task for task in self.tasks if task.get("id") != task_id]
        self.expanded_ids.discard(task_id)
        self.save_tasks()
        self.render_tasks()

    # -----------------------------------------------------------------------
    # UA Project Manager Integration (for Expanded Note Ad Block)
    # -----------------------------------------------------------------------

    def load_advertisement(self):
        threading.Thread(target=self._fetch_advertisement, daemon=True).start()

    def _fetch_advertisement(self):
        try:
            request = urllib.request.Request(
                AD_API_URL,
                headers={"User-Agent": f"QuickNote/{APP_VERSION}", "Accept": "application/json"},
            )
            with urllib.request.urlopen(request, timeout=6) as response:
                if response.status != 200:
                    return
                payload = json.loads(response.read(512 * 1024).decode("utf-8"))

            if not payload.get("active") or not payload.get("html"):
                self.root.after(0, lambda: self._store_advertisement(False, "", None, ""))
                return

            parser = AdvertisementParser()
            parser.feed(str(payload.get("html", "")))
            image_data = None
            if parser.image_url:
                image_url = parser.image_url.strip()
                if image_url.startswith(("https://", "http://")):
                    image_request = urllib.request.Request(
                        image_url, headers={"User-Agent": f"QuickNote/{APP_VERSION}"}
                    )
                    with urllib.request.urlopen(image_request, timeout=5) as image_response:
                        image_data = image_response.read(2 * 1024 * 1024 + 1)
                    if len(image_data) > 2 * 1024 * 1024:
                        image_data = None

            text_value = " ".join(parser.text_parts)
            self.root.after(
                0,
                lambda: self._store_advertisement(True, parser.link_url, image_data, text_value),
            )
        except Exception:
            return

    def _store_advertisement(self, active, link_url, image_data, text_value):
        self.ad_active = active
        self.ad_url = link_url if link_url.startswith(("https://", "http://")) else ""
        self.ad_image_bytes = image_data
        self.ad_text = text_value
        if self.expanded_ids and self.main_container.winfo_ismapped():
            self.render_tasks()

    def _render_note_ad_block(self, parent_card):
        if not self.ad_active or (not self.ad_image_bytes and not self.ad_text):
            return

        ad_box = tk.Frame(
            parent_card,
            bg=COLORS["input_bg"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=8,
            pady=6,
        )
        ad_box.pack(fill="x", pady=(8, 0))

        tk.Label(
            ad_box,
            text=self.t("ad_header"),
            bg=COLORS["input_bg"],
            fg=COLORS["subtext"],
            font=("Segoe UI", 7, "bold"),
            anchor="w",
        ).pack(fill="x")

        if self.ad_image_bytes:
            try:
                image = Image.open(BytesIO(self.ad_image_bytes)).convert("RGB")
                image.thumbnail((280, 56), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(image)
                self.ad_note_photos.append(photo)
                img_lbl = tk.Label(
                    ad_box, image=photo, bg=COLORS["input_bg"], cursor="hand2"
                )
                img_lbl.pack(fill="x", pady=(4, 2))
                if self.ad_url:
                    img_lbl.bind(
                        "<Button-1>",
                        lambda e, url=self.ad_url: (webbrowser.open(url, new=2), "break")[1],
                    )
                return
            except Exception:
                pass

        if self.ad_text:
            text_lbl = tk.Label(
                ad_box,
                text=self.ad_text[:180],
                bg=COLORS["input_bg"],
                fg=COLORS["text"],
                font=("Segoe UI", 8),
                anchor="w",
                justify="left",
                wraplength=290,
            )
            text_lbl.pack(fill="x", pady=(2, 4))

        if self.ad_url and self.ad_url.startswith(("https://", "http://")):
            link_btn = tk.Button(
                ad_box,
                text=self.t("ad_open"),
                bg=COLORS["accent"],
                fg=COLORS["accent_text"],
                font=("Segoe UI", 8, "bold"),
                bd=0,
                padx=8,
                pady=2,
                cursor="hand2",
                command=lambda url=self.ad_url: webbrowser.open(url, new=2),
            )
            link_btn.pack(anchor="e")

    # -----------------------------------------------------------------------
    # Render Tasks & Links
    # -----------------------------------------------------------------------

    def render_tasks(self):
        self.ad_note_photos = []
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()

        filtered = [task for task in self.tasks if task.get("status") == self.current_tab]

        if not filtered:
            empty_text = (
                self.t("empty_active") if self.current_tab == "active" else self.t("empty_archive")
            )
            tk.Label(
                self.scrollable_frame,
                text=empty_text,
                bg=COLORS["bg"],
                fg=COLORS["subtext"],
                font=("Segoe UI", 9),
            ).pack(pady=30)
            return

        url_pattern = re.compile(r"https?://[^\s<>\"']+|www\.[^\s<>\"']+", re.IGNORECASE)

        for task in filtered:
            task_id = task.get("id")
            card = tk.Frame(
                self.scrollable_frame,
                bg=COLORS["card"],
                highlightbackground=COLORS["border"],
                highlightthickness=1,
                padx=10,
                pady=8,
            )
            card.pack(fill="x", pady=4, padx=(0, 6))

            header_lbl = tk.Label(
                card,
                text=task.get("title", "(без назви)"),
                bg=COLORS["card"],
                fg=COLORS["text"],
                font=("Segoe UI", 10, "bold"),
                anchor="w",
                cursor="hand2",
                wraplength=295,
                justify="left",
            )
            header_lbl.pack(fill="x")
            header_lbl.bind("<Button-1>", lambda event, tid=task_id: self.toggle_expand(tid))

            date_info = f"{self.t('created')} {task.get('created_at', '')}"
            if task.get("restored_at") and task.get("status") == "active":
                date_info += f" | {self.t('restored')} {task['restored_at']}"
            if task.get("completed_at") and task.get("status") == "archive":
                date_info += f"\n{self.t('completed')} {task['completed_at']}"

            date_lbl = tk.Label(
                card,
                text=date_info,
                bg=COLORS["card"],
                fg=COLORS["subtext"],
                font=("Segoe UI", 8),
                anchor="w",
                justify="left",
                cursor="hand2",
            )
            date_lbl.pack(fill="x", pady=(2, 0))
            date_lbl.bind("<Button-1>", lambda event, tid=task_id: self.toggle_expand(tid))

            if task_id in self.expanded_ids:
                description = task.get("text", "")
                found_urls = []
                if description:
                    desc_view = tk.Text(
                        card,
                        bg=COLORS["card"],
                        fg=COLORS["text"],
                        font=("Segoe UI", 9),
                        bd=0,
                        highlightthickness=0,
                        relief="flat",
                        wrap="word",
                        height=min(10, max(2, description.count("\n") + 2)),
                        cursor="xterm",
                        padx=0,
                        pady=2,
                        selectbackground=COLORS["accent"],
                        selectforeground=COLORS["accent_text"],
                    )
                    pos = 0
                    url_index = 0
                    for match in url_pattern.finditer(description):
                        desc_view.insert("end", description[pos:match.start()])
                        raw = match.group(0)
                        url = raw.rstrip(".,;:!?)]}»\"'")
                        tail = raw[len(url):]
                        if url:
                            start = desc_view.index("end-1c")
                            desc_view.insert("end", url)
                            finish = desc_view.index("end-1c")
                            tag_name = f"url_{url_index}"
                            url_index += 1
                            desc_view.tag_add(tag_name, start, finish)
                            desc_view.tag_config(tag_name, foreground=COLORS["accent"], underline=True)
                            target = (
                                url
                                if url.lower().startswith(("http://", "https://"))
                                else "https://" + url
                            )
                            found_urls.append(target)

                            def open_url(event, link=target):
                                webbrowser.open(link, new=2)
                                return "break"

                            desc_view.tag_bind(tag_name, "<Button-1>", open_url)
                            desc_view.tag_bind(
                                tag_name, "<Enter>", lambda event, w=desc_view: w.config(cursor="hand2")
                            )
                            desc_view.tag_bind(
                                tag_name, "<Leave>", lambda event, w=desc_view: w.config(cursor="xterm")
                            )
                        desc_view.insert("end", tail)
                        pos = match.end()
                    desc_view.insert("end", description[pos:])

                    def readonly_key_guard(event):
                        # Allow Ctrl+C and Ctrl+A in read-only note descriptions
                        if (event.state & 0x4) and getattr(event, "keycode", 0) in (67, 65):
                            return None
                        return "break"

                    attach_clipboard_menu(desc_view, root_window=self.root, editable=False)
                    desc_view.bind("<Key>", readonly_key_guard)
                    desc_view.pack(fill="x", pady=(6, 4))

                if found_urls:
                    links_row = tk.Frame(card, bg=COLORS["card"])
                    links_row.pack(fill="x", pady=(0, 6))
                    for idx, link_url in enumerate(found_urls[:3]):
                        short = link_url.replace("https://", "").replace("http://", "")[:26]
                        tk.Button(
                            links_row,
                            text=f"↗ {short}",
                            bg=COLORS["input_bg"],
                            fg=COLORS["accent"],
                            font=("Segoe UI", 8, "underline"),
                            bd=0,
                            padx=6,
                            pady=2,
                            cursor="hand2",
                            command=lambda u=link_url: webbrowser.open(u, new=2),
                        ).pack(side="left", padx=(0, 4))

                btn_row = tk.Frame(card, bg=COLORS["card"])
                btn_row.pack(fill="x", pady=(4, 0))

                tk.Button(
                    btn_row,
                    text=self.t("edit_btn"),
                    bg=COLORS["accent"],
                    fg=COLORS["accent_text"],
                    font=("Segoe UI", 8, "bold"),
                    bd=0,
                    padx=8,
                    pady=3,
                    cursor="hand2",
                    command=lambda tid=task_id: self.edit_task(tid),
                ).pack(side="left", padx=(0, 6))

                if self.current_tab == "active":
                    tk.Button(
                        btn_row,
                        text=self.t("done_btn"),
                        bg=COLORS["success"],
                        fg=COLORS["success_text"],
                        font=("Segoe UI", 8, "bold"),
                        bd=0,
                        padx=8,
                        pady=3,
                        cursor="hand2",
                        command=lambda tid=task_id: self.complete_task(tid),
                    ).pack(side="left")
                else:
                    tk.Button(
                        btn_row,
                        text=self.t("restore_btn"),
                        bg=COLORS["accent"],
                        fg=COLORS["accent_text"],
                        font=("Segoe UI", 8, "bold"),
                        bd=0,
                        padx=8,
                        pady=3,
                        cursor="hand2",
                        command=lambda tid=task_id: self.restore_task(tid),
                    ).pack(side="left")

                    tk.Button(
                        btn_row,
                        text=self.t("delete_btn"),
                        bg=COLORS["danger"],
                        fg=COLORS["danger_text"],
                        font=("Segoe UI", 8, "bold"),
                        bd=0,
                        padx=8,
                        pady=3,
                        cursor="hand2",
                        command=lambda tid=task_id: self.delete_forever(tid),
                    ).pack(side="right")

                # Рекламний блок UA Project Manager всередині розгорнутої нотатки.
                self._render_note_ad_block(card)

    # -----------------------------------------------------------------------
    # Admin Settings Panel (Background Color, Auto-Contrast Text, Radius, UAPM)
    # -----------------------------------------------------------------------

    def apply_theme(self):
        self.refresh_colors_from_config()
        self.root.configure(bg=COLORS["bg"])
        self.main_container.configure(
            bg=COLORS["bg"], highlightbackground=COLORS["border"]
        )
        self.header.configure(bg=COLORS["card"])
        self.title_lbl.configure(bg=COLORS["card"], fg=COLORS["text"])
        self.btn_close.configure(bg=COLORS["card"], fg=COLORS["danger"])
        self.btn_collapse.configure(bg=COLORS["card"], fg=COLORS["text"])
        self.btn_max.configure(bg=COLORS["card"], fg=COLORS["text"])
        self.btn_admin.configure(bg=COLORS["card"], fg=COLORS["accent"])
        self.nav_frame.configure(bg=COLORS["bg"])
        self.btn_new.configure(bg=COLORS["accent"], fg=COLORS["accent_text"])
        self.btn_tab.configure(bg=COLORS["card"], fg=COLORS["text"])
        self.btn_backup.configure(bg=COLORS["card"], fg=COLORS["text"])
        self.add_frame.configure(bg=COLORS["card"])
        self.form_btns.configure(bg=COLORS["card"])
        self.entry_title.configure(
            bg=COLORS["input_bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"],
        )
        self.text_desc.configure(
            bg=COLORS["input_bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"],
        )
        self.btn_save_task.configure(bg=COLORS["success"], fg=COLORS["success_text"])
        self.btn_paste_desc.configure(bg=COLORS["input_bg"], fg=COLORS["text"])
        self.btn_cancel_task.configure(bg=COLORS["border"], fg=COLORS["text"])
        self.canvas.configure(bg=COLORS["bg"])
        self.scrollable_frame.configure(bg=COLORS["bg"])
        self.compact_frame.configure(bg=COLORS["bg"])
        self._draw_compact_button()
        apply_windows_rounded_corners(self.root, self.get_corner_radius())
        self.render_tasks()

    def open_admin_settings(self):
        if self.admin_window is not None and self.admin_window.winfo_exists():
            self.admin_window.lift()
            self.admin_window.focus_force()
            return

        win = tk.Toplevel(self.root)
        self.admin_window = win
        win.title(self.t("admin_title"))
        win.geometry("400x330")
        win.attributes("-topmost", True)
        win.configure(bg=COLORS["bg"])
        apply_windows_rounded_corners(win, self.get_corner_radius())

        bg_var = tk.StringVar(value=self.config.get("bg_color", "#1e1e2e"))
        accent_var = tk.StringVar(value=self.config.get("accent_color", "#89b4fa"))
        radius_var = tk.IntVar(value=self.get_corner_radius())

        container = tk.Frame(win, bg=COLORS["bg"], padx=16, pady=14)
        container.pack(fill="both", expand=True)

        tk.Label(
            container,
            text=self.t("admin_title"),
            bg=COLORS["bg"],
            fg=COLORS["text"],
            font=("Segoe UI", 12, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 10))

        contrast_preview = tk.Label(
            container,
            text="",
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=8,
            anchor="w",
        )

        def refresh_preview(*_args):
            preview_colors = compute_adaptive_colors(bg_var.get(), accent_var.get())
            contrast_preview.configure(
                bg=preview_colors["bg"],
                fg=preview_colors["text"],
                text=f"{self.t('admin_auto_text')} {preview_colors['text']} ({preview_colors['contrast_ratio']}:1)",
            )

        bg_row = tk.Frame(container, bg=COLORS["bg"])
        bg_row.pack(fill="x", pady=4)
        tk.Label(bg_row, text=self.t("admin_bg"), bg=COLORS["bg"], fg=COLORS["subtext"], font=("Segoe UI", 9)).pack(side="left")
        bg_entry = tk.Entry(bg_row, textvariable=bg_var, width=10, bg=COLORS["input_bg"], fg=COLORS["text"], bd=0)
        bg_entry.pack(side="right", ipady=3)
        attach_clipboard_menu(bg_entry, win, editable=True)

        def pick_bg():
            chosen = colorchooser.askcolor(color=normalize_hex(bg_var.get()), parent=win)
            if chosen and chosen[1]:
                bg_var.set(chosen[1])
                refresh_preview()

        tk.Button(
            bg_row, text=self.t("admin_choose_bg"), bg=COLORS["accent"], fg=COLORS["accent_text"],
            font=("Segoe UI", 8, "bold"), bd=0, padx=8, pady=3, cursor="hand2", command=pick_bg
        ).pack(side="right", padx=6)

        acc_row = tk.Frame(container, bg=COLORS["bg"])
        acc_row.pack(fill="x", pady=4)
        tk.Label(acc_row, text=self.t("admin_accent"), bg=COLORS["bg"], fg=COLORS["subtext"], font=("Segoe UI", 9)).pack(side="left")
        acc_entry = tk.Entry(acc_row, textvariable=accent_var, width=10, bg=COLORS["input_bg"], fg=COLORS["text"], bd=0)
        acc_entry.pack(side="right", ipady=3)
        attach_clipboard_menu(acc_entry, win, editable=True)

        def pick_accent():
            chosen = colorchooser.askcolor(color=normalize_hex(accent_var.get()), parent=win)
            if chosen and chosen[1]:
                accent_var.set(chosen[1])
                refresh_preview()

        tk.Button(
            acc_row, text=self.t("admin_choose_accent"), bg=COLORS["card"], fg=COLORS["text"],
            font=("Segoe UI", 8), bd=0, padx=8, pady=3, cursor="hand2", command=pick_accent
        ).pack(side="right", padx=6)

        contrast_preview.pack(fill="x", pady=8)
        refresh_preview()
        bg_var.trace_add("write", refresh_preview)
        accent_var.trace_add("write", refresh_preview)

        rad_row = tk.Frame(container, bg=COLORS["bg"])
        rad_row.pack(fill="x", pady=4)
        tk.Label(rad_row, text=self.t("admin_radius"), bg=COLORS["bg"], fg=COLORS["subtext"], font=("Segoe UI", 9)).pack(side="left")
        tk.Scale(
            rad_row, from_=4, to=24, orient="horizontal", variable=radius_var,
            bg=COLORS["bg"], fg=COLORS["text"], highlightthickness=0, bd=0
        ).pack(side="right", fill="x", expand=True, padx=(10, 0))

        def reset_pos():
            rx, ry = self.get_clamped_position(None, None, 196, 46)
            self.config["window_x"] = rx
            self.config["window_y"] = ry
            self.save_config()
            if not self.main_container.winfo_ismapped():
                self.root.geometry(f"196x46+{rx}+{ry}")

        def apply_and_save():
            self.config["bg_color"] = normalize_hex(bg_var.get(), "#1e1e2e")
            self.config["accent_color"] = normalize_hex(accent_var.get(), "#89b4fa")
            self.config["border_radius"] = radius_var.get()
            self.save_config()
            self.apply_theme()
            win.destroy()

        btn_footer = tk.Frame(container, bg=COLORS["bg"])
        btn_footer.pack(fill="x", pady=(14, 0))

        tk.Button(
            btn_footer, text=self.t("admin_reset_pos"), bg=COLORS["card"], fg=COLORS["text"],
            font=("Segoe UI", 8), bd=0, padx=10, pady=6, cursor="hand2", command=reset_pos
        ).pack(side="left")

        tk.Button(
            btn_footer, text=self.t("admin_save"), bg=COLORS["success"], fg=COLORS["success_text"],
            font=("Segoe UI", 9, "bold"), bd=0, padx=12, pady=6, cursor="hand2", command=apply_and_save
        ).pack(side="right")

    def update_ui_language(self):
        self.title_lbl.config(text=self.t("title"))
        self.btn_new.config(text=self.t("new_task"))
        self.btn_tab.config(
            text=self.t("active_tab") if self.current_tab == "archive" else self.t("archive_tab")
        )
        self.btn_collapse.config(text=self.t("collapse_btn"))
        self.btn_save_task.config(text=self.t("add_btn"))
        self.btn_paste_desc.config(text=self.t("paste_btn"))
        self.btn_cancel_task.config(text=self.t("cancel_btn"))
        self.btn_backup.config(text=self.t("backup_btn"))
        self.backup_menu.entryconfigure(0, label=self.t("backup_export"))
        self.backup_menu.entryconfigure(1, label=self.t("backup_import"))
        self._draw_compact_button()
        self.render_tasks()

    def export_backup(self):
        path = filedialog.asksaveasfilename(
            title=self.t("backup_export"),
            defaultextension=".zip",
            filetypes=[("QuickNote backup", "*.zip")],
            initialfile="QuickNote-backup-" + datetime.now().strftime("%Y%m%d-%H%M") + ".zip",
        )
        if not path:
            return
        try:
            self.save_tasks()
            self.save_config()
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.write(DATA_FILE, "tasks_data.json")
                if os.path.exists(CONFIG_FILE):
                    archive.write(CONFIG_FILE, "config.json")
            messagebox.showinfo(APP_NAME, "Резервну копію створено:\n" + path)
        except Exception as exc:
            messagebox.showerror(APP_NAME, "Не вдалося створити резервну копію:\n" + str(exc))

    def import_backup(self):
        path = filedialog.askopenfilename(
            title=self.t("backup_import"), filetypes=[("QuickNote backup", "*.zip")]
        )
        if not path:
            return
        if not messagebox.askyesno(
            APP_NAME, "Імпорт замінить поточні нотатки та налаштування. Продовжити?"
        ):
            return
        try:
            with zipfile.ZipFile(path, "r") as archive:
                names = set(archive.namelist())
                if "tasks_data.json" not in names:
                    raise ValueError("У ZIP немає tasks_data.json")
                tasks = json.loads(archive.read("tasks_data.json").decode("utf-8"))
                if not isinstance(tasks, list):
                    raise ValueError("Неправильний формат списку нотаток")
                config = None
                if "config.json" in names:
                    config = json.loads(archive.read("config.json").decode("utf-8"))
            safety = os.path.join(
                DATA_DIR, "before-import-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".json"
            )
            with open(safety, "w", encoding="utf-8") as out:
                json.dump(self.tasks, out, ensure_ascii=False, indent=2)
            self.tasks = tasks
            if isinstance(config, dict):
                self.config.update(config)
                self.lang = self.config.get("lang", self.lang)
            self.save_tasks()
            self.save_config()
            self.apply_theme()
            self.update_ui_language()
            messagebox.showinfo(APP_NAME, "Дані успішно імпортовано.")
        except Exception as exc:
            messagebox.showerror(APP_NAME, "Не вдалося імпортувати резервну копію:\n" + str(exc))

    def setup_tray(self):
        def on_toggle(icon, item):
            self.root.after(0, self.toggle_window)

        def on_archive(icon, item):
            self.open_archive_from_tray()

        def on_admin(icon, item):
            self.root.after(0, self.open_admin_settings)

        def on_lang(icon, item):
            self.lang = "en" if self.lang == "uk" else "uk"
            self.save_config()
            self.root.after(0, self.update_ui_language)
            icon.menu = self.build_tray_menu()

        def on_autostart(icon, item):
            set_autostart(not check_autostart())
            icon.menu = self.build_tray_menu()

        def on_site(icon, item):
            webbrowser.open(WEBSITE_URL, new=2)

        def on_uninstall(icon, item):
            self.root.after(0, self.uninstall_app)

        def on_exit(icon, item):
            self.save_window_position()
            icon.stop()
            self.root.after(0, self.root.destroy)

        self.tray_callbacks = (
            on_toggle,
            on_archive,
            on_admin,
            on_lang,
            on_autostart,
            on_site,
            on_uninstall,
            on_exit,
        )

        self.icon = pystray.Icon(
            APP_NAME,
            create_tray_icon(),
            APP_NAME,
            menu=self.build_tray_menu(),
        )
        threading.Thread(target=self.icon.run, daemon=True).start()

    def build_tray_menu(self):
        (
            on_toggle,
            on_archive,
            on_admin,
            on_lang,
            on_autostart,
            on_site,
            on_uninstall,
            on_exit,
        ) = self.tray_callbacks

        return pystray.Menu(
            pystray.MenuItem(self.t("tray_show"), on_toggle, default=True),
            pystray.MenuItem(self.t("tray_archive"), on_archive),
            pystray.MenuItem(self.t("tray_admin"), on_admin),
            pystray.MenuItem(self.t("tray_lang"), on_lang),
            pystray.MenuItem(
                self.t("tray_autostart"),
                on_autostart,
                checked=lambda item: check_autostart(),
            ),
            pystray.MenuItem(self.t("tray_site"), on_site),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(self.t("tray_uninstall"), on_uninstall),
            pystray.MenuItem(self.t("tray_exit"), on_exit),
        )

    def uninstall_app(self):
        confirmed = messagebox.askyesno(APP_NAME, self.t("uninstall_confirm"))
        if not confirmed:
            return
        set_autostart(False)
        if hasattr(self, "icon"):
            self.icon.stop()
        if getattr(sys, "frozen", False):
            bat_path = os.path.join(os.environ.get("TEMP", APP_DIR), "uninstall_quicknote.bat")
            targets = [EXE_PATH, DATA_FILE, CONFIG_FILE, DATA_FILE + ".tmp", CONFIG_FILE + ".tmp"]
            with open(bat_path, "w", encoding="cp1252", errors="replace") as bat:
                bat.write("@echo off\r\n timeout /t 2 /nobreak > nul\r\n")
                for target in targets:
                    safe_target = target.replace('"', "")
                    bat.write(f'del /f /q "{safe_target}" 2>nul\r\n')
                bat.write('del "%~f0"\r\n')
            subprocess.Popen(
                ["cmd.exe", "/c", bat_path],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        self.root.destroy()
        sys.exit(0)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    try:
        app = TaskApp()
        threading.Thread(target=check_for_updates, args=(app,), daemon=True).start()
        app.run()
    except Exception:
        import traceback
        try:
            log_dir = os.path.join(
                os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "QuickNote"
            )
            os.makedirs(log_dir, exist_ok=True)
            log_path = os.path.join(log_dir, "QuickNote-startup-error.log")
            with open(log_path, "a", encoding="utf-8") as log:
                traceback.print_exc(file=log)
            messagebox.showerror(
                "QuickNote",
                "Не вдалося запустити програму. Журнал помилки:\n" + log_path,
            )
        except Exception:
            pass
        raise
