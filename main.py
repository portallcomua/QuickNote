import os
import sys
import json
import uuid
import locale
import winreg
import subprocess
import webbrowser
import threading
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox

import pystray
from PIL import Image, ImageDraw


APP_NAME = "QuickNote"
WEBSITE_URL = "https://uaserver.pp.ua/quicknote/"  # Замініть на адресу сайту програми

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
        "done_btn": "✔ Завершено",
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
        "done_btn": "✔ Complete",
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
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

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
        self.root.geometry(
            f"{win_w}x{win_h}+{screen_w - win_w - 20}+20"
        )

        self.setup_ui()
        self.render_tasks()
        self.setup_tray()

        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)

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
                return data if isinstance(data, list) else []
            except (OSError, json.JSONDecodeError):
                return []
        return []

    def save_tasks(self):
        with open(DATA_FILE, "w", encoding="utf-8") as file:
            json.dump(
                self.tasks, file, ensure_ascii=False, indent=2
            )

    def setup_ui(self):
        # Ліва рамка для зміни ширини вікна мишкою.
        self.resize_grip = tk.Frame(
            self.root,
            bg=COLORS["border"],
            width=4,
            cursor="sb_h_double_arrow",
        )
        self.resize_grip.pack(side="left", fill="y")
        self.resize_grip.bind("<ButtonPress-1>", self.start_resize)
        self.resize_grip.bind("<B1-Motion>", self.do_resize)

        main_container = tk.Frame(self.root, bg=COLORS["bg"])
        main_container.pack(side="right", fill="both", expand=True)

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
            text="—",
            bg=COLORS["card"],
            fg=COLORS["text"],
            bd=0,
            font=("Segoe UI", 9),
            command=self.hide_window,
            cursor="hand2",
        ).pack(side="right", padx=6)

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

        self.btn_tab_archive = tk.Button(
            nav_frame,
            text=self.t("archive_tab"),
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=("Segoe UI", 9),
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=self.switch_tab,
        )
        self.btn_tab_archive.pack(side="right")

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
        )
        self.entry_title.pack(fill="x", pady=(0, 6), ipady=4)

        self.text_desc = tk.Text(
            self.add_frame,
            bg=COLORS["bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            font=("Segoe UI", 9),
            height=3,
            bd=0,
            wrap="word",
        )
        self.text_desc.pack(fill="x", pady=(0, 8))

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
        self.canvas.bind_all(
            "<MouseWheel>",
            lambda event: self.canvas.yview_scroll(
                int(-1 * (event.delta / 120)), "units"
            ),
        )

    # Перетягування та зміна розміру вікна.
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

    def hide_window(self):
        self.root.withdraw()

    def toggle_window(self):
        if self.root.state() == "withdrawn":
            self.root.deiconify()
            self.root.lift()
        else:
            self.root.withdraw()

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
        self.btn_tab_archive.config(
            text=(
                self.t("active_tab")
                if self.current_tab == "archive"
                else self.t("archive_tab")
            )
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
                    tk.Label(
                        card,
                        text=description,
                        bg=COLORS["card"],
                        fg=COLORS["text"],
                        font=("Segoe UI", 9),
                        anchor="w",
                        justify="left",
                        wraplength=270,
                    ).pack(fill="x", pady=(6, 8))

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
        self.btn_tab_archive.config(
            text=(
                self.t("active_tab")
                if self.current_tab == "archive"
                else self.t("archive_tab")
            )
        )
        self.btn_save_task.config(text=self.t("add_btn"))
        self.btn_cancel_task.config(text=self.t("cancel_btn"))
        self.render_tasks()

    # Системний трей та дії програми.
    def setup_tray(self):
        def on_toggle(icon, item):
            self.root.after(0, self.toggle_window)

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

        bat_path = os.path.join(
            os.environ.get("TEMP", APP_DIR),
            "uninstall_taskpin.bat",
        )

        # Скрипт видаляє папку програми після її завершення.
        with open(bat_path, "w", encoding="cp1252", errors="replace") as bat:
            bat.write(
                "@echo off\n"
                "timeout /t 2 /nobreak > nul\n"
                f'rmdir /s /q "{APP_DIR}"\n'
                'del "%~f0"\n'
            )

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
