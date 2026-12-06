import os
import sys
import json
import uuid
import locale
import winreg
import subprocess
import webbrowser
import threading
import re
import urllib.request
from io import BytesIO
from html.parser import HTMLParser
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox

import pystray
from PIL import Image, ImageDraw, ImageTk


APP_NAME = "QuickNote"
WEBSITE_URL = "https://uaserver.pp.ua/quicknote/"
# У UA Project Manager має існувати проєкт зі slug quicknote та активний
# рекламний блок, прив'язаний до цього проєкту.
AD_API_URL = "https://uaserver.pp.ua/wp-json/uapm/v1/ad/quicknote"

if getattr(sys, 'frozen', False):
    APP_DIR = os.path.dirname(sys.executable)
    EXE_PATH = sys.executable
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    EXE_PATH = os.path.abspath(__file__)

DATA_FILE = os.path.join(APP_DIR, "tasks_data.json")
CONFIG_FILE = os.path.join(APP_DIR, "config.json")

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
        "tray_lang": "Мова: Українська (змінити на EN)",
        "tray_autostart": "Автозапуск Windows",
        "tray_site": "Сайт програми",
        "tray_uninstall": "Видалити програму",
        "tray_exit": "Вихід",
        "uninstall_confirm": "Ви впевнені? Програма та папка з усіма даними будуть повністю видалені з комп'ютера.",
        "empty_active": "Немає активних задач",
        "empty_archive": "Архів порожній"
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
        "tray_lang": "Language: English (switch to UA)",
        "tray_autostart": "Windows Autostart",
        "tray_site": "Website",
        "tray_uninstall": "Uninstall App",
        "tray_exit": "Exit",
        "uninstall_confirm": (
            "Are you sure? The app and its folder with all data "
            "will be permanently deleted."
        ),
        "empty_active": "No active tasks",
        "empty_archive": "Archive is empty",
    },
}


COLORS = {
    "bg": "#1e1e2e",
    "card": "#2a2a3c",
    "card_hover": "#323248",
    "accent": "#89b4fa",
    "accent_text": "#11111b",
    "text": "#cdd6f4",
    "subtext": "#a6adc8",
    "success": "#a6e3a1",
    "danger": "#f38ba8",
    "border": "#45475a",
}


def get_system_lang():
    try:
        lang = locale.getlocale()[0]
        if lang and lang.lower().startswith(("uk", "ru")):
            return "uk"
    except Exception:
        pass
    return "en"


def set_autostart(enable=True):
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            key_path,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            if enable:
                winreg.SetValueEx(
                    key, APP_NAME, 0, winreg.REG_SZ, f'"{EXE_PATH}"'
                )
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def check_autostart():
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
    base = getattr(sys, '_MEIPASS', APP_DIR)
    return os.path.join(base, relative_path)


def draw_rounded_rect(canvas, x1, y1, x2, y2, radius=12, **kwargs):
    radius = max(2, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + radius, y1, x2 - radius, y1,
        x2, y1, x2, y1 + radius,
        x2, y2 - radius, x2, y2,
        x2 - radius, y2, x1 + radius, y2,
        x1, y2, x1, y2 - radius,
        x1, y1 + radius, x1, y1,
    ]
    return canvas.create_polygon(
        points, smooth=True, splinesteps=24, **kwargs
    )


def attach_edit_context_menu(widget, editable=True):
    """Provide familiar right-click clipboard actions for Entry/Text widgets."""
    menu = tk.Menu(widget, tearoff=0)
    menu.add_command(
        label="Вирізати",
        command=lambda: widget.event_generate("<<Cut>>"),
        state="normal" if editable else "disabled",
    )
    menu.add_command(
        label="Копіювати",
        command=lambda: copy_widget_selection(widget),
    )
    menu.add_command(
        label="Вставити",
        command=lambda: widget.event_generate("<<Paste>>"),
        state="normal" if editable else "disabled",
    )
    menu.add_separator()
    menu.add_command(
        label="Виділити все",
        command=lambda: select_all_widget_text(widget),
    )

    def show_menu(event):
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    widget.bind("<Button-3>", show_menu)
    widget.bind("<Control-a>", select_all_widget_text)
    widget.bind("<Control-A>", select_all_widget_text)
    widget.bind("<Control-c>", lambda event: copy_widget_selection(widget))
    widget.bind("<Control-C>", lambda event: copy_widget_selection(widget))
    if editable:
        widget.bind("<Control-v>", lambda event: widget.event_generate("<<Paste>>"))
        widget.bind("<Control-V>", lambda event: widget.event_generate("<<Paste>>"))
        widget.bind("<Control-x>", lambda event: widget.event_generate("<<Cut>>"))
        widget.bind("<Control-X>", lambda event: widget.event_generate("<<Cut>>"))


def copy_widget_selection(widget):
    try:
        selected = widget.selection_get()
    except tk.TclError:
        try:
            selected = widget.get("sel.first", "sel.last")
        except tk.TclError:
            return "break"
    widget.clipboard_clear()
    widget.clipboard_append(selected)
    return "break"


def select_all_widget_text(widget, event=None):
    try:
        if isinstance(widget, tk.Entry):
            widget.select_range(0, tk.END)
            widget.icursor(tk.END)
        else:
            widget.tag_add("sel", "1.0", "end-1c")
        return "break"
    except tk.TclError:
        return "break"


def make_rounded_field(parent, widget, height):
    """Rounded outline around a normal Tk input, retaining native text editing."""
    shell = tk.Canvas(
        parent, height=height, bg=COLORS["card"],
        highlightthickness=0, bd=0,
    )
    shape = draw_rounded_rect(
        shell, 1, 1, 300, height - 1, radius=9,
        fill=COLORS["bg"], outline=COLORS["border"], width=1,
    )
    window = shell.create_window(8, 5, anchor="nw", window=widget)

    def resize(event):
        shell.coords(shape, 1, 1, event.width - 1, height - 1)
        shell.coords(window, 8, 5)
        shell.itemconfigure(window, width=max(40, event.width - 16),
                            height=max(20, height - 10))

    shell.bind("<Configure>", resize)
    shell.pack(fill="x")
    return shell


class AdvertisementParser(HTMLParser):
    """Extract a simple clickable image or readable text from the UAPM banner."""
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

    def handle_endtag(self, tag):
        # Closing tags do not require additional processing.
        pass

    def handle_data(self, data):
        value = data.strip()
        if value:
            self.text_parts.append(value)

def create_tray_icon():
    icon_file = resource_path("icon.png")
    if os.path.exists(icon_file):
        return Image.open(icon_file).resize((64, 64), Image.Resampling.LANCZOS)
    img = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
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

        self.data_recovery_path = ""
        self.tasks = self.load_tasks()
        self.current_tab = "active"
        self.expanded_ids = set()
        self.is_maximized = False
        self.prev_geometry = None

        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=COLORS["bg"])

        screen_w = self.root.winfo_screenwidth()
        win_w, win_h = 340, 480
        saved_x = self.config.get("window_x", screen_w - 210)
        saved_y = self.config.get("window_y", 20)
        try:
            saved_x, saved_y = int(saved_x), int(saved_y)
        except (TypeError, ValueError):
            saved_x, saved_y = screen_w - 210, 20
        self.root.geometry(f"190x44+{saved_x}+{saved_y}")

        self.setup_ui()
        self.render_tasks()
        self.setup_tray()

        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)
        if self.data_recovery_path:
            self.root.after(500, self.show_data_recovery_notice)

    def t(self, key):
        return TRANSLATIONS[self.lang].get(key, key)

    def load_config(self):
        if not os.path.exists(CONFIG_FILE):
            cfg = {"lang": get_system_lang(), "first_run": False}
            with open(CONFIG_FILE, "w", encoding="utf-8") as file:
                json.dump(cfg, file, ensure_ascii=False, indent=2)
            # Автозапуск вмикається під час першого запуску.
            set_autostart(True)
            return cfg

        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as file:
                return json.load(file)
        except (OSError, json.JSONDecodeError):
            return {"lang": get_system_lang()}

    def save_config(self):
        self.config["lang"] = self.lang
        with open(CONFIG_FILE, "w", encoding="utf-8") as file:
            json.dump(self.config, file, ensure_ascii=False, indent=2)

    def load_tasks(self):
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as file:
                    data = json.load(file)
                if isinstance(data, list):
                    return data
                raise json.JSONDecodeError("Expected a JSON list", "", 0)
            except json.JSONDecodeError:
                # Preserve damaged/unexpected data instead of silently overwriting it.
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
            message = (
                "Файл задач пошкоджений або має неправильний формат. "
                "QuickNote зберіг його копію тут:\n" + self.data_recovery_path
            )
            title = "Відновлення даних"
        else:
            message = (
                "The task file is damaged or has an invalid format. "
                "QuickNote preserved a copy here:\n" + self.data_recovery_path
            )
            title = "Data recovery"
        messagebox.showwarning(title, message)

    def save_tasks(self):
        # Атомарний запис: аварійне завершення не залишить обрізаний JSON.
        temp_file = DATA_FILE + ".tmp"
        with open(temp_file, "w", encoding="utf-8") as file:
            json.dump(self.tasks, file, ensure_ascii=False, indent=2)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_file, DATA_FILE)

    def setup_ui(self):
        self.main_container = tk.Frame(self.root, bg=COLORS["bg"])
        main_container = self.main_container

        # Верхня панель: перетягування та кнопки вікна.
        self.header = tk.Frame(
            main_container, bg=COLORS["card"], height=36
        )
        self.header.pack(fill="x")
        self.header.bind("<ButtonPress-1>", self.start_move)
        self.header.bind("<B1-Motion>", self.do_move)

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

        tk.Button(
            self.header,
            text=self.t("collapse_btn"),
            bg=COLORS["card"],
            fg=COLORS["text"],
            bd=0,
            font=("Segoe UI", 8),
            command=self.collapse_tasks,
            cursor="hand2",
        ).pack(side="right", padx=6)

        tk.Button(
            self.header,
            text=self.t("close_btn"),
            bg=COLORS["card"],
            fg=COLORS["danger"],
            bd=0,
            font=("Segoe UI", 12, "bold"),
            command=self.close_to_tray,
            cursor="hand2",
        ).pack(side="right", padx=5)

        tk.Button(
            self.header,
            text="▢",
            bg=COLORS["card"],
            fg=COLORS["text"],
            bd=0,
            font=("Segoe UI", 10),
            command=self.toggle_maximize,
            cursor="hand2",
        ).pack(side="right", padx=4)

        # Панель навігації.
        nav_frame = tk.Frame(main_container, bg=COLORS["bg"])
        nav_frame.pack(fill="x", padx=10, pady=8)

        self.btn_new = tk.Button(
            nav_frame,
            text=self.t("new_task"),
            bg=COLORS["accent"],
            fg=COLORS["accent_text"],
            font=("Segoe UI", 9, "bold"),
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=self.toggle_add_form,
        )
        self.btn_new.pack(side="left")

        # Архів відкривається з меню значка програми у системному треї.

        # Форма створення задачі.
        self.add_frame = tk.Frame(
            main_container, bg=COLORS["card"], padx=10, pady=10
        )

        self.entry_title = tk.Entry(
            self.add_frame,
            bg=COLORS["bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            font=("Segoe UI", 10),
            bd=0,
            relief="flat",
        )
        make_rounded_field(self.add_frame, self.entry_title, 36)
        attach_edit_context_menu(self.entry_title, editable=True)

        self.text_desc = tk.Text(
            self.add_frame,
            bg=COLORS["bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            font=("Segoe UI", 9),
            height=3,
            bd=0,
            relief="flat",
            wrap="word",
            undo=True,
        )
        make_rounded_field(self.add_frame, self.text_desc, 82)
        attach_edit_context_menu(self.text_desc, editable=True)

        form_btns = tk.Frame(self.add_frame, bg=COLORS["card"])
        form_btns.pack(fill="x")

        self.btn_save_task = tk.Button(
            form_btns,
            text=self.t("add_btn"),
            bg=COLORS["success"],
            fg=COLORS["accent_text"],
            font=("Segoe UI", 9, "bold"),
            bd=0,
            padx=12,
            pady=3,
            cursor="hand2",
            command=self.add_task,
        )
        self.btn_save_task.pack(side="left")

        self.btn_cancel_task = tk.Button(
            form_btns,
            text=self.t("cancel_btn"),
            bg=COLORS["border"],
            fg=COLORS["text"],
            font=("Segoe UI", 9),
            bd=0,
            padx=10,
            pady=3,
            cursor="hand2",
            command=self.toggle_add_form,
        )
        self.btn_cancel_task.pack(side="right")

        # Список задач зі смугою прокручування.
        self.canvas = tk.Canvas(
            main_container,
            bg=COLORS["bg"],
            highlightthickness=0,
        )
        self.scrollbar = ttk.Scrollbar(
            main_container,
            orient="vertical",
            command=self.canvas.yview,
        )
        self.scrollable_frame = tk.Frame(
            self.canvas, bg=COLORS["bg"]
        )

        self.scrollable_frame.bind(
            "<Configure>",
            lambda event: self.canvas.configure(
                scrollregion=self.canvas.bbox("all")
            ),
        )
        self.canvas_window = self.canvas.create_window(
            (0, 0),
            window=self.scrollable_frame,
            anchor="nw",
        )
        self.canvas.bind(
            "<Configure>",
            lambda event: self.canvas.itemconfig(
                self.canvas_window, width=event.width
            ),
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(10, 0),
            pady=(0, 10),
        )
        self.scrollbar.pack(
            side="right", fill="y", pady=(0, 10)
        )

        # Рекламний слот завжди залишається внизу вікна; мережевий запит
        # виконується у фоновому потоці й не блокує інтерфейс.
        self.ad_frame = tk.Frame(main_container, bg=COLORS["card"], height=58)
        self.ad_frame.pack(side="bottom", fill="x", padx=10, pady=(0, 8))
        self.ad_frame.pack_propagate(False)
        self.ad_label = tk.Label(
            self.ad_frame,
            text="",
            bg=COLORS["card"],
            fg=COLORS["subtext"],
            font=("Segoe UI", 8),
            cursor="hand2",
            justify="center",
            wraplength=300,
        )
        self.ad_label.pack(fill="both", expand=True, padx=6, pady=4)
        self.ad_label.bind("<Button-1>", self.open_advertisement)
        self.ad_url = ""
        self.ad_photo = None
        self.root.after(1200, self.load_advertisement)

        self.canvas.bind_all(
            "<MouseWheel>",
            lambda event: self.canvas.yview_scroll(
                int(-1 * (event.delta / 120)), "units"
            ),
        )

        # Після запуску видно лише компактну кнопку запуску нотаток.
        self.compact_frame = tk.Frame(self.root, bg=COLORS["bg"])
        self.compact_button = tk.Canvas(
            self.compact_frame,
            width=190, height=44,
            bg=COLORS["bg"], highlightthickness=0, bd=0,
            cursor="hand2",
        )
        self.compact_button_shape = draw_rounded_rect(
            self.compact_button, 1, 1, 189, 43, radius=15,
            fill=COLORS["accent"], outline=COLORS["accent"],
        )
        self.compact_button_text = self.compact_button.create_text(
            95, 22, text=self.t("compact_btn"),
            fill=COLORS["accent_text"],
            font=("Segoe UI", 10, "bold"),
        )
        self.compact_button.pack(fill="both", expand=True)
        self.compact_button.bind("<ButtonPress-1>", self.start_compact_interaction)
        self.compact_button.bind("<B1-Motion>", self.move_compact_button)
        self.compact_button.bind("<ButtonRelease-1>", self.finish_compact_interaction)
        self.compact_frame.pack(fill="both", expand=True)
        self.main_container.pack_forget()

    # Перетягування та зміна розміру вікна.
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
            self.root.geometry(f"+{origin_x + dx}+{origin_y + dy}")
        return "break"

    def finish_compact_interaction(self, event):
        if self.compact_dragged:
            self.save_window_position()
        else:
            self.open_tasks()
        return "break"

    def save_window_position(self):
        self.config["window_x"] = self.root.winfo_x()
        self.config["window_y"] = self.root.winfo_y()
        self.save_config()

    def start_move(self, event):
        if not self.is_maximized:
            self.x = event.x
            self.y = event.y

    def do_move(self, event):
        if not self.is_maximized and hasattr(self, "x"):
            delta_x = event.x - self.x
            delta_y = event.y - self.y
            x = self.root.winfo_x() + delta_x
            y = self.root.winfo_y() + delta_y
            self.root.geometry(f"+{x}+{y}")

    def start_resize(self, event):
        self.start_x = event.x_root
        self.start_w = self.root.winfo_width()
        self.start_win_x = self.root.winfo_x()

    def do_resize(self, event):
        if not self.is_maximized:
            dx = self.start_x - event.x_root
            new_w = max(280, self.start_w + dx)
            new_x = self.start_win_x - (new_w - self.start_w)
            self.root.geometry(
                f"{new_w}x{self.root.winfo_height()}+"
                f"{new_x}+{self.root.winfo_y()}"
            )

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
        screen_w = self.root.winfo_screenwidth()
        self.root.geometry(f"340x480+{screen_w - 360}+20")
        self.root.geometry(
            f"340x480+{self.root.winfo_x()}+{self.root.winfo_y()}"
        )
        self.root.deiconify()
        self.root.lift()

    def collapse_tasks(self):
        self.main_container.pack_forget()
        self.compact_frame.pack(fill="both", expand=True)
        self.root.geometry(
            f"190x44+{self.root.winfo_x()}+{self.root.winfo_y()}"
        )
        self.root.deiconify()
        self.root.lift()

    def close_to_tray(self):
        # Вікна зникають, але процес і значок програми залишаються у треї.
        self.root.withdraw()

    def hide_window(self):
        self.close_to_tray()

    def toggle_window(self):
        if self.root.state() == "withdrawn":
            self.root.deiconify()
            self.collapse_tasks()
        else:
            self.root.withdraw()

    def open_archive_from_tray(self):
        self.root.after(0, lambda: self.open_tasks("archive"))

    def toggle_add_form(self):
        if self.add_frame.winfo_ismapped():
            self.add_frame.pack_forget()
        else:
            self.entry_title.delete(0, tk.END)
            self.text_desc.delete("1.0", tk.END)
            self.add_frame.pack(
                fill="x",
                padx=10,
                pady=(0, 8),
                before=self.canvas,
            )
            self.entry_title.focus_set()

    def add_task(self):
        title = self.entry_title.get().strip()
        description = self.text_desc.get("1.0", tk.END).strip()

        if not title:
            self.entry_title.focus_set()
            return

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

        if self.current_tab != "active":
            self.switch_tab()
        else:
            self.render_tasks()

    def switch_tab(self):
        self.current_tab = (
            "archive" if self.current_tab == "active" else "active"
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
                task["completed_at"] = datetime.now().strftime(
                    "%d-%m-%Y %H:%M"
                )
                break

        self.expanded_ids.discard(task_id)
        self.save_tasks()
        self.render_tasks()

    def restore_task(self, task_id):
        for task in self.tasks:
            if task.get("id") == task_id:
                task["status"] = "active"
                task["restored_at"] = datetime.now().strftime(
                    "%d-%m-%Y %H:%M"
                )
                break

        self.expanded_ids.discard(task_id)
        self.save_tasks()
        self.render_tasks()

    def delete_forever(self, task_id):
        self.tasks = [
            task for task in self.tasks
            if task.get("id") != task_id
        ]
        self.expanded_ids.discard(task_id)
        self.save_tasks()
        self.render_tasks()

    def load_advertisement(self):
        """Fetch the current project campaign without blocking the Tk event loop."""
        threading.Thread(target=self._fetch_advertisement, daemon=True).start()

    def _fetch_advertisement(self):
        try:
            request = urllib.request.Request(
                AD_API_URL,
                headers={"User-Agent": "QuickNote/1.0", "Accept": "application/json"},
            )
            with urllib.request.urlopen(request, timeout=4) as response:
                if response.status != 200:
                    return
                payload = json.loads(response.read(512 * 1024).decode("utf-8"))
            if not payload.get("active") or not payload.get("html"):
                return

            parser = AdvertisementParser()
            parser.feed(str(payload.get("html", "")))
            image_data = None
            if parser.image_url:
                image_url = parser.image_url.strip()
                if image_url.startswith("https://") or image_url.startswith("http://"):
                    image_request = urllib.request.Request(
                        image_url, headers={"User-Agent": "QuickNote/1.0"}
                    )
                    with urllib.request.urlopen(image_request, timeout=4) as image_response:
                        image_data = image_response.read(2 * 1024 * 1024 + 1)
                    if len(image_data) > 2 * 1024 * 1024:
                        image_data = None

            text_value = " ".join(parser.text_parts)
            self.root.after(0, lambda: self._show_advertisement(
                parser.link_url, image_data, text_value
            ))
        except Exception:
            # Реклама необов'язкова: помилка мережі не впливає на QuickNote.
            return

    def _show_advertisement(self, link_url, image_data, text_value):
        if not self.root.winfo_exists():
            return
        self.ad_url = link_url if link_url.startswith(("https://", "http://")) else ""
        if image_data:
            try:
                image = Image.open(BytesIO(image_data)).convert("RGB")
                image.thumbnail((300, 50), Image.Resampling.LANCZOS)
                self.ad_photo = ImageTk.PhotoImage(image)
                self.ad_label.config(image=self.ad_photo, text="")
                return
            except Exception:
                self.ad_photo = None
        if text_value:
            self.ad_label.config(text=text_value[:180], image="")
        else:
            self.ad_label.config(text="Рекламний блок UA Project Manager", image="")

    def open_advertisement(self, event=None):
        if self.ad_url:
            webbrowser.open(self.ad_url)

    def render_tasks(self):
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()

        filtered = [
            task for task in self.tasks
            if task.get("status") == self.current_tab
        ]

        if not filtered:
            empty_text = (
                self.t("empty_active")
                if self.current_tab == "active"
                else self.t("empty_archive")
            )
            tk.Label(
                self.scrollable_frame,
                text=empty_text,
                bg=COLORS["bg"],
                fg=COLORS["subtext"],
                font=("Segoe UI", 9),
            ).pack(pady=30)
            return

        for task in filtered:
            task_id = task.get("id")
            card = tk.Frame(
                self.scrollable_frame,
                bg=COLORS["card"],
                padx=10,
                pady=8,
            )
            card.pack(fill="x", pady=4, padx=(0, 6))

            # Клікабельний заголовок картки.
            header_lbl = tk.Label(
                card,
                text=task.get("title", "(без назви)"),
                bg=COLORS["card"],
                fg=COLORS["text"],
                font=("Segoe UI", 10, "bold"),
                anchor="w",
                cursor="hand2",
            )
            header_lbl.pack(fill="x")
            header_lbl.bind(
                "<Button-1>",
                lambda event, tid=task_id: self.toggle_expand(tid),
            )

            date_info = (
                f"{self.t('created')} {task.get('created_at', '')}"
            )
            if task.get("restored_at") and task.get("status") == "active":
                date_info += (
                    f" | {self.t('restored')} {task['restored_at']}"
                )
            if task.get("completed_at") and task.get("status") == "archive":
                date_info += (
                    f"\n{self.t('completed')} {task['completed_at']}"
                )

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
            date_lbl.bind(
                "<Button-1>",
                lambda event, tid=task_id: self.toggle_expand(tid),
            )

            if task_id in self.expanded_ids:
                description = task.get("text", "")
                if description:
                    desc_view = tk.Text(
                        card,
                        bg=COLORS["card"],
                        fg=COLORS["text"],
                        font=("Segoe UI", 9),
                        bd=0,
                        relief="flat",
                        wrap="word",
                        height=min(12, max(2, description.count("\n") + 1)),
                        cursor="xterm",
                        padx=2,
                        pady=2,
                        selectbackground=COLORS["accent"],
                        selectforeground=COLORS["accent_text"],
                    )
                    url_pattern = re.compile(r"https?://[^\s<>\"']+")
                    position = 0
                    for match in url_pattern.finditer(description):
                        desc_view.insert("end", description[position:match.start()])
                        url_start = desc_view.index("end-1c")
                        url = match.group(0)
                        # Не включаємо типову кінцеву пунктуацію до URL.
                        clean_url = url.rstrip(".,;:!?)]}")
                        trailing = url[len(clean_url):]
                        desc_view.insert("end", clean_url, ("clickable_url",))
                        desc_view.insert("end", trailing)
                        url_end = desc_view.index("end-1c")
                        desc_view.tag_add("clickable_url", url_start, url_end)
                        desc_view.tag_config(
                            "clickable_url", foreground=COLORS["accent"],
                            underline=True,
                        )
                        desc_view.tag_bind(
                            "clickable_url", "<Button-1>",
                            lambda event, target=clean_url: webbrowser.open(target),
                        )
                        desc_view.tag_bind(
                            "clickable_url", "<Enter>",
                            lambda event: desc_view.config(cursor="hand2"),
                        )
                        desc_view.tag_bind(
                            "clickable_url", "<Leave>",
                            lambda event: desc_view.config(cursor="xterm"),
                        )
                        position = match.end()
                    desc_view.insert("end", description[position:])
                    desc_view.configure(state="disabled")
                    attach_edit_context_menu(desc_view, editable=False)
                    desc_view.pack(fill="x", pady=(6, 8))

                btn_row = tk.Frame(card, bg=COLORS["card"])
                btn_row.pack(fill="x", pady=(4, 0))

                if self.current_tab == "active":
                    tk.Button(
                        btn_row,
                        text=self.t("done_btn"),
                        bg=COLORS["success"],
                        fg=COLORS["accent_text"],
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
                        fg=COLORS["accent_text"],
                        font=("Segoe UI", 8, "bold"),
                        bd=0,
                        padx=8,
                        pady=3,
                        cursor="hand2",
                        command=lambda tid=task_id: self.delete_forever(tid),
                    ).pack(side="right")

    def update_ui_language(self):
        self.title_lbl.config(text=self.t("title"))
        self.btn_new.config(text=self.t("new_task"))
        self.compact_button.itemconfigure(
            self.compact_button_text, text=self.t("compact_btn")
        )
        self.btn_save_task.config(text=self.t("add_btn"))
        self.btn_cancel_task.config(text=self.t("cancel_btn"))
        self.render_tasks()

    # Системний трей та дії програми.
    def setup_tray(self):
        def on_toggle(icon, item):
            self.root.after(0, self.toggle_window)

        def on_archive(icon, item):
            self.open_archive_from_tray()

        def on_lang(icon, item):
            self.lang = "en" if self.lang == "uk" else "uk"
            self.save_config()
            self.root.after(0, self.update_ui_language)
            icon.menu = self.build_tray_menu()

        def on_autostart(icon, item):
            set_autostart(not check_autostart())
            icon.menu = self.build_tray_menu()

        def on_site(icon, item):
            webbrowser.open(WEBSITE_URL)

        def on_uninstall(icon, item):
            self.root.after(0, self.uninstall_app)

        def on_exit(icon, item):
            icon.stop()
            self.root.after(0, self.root.destroy)

        self.tray_callbacks = (
            on_toggle,
            on_archive,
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
        threading.Thread(
            target=self.icon.run,
            daemon=True,
        ).start()

    def build_tray_menu(self):
        (
            on_toggle,
            on_archive,
            on_lang,
            on_autostart,
            on_site,
            on_uninstall,
            on_exit,
        ) = self.tray_callbacks

        return pystray.Menu(
            pystray.MenuItem(
                self.t("tray_show"), on_toggle, default=True
            ),
            pystray.MenuItem(self.t("tray_archive"), on_archive),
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
        confirmed = messagebox.askyesno(
            APP_NAME, self.t("uninstall_confirm")
        )
        if not confirmed:
            return

        set_autostart(False)
        if hasattr(self, "icon"):
            self.icon.stop()

        # Не видаляємо всю папку APP_DIR: користувач міг розмістити EXE
        # поруч з іншими файлами. Видаляємо тільки файли QuickNote.
        if getattr(sys, "frozen", False):
            bat_path = os.path.join(os.environ.get("TEMP", APP_DIR), "uninstall_quicknote.bat")
            targets = [EXE_PATH, DATA_FILE, CONFIG_FILE, DATA_FILE + ".tmp"]
            with open(bat_path, "w", encoding="cp1252", errors="replace") as bat:
                bat.write("@echo off\r\n timeout /t 2 /nobreak > nul\r\n")
                for target in targets:
                    safe_target = target.replace('"', '')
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
    app = TaskApp()
    app.run()
