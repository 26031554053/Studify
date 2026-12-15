"""
Studify - Study Planner
Python GUI: Tkinter + SQLite (tanpa library tambahan).
Jalankan: python studify.py

Fitur: login/registrasi, dashboard, kalender bulanan, jadwal belajar,
jadwal tugas, pengingat, Pomodoro 4 sesi, timer fleksibel, dan analytics.
Pengingat berjalan saat aplikasi terbuka.
"""

import tkinter as tk
from tkinter import ttk, colorchooser, filedialog
import sqlite3
import hashlib
import calendar
import csv
import os
import re
import sys
from pathlib import Path
from datetime import datetime, date, timedelta

from PIL import Image, ImageTk
try:
    import pygame
except ImportError:
    pygame = None

# Suara notifikasi bawaan Windows; pada sistem lain gunakan bell Tkinter.
try:
    import winsound
except ImportError:
    winsound = None

APP_NAME = "Studify"

def resource_path(relative_path):
    """Lokasi aset: folder _MEIPASS saat EXE, atau folder proyek saat .py."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return str(base / relative_path)

def writable_data_dir():
    """Database disimpan di AppData agar aman saat aplikasi dipasang sebagai EXE."""
    base = Path(os.getenv("LOCALAPPDATA", Path.home())) / APP_NAME
    base.mkdir(parents=True, exist_ok=True)
    return base

DB_NAME = str(writable_data_dir() / "studify.db")
# Tema soft blue, kuning, dan hijau — modern minimalis
BG, WHITE, DARK = "#F5F8FC", "#FFFFFF", "#26384A"
PRIMARY, LIGHT, MUTED, BORDER = "#6F9FC5", "#EAF3FA", "#748397", "#DFE8F0"
GREEN, RED = "#78AD91", "#D78383"
BLUE_SOFT, YELLOW_SOFT, GREEN_SOFT = "#E4F0F9", "#FFF4D8", "#E6F3E9"
# Badge jumlah kegiatan pada kalender: latar biru muda, teks biru tua
BADGE_BG, BADGE_FG, BADGE_BORDER = "#C4DFF5", "#1F4E79", "#A5CBE8"
FONT = "Segoe UI"
# Wordmark Studify memakai font display berbeda dari teks antarmuka.
LOGO_FONT = "Georgia"

def apply_window_icon(win):
    """Pasang ikon Studify pada jendela. Dipasang ulang sesaat kemudian karena Tk di Windows
    kadang menimpa ikon jendela baru dengan ikon bulu bawaannya."""
    path = resource_path("assets/studify.ico")
    if not os.path.exists(path):
        return

    def _set():
        try:
            if win.winfo_exists():
                win.iconbitmap(path)
        except tk.TclError:
            pass
    _set()
    for ms in (30, 200, 600):
        try:
            win.after(ms, _set)
        except tk.TclError:
            pass


class _StudifyMessageBox:
    """Pengganti tkinter.messagebox: jendela notifikasi bergaya Studify dengan logo Studify."""
    _logo = None
    ACCENT = {"info": PRIMARY, "warning": "#E0B04A", "error": RED, "question": PRIMARY}

    def _logo_image(self):
        if self._logo is None:
            try:
                img = Image.open(resource_path("assets/logo.webp")).convert("RGBA")
                img.thumbnail((54, 54))
                self._logo = ImageTk.PhotoImage(img)
            except Exception:
                self._logo = False
        return self._logo or None

    def _ask(self, kind, title, message, buttons, parent=None, modal=True):
        root = parent.winfo_toplevel() if parent is not None else tk._default_root
        if root is None:
            return buttons[-1][1]
        result = [buttons[-1][1] if len(buttons) == 1 else buttons[0][1]]
        win = tk.Toplevel(root)
        apply_window_icon(win)
        win.title(title)
        win.configure(bg=WHITE)
        win.resizable(False, False)
        try:
            icon_path = resource_path("assets/studify.ico")
            if os.path.exists(icon_path):
                win.iconbitmap(icon_path)
        except tk.TclError:
            pass
        try:
            hidden = root.state() in ("withdrawn", "iconic")
        except tk.TclError:
            hidden = False
        # Jendela transient ikut tersembunyi bila jendela induk belum benar-benar tampil
        # (mis. baru di-restore dari minimize). Karena itu hanya dipakai untuk dialog modal
        # saat jendela utama sudah terlihat.
        try:
            viewable = bool(root.winfo_viewable())
        except tk.TclError:
            viewable = False
        if modal and not hidden and viewable:
            win.transient(root)
        win.attributes("-topmost", True)

        tk.Frame(win, bg=self.ACCENT.get(kind, PRIMARY), height=4).pack(fill="x")
        body = tk.Frame(win, bg=WHITE, padx=24, pady=20)
        body.pack(fill="both", expand=True)
        logo = self._logo_image()
        if logo:
            tk.Label(body, image=logo, bg=WHITE, bd=0).pack(side="left", anchor="n", padx=(0, 16))
        text = tk.Frame(body, bg=WHITE)
        text.pack(side="left", fill="both", expand=True)
        tk.Label(text, text=title, bg=WHITE, fg=DARK, font=(FONT, 12, "bold"),
                 anchor="w").pack(anchor="w")
        tk.Label(text, text=message, bg=WHITE, fg="#526477", font=(FONT, 10), justify="left",
                 wraplength=330, anchor="w").pack(anchor="w", pady=(6, 0))

        footer = tk.Frame(win, bg=BG, padx=18, pady=12)
        footer.pack(fill="x")

        def choose(value):
            result[0] = value
            win.destroy()

        for i, (label, value) in enumerate(reversed(buttons)):
            primary = i == 0
            tk.Button(footer, text=label, command=lambda v=value: choose(v),
                      bg=PRIMARY if primary else "#E8EFF5", fg=WHITE if primary else DARK,
                      activebackground="#5D8FB7" if primary else "#DCE6EE",
                      activeforeground=WHITE if primary else DARK, relief="flat", bd=0,
                      padx=20, pady=7, font=(FONT, 9, "bold"), cursor="hand2"
                      ).pack(side="right", padx=(8, 0))
        cancel_value = buttons[0][1]
        win.bind("<Return>", lambda e: choose(buttons[-1][1]))
        win.bind("<Escape>", lambda e: choose(cancel_value))
        win.protocol("WM_DELETE_WINDOW", lambda: choose(cancel_value))

        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        if hidden or not viewable:
            x, y = (win.winfo_screenwidth() - w) // 2, (win.winfo_screenheight() - h) // 2
        else:
            x = root.winfo_rootx() + (root.winfo_width() - w) // 2
            y = root.winfo_rooty() + (root.winfo_height() - h) // 2
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
        try:
            win.deiconify()
            win.lift()
            win.focus_force()
        except tk.TclError:
            pass
        if not modal:
            # Notifikasi non-modal: tidak memblokir dan tidak mengunci input aplikasi.
            return result[0]
        try:
            if viewable:
                win.grab_set()
        except tk.TclError:
            pass
        root.wait_window(win)
        return result[0]

    def showinfo(self, title, message, parent=None, **kw):
        return self._ask("info", title, message, [("OK", "ok")], parent,
                         modal=kw.get("modal", True))

    def showwarning(self, title, message, parent=None, **kw):
        return self._ask("warning", title, message, [("OK", "ok")], parent)

    def showerror(self, title, message, parent=None, **kw):
        return self._ask("error", title, message, [("OK", "ok")], parent)

    def askyesno(self, title, message, parent=None, **kw):
        return self._ask("question", title, message, [("Tidak", False), ("Ya", True)], parent)


messagebox = _StudifyMessageBox()


REMINDERS = {
    "Tanpa pengingat": 0, "15 menit sebelumnya": 15,
    "30 menit sebelumnya": 30, "1 jam sebelumnya": 60,
    "3 jam sebelumnya": 180, "7 jam sebelumnya": 420,
    "14 jam sebelumnya": 840, "1 hari sebelumnya": 1440
}


def db():
    return sqlite3.connect(DB_NAME)


def password_hash(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def setup_db():
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS study_schedule(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            subject TEXT NOT NULL, event_date TEXT NOT NULL, event_time TEXT NOT NULL,
            duration INTEGER NOT NULL, target TEXT, priority TEXT NOT NULL,
            color TEXT NOT NULL, reminder INTEGER DEFAULT 0, done INTEGER DEFAULT 0,
            timer_mode TEXT DEFAULT 'pomodoro')""")
        columns = [r[1] for r in conn.execute("PRAGMA table_info(study_schedule)")]
        if "timer_mode" not in columns:
            conn.execute("ALTER TABLE study_schedule ADD COLUMN timer_mode TEXT DEFAULT 'pomodoro'")
        conn.execute("""CREATE TABLE IF NOT EXISTS tasks(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            title TEXT NOT NULL, subject TEXT, deadline_date TEXT NOT NULL,
            deadline_time TEXT NOT NULL, priority TEXT NOT NULL, color TEXT NOT NULL,
            reminder INTEGER DEFAULT 0, done INTEGER DEFAULT 0)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS study_sessions(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            minutes INTEGER NOT NULL, session_date TEXT NOT NULL,
            session_type TEXT NOT NULL, created_at TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS reminder_log(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            event_type TEXT NOT NULL, event_id INTEGER NOT NULL,
            reminder_minutes INTEGER NOT NULL,
            UNIQUE(user_id,event_type,event_id,reminder_minutes))""")


class StudyPlanner:
    def __init__(self, root):
        self.root = root
        available_fonts = set(root.tk.call("font", "families"))
        self.logo_font = next((name for name in
                               ("Arial Rounded MT Bold", "Trebuchet MS", "Comic Sans MS", FONT)
                               if name in available_fonts), FONT)
        root.title("Studify | Study Planner")
        root.geometry("1180x760")
        root.minsize(980, 650)
        root.configure(bg=BG)
        style = ttk.Style(root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TCombobox", padding=7, fieldbackground=WHITE,
                        background=WHITE, foreground=DARK, arrowcolor=DARK)
        style.configure("TEntry", padding=7, fieldbackground=WHITE)
        style.configure("Treeview", background=WHITE, fieldbackground=WHITE,
                        foreground=DARK, rowheight=31, font=(FONT, 9), borderwidth=0)
        style.configure("Treeview.Heading", background="#EAF3FA", foreground=DARK,
                        font=(FONT, 9, "bold"), padding=(8, 9), relief="flat")
        style.map("Treeview", background=[("selected", "#DCECF7")],
                  foreground=[("selected", DARK)])
        style.configure("TRadiobutton", background=WHITE, foreground=DARK,
                        font=(FONT, 9))
        style.map("TRadiobutton", background=[("active", WHITE)])
        self.user_id = self.username = None
        self.selected_date = date.today()
        self.cal_year, self.cal_month = date.today().year, date.today().month
        self.timer_mode = "pomodoro"
        self.flex_applied = False   # mode fleksibel: durasi harus diisi dan diterapkan dulu
        self.timer_phase = "focus"
        self.timer_running = False
        self.timer_remaining = 25 * 60
        self.focus_minutes, self.break_minutes = 25, 5
        self.completed_cycles = 0
        self.timer_after_id = None
        self.sound_enabled = True
        self._background_photo = None
        self._logo_photo = None
        self._logo_small = None
        self._page_bg = None
        self._sound_click = None
        self._sound_alarm = None
        self._audio_ready = False
        self.setup_assets_and_audio()
        self.timer_session_active = False
        self.on_timer_page = False
        self.mini_timer = None
        self.mini_dismissed = False
        self.mini_pos = None
        self.float_win = None
        self.nav_buttons = []
        self.active_study_title = None
        self.show_login()
        self.root.protocol("WM_DELETE_WINDOW", self.request_close)
        # Saat jendela utama di-minimize, pop-up timer terpisah ditampilkan.
        self.root.bind("<Unmap>", self._on_root_visibility, add="+")
        self.root.bind("<Map>", self._on_root_visibility, add="+")
        # Ingat apakah jendela utama sedang layar penuh agar tidak mengecil saat dipulihkan.
        self._was_zoomed = True
        self.root.bind("<Configure>", self._track_zoom, add="+")
        self.root.after(50, self._maximize_root)

    # ---------- Aset visual dan audio ----------
    def setup_assets_and_audio(self):
        """Memuat gambar, ikon jendela, dan tiga audio dari folder assets."""
        try:
            icon_path = resource_path("assets/studify.ico")
            if os.path.exists(icon_path):
                try:
                    self.root.iconbitmap(default=icon_path)   # semua jendela anak ikut memakai ikon ini
                except tk.TclError:
                    self.root.iconbitmap(icon_path)
        except tk.TclError:
            pass

        # Siapkan logo: ukuran besar untuk halaman login, kecil untuk sidebar.
        # Logo diletakkan sejajar di samping tulisan "Studify".
        try:
            logo = Image.open(resource_path("assets/logo.webp")).convert("RGBA")
            big = logo.copy()
            big.thumbnail((64, 64), Image.Resampling.LANCZOS)
            self._logo_photo = ImageTk.PhotoImage(big)
            small = logo.copy()
            small.thumbnail((46, 46), Image.Resampling.LANCZOS)
            self._logo_small = ImageTk.PhotoImage(small)
        except Exception:
            self._logo_photo = None
            self._logo_small = None

        # Gambar latar belakang. Label berada di belakang komponen halaman.
        try:
            self._background_original = Image.open(
                resource_path("assets/background.webp")
            ).convert("RGB")
            self.root.bind("<Configure>", self._resize_background, add="+")
        except Exception:
            self._background_original = None

        # pygame memutar WAV dan MP3. Bila tidak tersedia, aplikasi tetap berjalan.
        if pygame is not None:
            try:
                pygame.mixer.init()
                self._sound_click = pygame.mixer.Sound(resource_path("assets/click.wav"))
                self._sound_alarm = pygame.mixer.Sound(resource_path("assets/alarm.wav"))
                self._notification_path = resource_path("assets/notification.mp3")
                self._audio_ready = True
            except Exception:
                self._audio_ready = False

        # Semua tombol Tkinter biasa akan memainkan bunyi klik.
        self.root.bind_class("Button", "<ButtonRelease-1>", self._on_button_click, add="+")

    def apply_image_background(self, parent):
        """Pasang gambar latar pada panel tertentu tanpa menutupi widget di atasnya."""
        if self._background_original is None:
            return None
        background = tk.Label(parent, bd=0, highlightthickness=0)
        background.place(x=0, y=0, relwidth=1, relheight=1)
        background.lower()

        def resize(event):
            if event.width < 2 or event.height < 2:
                return
            try:
                image = self._background_original.resize(
                    (event.width, event.height), Image.Resampling.LANCZOS
                )
                photo = ImageTk.PhotoImage(image)
                background.configure(image=photo)
                background.image = photo
                background.lower()
            except tk.TclError:
                pass

        parent.bind("<Configure>", resize, add="+")
        return background

    def _resize_background(self, event=None):
        if self._background_original is None or event is None:
            return
        if event.widget is not self.root or event.width < 2 or event.height < 2:
            return
        try:
            image = self._background_original.resize(
                (event.width, event.height), Image.Resampling.LANCZOS
            )
            self._background_photo = ImageTk.PhotoImage(image)
            if not hasattr(self, "_background_label") or not self._background_label.winfo_exists():
                self._background_label = tk.Label(self.root, image=self._background_photo, bd=0)
                self._background_label.place(x=0, y=0, relwidth=1, relheight=1)
                self._background_label.lower()
            else:
                self._background_label.configure(image=self._background_photo)
                self._background_label.lower()
        except tk.TclError:
            pass

    def _on_button_click(self, event=None):
        if not self.sound_enabled or not self._audio_ready or self._sound_click is None:
            return
        try:
            widget = event.widget if event else None
            if widget is not None and str(widget.cget("state")) == "disabled":
                return
            self._sound_click.play()
        except Exception:
            pass

    def play_alarm_sound(self):
        if not self.sound_enabled:
            return
        if self._audio_ready and self._sound_alarm is not None:
            try:
                self._sound_alarm.play()
                return
            except Exception:
                pass
        self.play_notification_sound()

    # ---------- Reusable UI ----------
    def clear_root(self):
        for w in self.root.winfo_children():
            w.destroy()

    def clear_page(self):
        self.on_timer_page = False      # show_timer menandainya True setelah ini
        self.mini_dismissed = False
        self.root.after_idle(self.refresh_mini_timer)
        # Label gambar latar (self._page_bg) tidak boleh ikut dihapus, kalau tidak
        # background hilang setelah halaman pertama diganti.
        for w in self.page.winfo_children():
            if w is not self._page_bg:
                w.destroy()
        if self._page_bg is not None:
            self._page_bg.lower()
        # Kembalikan konfigurasi grid supaya tidak terbawa ke halaman berikutnya.
        cols, rows = self.page.grid_size()
        for i in range(cols):
            self.page.grid_columnconfigure(i, weight=0, uniform="", minsize=0)
        for i in range(rows):
            self.page.grid_rowconfigure(i, weight=0, minsize=0)

    def brand_row(self, parent, logo, font_size, padx, pady, gap, bg="#103858"):
        """Logo dan tulisan Studify dalam satu baris, sejajar secara vertikal."""
        row = tk.Frame(parent, bg=bg)
        row.pack(anchor="w", padx=padx, pady=pady)
        if logo:
            tk.Label(row, image=logo, bg=bg, bd=0).pack(side="left")
        tk.Label(row, text="Studify", bg=bg, fg=WHITE,
                 font=("Georgia", font_size, "bold")).pack(
                     side="left", padx=(gap if logo else 0, 0))
        return row

    def label(self, parent, text, size=10, color=DARK, bold=False, **kw):
        bg = kw.pop("bg", parent.cget("bg"))
        return tk.Label(parent, text=text, bg=bg, fg=color,
                        font=(FONT, size, "bold" if bold else "normal"), **kw)

    def button(self, parent, text, command, primary=True):
        bg, fg = (PRIMARY, "white") if primary else ("#F0F5F9", DARK)
        return tk.Button(parent, text=text, command=command, bg=bg, fg=fg,
                         activebackground=("#5D8FB7" if primary else "#E2EDF5"),
                         activeforeground=fg, relief="flat", bd=0,
                         padx=15, pady=9, cursor="hand2",
                         font=(FONT, 9, "bold"), highlightthickness=0)

    def entry(self, parent, var=None, width=None, show=None):
        return tk.Entry(parent, textvariable=var, width=width, show=show,
                        font=(FONT, 10), relief="solid", bd=1)

    def card(self, parent, title, value, note=""):
        box = tk.Frame(parent, bg=WHITE, highlightbackground=BORDER,
                       highlightthickness=1, padx=17, pady=15)
        tk.Frame(box, bg=BLUE_SOFT, height=4).pack(fill="x", side="top", pady=(0, 10))
        self.label(box, title, 9, MUTED).pack(anchor="w")
        self.label(box, value, 22, DARK, True).pack(anchor="w", pady=(6, 1))
        if note:
            self.label(box, note, 8, MUTED).pack(anchor="w")
        return box

    def header(self, title, subtitle="", column=0, span=1, padx=26, parent=None):
        """Kartu judul putih di baris 0 (grid), sama seperti kartu judul Dashboard.

        Semua halaman memakai grid langsung pada self.page tanpa frame pembungkus
        berwarna, sehingga gambar latar tetap terlihat di sela-sela kartu.
        """
        h = tk.Frame(parent or self.page, bg=WHITE, padx=18, pady=10)
        h.grid(row=0, column=column, columnspan=span, sticky="ew",
               padx=padx, pady=(22, 16))
        self.label(h, title, 21, DARK, True).pack(anchor="w")
        if subtitle:
            self.label(h, subtitle, 9, MUTED).pack(anchor="w", pady=(5, 0))

    def tree(self, parent, columns, headings, widths, height=None, scroll=False):
        style = ttk.Style()
        style.configure("Treeview", rowheight=27, font=(FONT, 9))
        style.configure("Treeview.Heading", font=(FONT, 9, "bold"))
        holder = tk.Frame(parent, bg=parent.cget("bg"))
        holder.pack(fill="both", expand=True, pady=(8, 0))
        opts = {"height": height} if height else {}
        t = ttk.Treeview(holder, columns=columns, show="headings", **opts)
        for c, h, w in zip(columns, headings, widths):
            t.heading(c, text=h)
            t.column(c, width=w, anchor="w")
        if scroll:
            bar = ttk.Scrollbar(holder, orient="vertical", command=t.yview)
            t.configure(yscrollcommand=bar.set)
            bar.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        return t

    # ---------- Notifications ----------
    def play_notification_sound(self):
        if not self.sound_enabled:
            return
        try:
            if self._audio_ready and pygame is not None:
                pygame.mixer.music.load(self._notification_path)
                pygame.mixer.music.play()
            elif winsound is not None:
                winsound.MessageBeep(winsound.MB_OK)
            else:
                self.root.bell()
        except Exception:
            # Notifikasi visual tetap berjalan jika perangkat tidak mendukung suara.
            try:
                self.root.bell()
            except tk.TclError:
                pass

    # ---------- Login ----------
    def show_login(self):
        self.clear_root()
        # Layout login dua panel mengikuti rancangan Figma.
        outer = tk.Frame(self.root, bg="#EAF3FB")
        outer.pack(fill="both", expand=True)
        left = tk.Frame(outer, bg="#103858", width=430)
        left.pack(side="left", fill="both")
        left.pack_propagate(False)
        right = tk.Frame(outer, bg="#EAF3FB")
        right.pack(side="left", fill="both", expand=True)
        self.apply_image_background(right)

        self.brand_row(left, self._logo_photo, 27, padx=52, pady=(36, 0), gap=12)
        self.label(left, "Belajar lebih\nteratur, satu\nlangkah di depan.",
                   25, WHITE, True, bg="#103858", justify="left").pack(
                       anchor="w", padx=55, pady=(160, 15))
        self.label(left, "Rencanakan jadwal, fokus pada tujuan,\ndan pantau progres belajarmu.",
                   11, "#B7CADA", bg="#103858", justify="left").pack(
                       anchor="w", padx=56)

        mini = tk.Frame(left, bg=WHITE, padx=18, pady=17)
        mini.pack(anchor="w", padx=55, pady=(68, 0), fill="x")
        pills = tk.Frame(mini, bg=WHITE)
        pills.pack(fill="x")
        for text, color in [("PLAN", "#E7F1F9"), ("FOCUS", "#F9EDC5"), ("PROGRESS", "#DDEFE5")]:
            tk.Label(pills, text=text, bg=color, fg=DARK,
                     font=(FONT, 8, "bold"), padx=12, pady=8).pack(
                         side="left", expand=True, fill="x", padx=3)
        self.label(mini, "Your study steps.", 9, MUTED, True, bg=WHITE).pack(anchor="w", pady=(18, 0))

        # Kartu login putih-biru di sisi kanan.
        panel = tk.Frame(right, bg=WHITE, padx=48, pady=42,
                         highlightbackground="#D6E5F0", highlightthickness=1)
        panel.place(relx=.5, rely=.5, anchor="center", width=530)
        self.label(panel, "Selamat datang!", 23, DARK, True, bg=WHITE).pack(anchor="w")
        self.label(panel, "Masuk ke akun Studify kamu.", 10, MUTED, bg=WHITE).pack(anchor="w", pady=(5, 32))
        self.login_user = tk.StringVar()
        self.login_pass = tk.StringVar()
        self.label(panel, "Username", 9, DARK, True, bg=WHITE).pack(anchor="w")
        self.entry(panel, self.login_user).pack(fill="x", ipady=9, pady=(7, 20))
        self.label(panel, "Password", 9, DARK, True, bg=WHITE).pack(anchor="w")
        self.entry(panel, self.login_pass, show="*").pack(fill="x", ipady=9, pady=(7, 25))
        self.button(panel, "Masuk", self.login).pack(fill="x", ipady=3)
        self.button(panel, "Belum punya akun? Daftar", self.register, False).pack(fill="x", pady=(12, 0), ipady=2)
        self.label(panel, "Data akun tersimpan secara lokal di perangkat ini.",
                   8, MUTED, bg=WHITE).pack(pady=(24, 0))

    def register(self):
        u, p = self.login_user.get().strip(), self.login_pass.get()
        if len(u) < 3 or len(p) < 4:
            messagebox.showwarning("Registrasi", "Username minimal 3 karakter dan password minimal 4 karakter.")
            return
        try:
            with db() as conn:
                conn.execute("INSERT INTO users(username,password_hash) VALUES(?,?)",
                             (u, password_hash(p)))
            messagebox.showinfo("Berhasil", "Akun berhasil dibuat. Silakan login.")
            self.login_pass.set("")
        except sqlite3.IntegrityError:
            messagebox.showerror("Username digunakan", "Silakan pilih username lain.")

    def login(self):
        u, p = self.login_user.get().strip(), self.login_pass.get()
        with db() as conn:
            row = conn.execute("SELECT id,username FROM users WHERE username=? AND password_hash=?",
                               (u, password_hash(p))).fetchone()
        if not row:
            messagebox.showerror("Login gagal", "Username atau password tidak sesuai.")
            return
        self.user_id, self.username = row
        self.play_notification_sound()
        messagebox.showinfo("Login berhasil", f"Selamat datang, {u}!")
        self.build_main()
        self.dashboard()
        self.check_reminders()

    # ---------- App shell ----------
    def build_main(self):
        self.clear_root()
        NAV_BG = "#103858"
        # Bilah navigasi diletakkan di BAWAH jendela (dipasang lebih dulu agar tidak terpotong).
        bar = tk.Frame(self.root, bg=NAV_BG, height=72)
        bar.pack(side="bottom", fill="x")
        bar.pack_propagate(False)
        self.nav_bar = bar

        # Kiri: logo + nama aplikasi
        brand = tk.Frame(bar, bg=NAV_BG)
        brand.pack(side="left", padx=(16, 10))
        if self._logo_small:
            tk.Label(brand, image=self._logo_small, bg=NAV_BG, bd=0).pack(side="left")
        tk.Label(brand, text="Studify", bg=NAV_BG, fg=WHITE,
                 font=("Georgia", 16, "bold")).pack(side="left", padx=(8, 0))

        # Kanan: profil + keluar akun
        right = tk.Frame(bar, bg=NAV_BG)
        right.pack(side="right", padx=(10, 14))
        tk.Button(right, text="Keluar akun", command=self.logout, bg="#317DB8", fg=WHITE,
                  activebackground="#285A7E", activeforeground=WHITE, relief="flat", bd=0,
                  padx=12, pady=7, font=(FONT, 9, "bold"), cursor="hand2").pack(side="right")
        profile = tk.Frame(right, bg=NAV_BG)
        profile.pack(side="right", padx=(0, 12))
        self.label(profile, f"Halo, {self.username}!", 10, WHITE, True, bg=NAV_BG).pack(anchor="e")
        self.label(profile, "Semangat belajarnya!", 8, "#9DB5C9", bg=NAV_BG).pack(anchor="e")

        # Tengah: menu navigasi (ikon di atas, teks di bawah)
        menu = tk.Frame(bar, bg=NAV_BG)
        menu.pack(side="left", expand=True)
        self.nav_buttons = []
        self.nav_items = []
        for icon, name, cmd in [
            ("⌂", "Dashboard", self.dashboard),
            ("▦", "Kalender", self.show_calendar),
            ("◷", "Timer", self.show_timer),
            ("▥", "Analytics", self.show_analytics),
            ("⇩", "Data & Laporan", self.show_file_manager)
        ]:
            b = tk.Button(menu, text=f"{icon}\n{name}", command=cmd, bg=NAV_BG, fg="#B7CADA",
                          activebackground="#1D4A6C", activeforeground=WHITE,
                          relief="flat", bd=0, padx=14, pady=6, width=13,
                          font=(FONT, 9, "bold"), cursor="hand2", highlightthickness=0)
            b.pack(side="left", padx=3, pady=6)
            self.nav_buttons.append(b)
            self.nav_items.append((b, name))

        self.page = tk.Frame(self.root, bg="#EDF5FB")
        self.page.pack(side="top", fill="both", expand=True)
        self._page_bg = self.apply_image_background(self.page)
        self.mini_timer = None
        self.on_timer_page = False
        self.refresh_mini_timer()

    # ---------- Pop-up timer kecil (muncul saat berada di menu lain) ----------
    @property
    def timer_active(self):
        return self.timer_running or self.timer_session_active

    def refresh_mini_timer(self):
        """Tampilkan/ubah/sembunyikan pop-up timer kecil sesuai keadaan timer."""
        self.update_float_timer()
        try:
            if self.user_id is None or not self.root.winfo_exists():
                return
            show = self.timer_active and not self.on_timer_page and not self.mini_dismissed
            exists = self.mini_timer is not None and self.mini_timer.winfo_exists()
            if not show:
                if exists:
                    self.mini_timer.destroy()
                self.mini_timer = None
                return
            if not exists:
                self.build_mini_timer()
            paused = not self.timer_running
            self.mini_phase.config(text=self.phase_text() + (" · DIJEDA" if paused else ""))
            self.mini_time.config(text=self.format_time(self.display_seconds()))
            self.mini_toggle.config(text="Lanjut" if paused else "Jeda")
            if self.mini_pos is not None:   # jaga agar tetap terlihat saat jendela diperkecil
                x, y = self._clamp_mini(*self.mini_pos)
                self.mini_timer.place(relx=0, rely=0, anchor="nw", x=x, y=y)
        except tk.TclError:
            pass

    def build_mini_timer(self):
        box = tk.Frame(self.root, bg=WHITE, padx=14, pady=10,
                       highlightbackground=PRIMARY, highlightthickness=2)
        # Posisi awal: kanan bawah, tepat di atas bilah navigasi (atau posisi terakhir yang dipilih).
        box.place(relx=1.0, rely=1.0, anchor="se", x=-18, y=-90)
        top = tk.Frame(box, bg=WHITE)
        top.pack(fill="x")
        grip = tk.Label(top, text="⠿ geser", bg=WHITE, fg=MUTED, font=(FONT, 7))
        grip.pack(side="left", padx=(0, 10))
        self.mini_phase = tk.Label(top, text="", bg=WHITE, fg=PRIMARY, font=(FONT, 8, "bold"))
        self.mini_phase.pack(side="left")
        tk.Button(top, text="✕", command=self.hide_mini_timer, bg=WHITE, fg=MUTED,
                  activebackground=LIGHT, relief="flat", bd=0, padx=4, pady=0,
                  font=(FONT, 8, "bold"), cursor="hand2").pack(side="right", padx=(12, 0))
        self.mini_time = tk.Label(box, text="", bg=WHITE, fg=DARK, font=(FONT, 24, "bold"))
        self.mini_time.pack()
        row = tk.Frame(box, bg=WHITE)
        row.pack(pady=(4, 0))
        self.mini_toggle = tk.Button(row, text="Jeda", command=self.toggle_timer_from_mini,
                                     bg=PRIMARY, fg="white", activebackground="#5D8FB7",
                                     activeforeground="white", relief="flat", bd=0,
                                     padx=12, pady=4, font=(FONT, 8, "bold"), cursor="hand2")
        self.mini_toggle.pack(side="left", padx=3)
        tk.Button(row, text="Buka Timer", command=self.show_timer, bg="#F0F5F9", fg=DARK,
                  activebackground="#E2EDF5", relief="flat", bd=0, padx=12, pady=4,
                  font=(FONT, 8, "bold"), cursor="hand2").pack(side="left", padx=3)
        self.mini_timer = box
        for w in (box, top, grip, self.mini_phase, self.mini_time):
            w.configure(cursor="fleur")
            w.bind("<ButtonPress-1>", self._mini_drag_start)
            w.bind("<B1-Motion>", self._mini_drag_move)
        box.update_idletasks()
        if self.mini_pos is not None:
            x, y = self._clamp_mini(*self.mini_pos)
            box.place(relx=0, rely=0, anchor="nw", x=x, y=y)
        box.lift()

    def _clamp_mini(self, x, y):
        box = self.mini_timer
        max_x = max(0, self.root.winfo_width() - box.winfo_reqwidth())
        max_y = max(0, self.root.winfo_height() - box.winfo_reqheight())
        return min(max(0, x), max_x), min(max(0, y), max_y)

    def _mini_drag_start(self, event):
        box = self.mini_timer
        self._drag_off = (event.x_root - box.winfo_rootx(), event.y_root - box.winfo_rooty())

    def _mini_drag_move(self, event):
        box = self.mini_timer
        if box is None or not box.winfo_exists():
            return
        x = event.x_root - self.root.winfo_rootx() - self._drag_off[0]
        y = event.y_root - self.root.winfo_rooty() - self._drag_off[1]
        x, y = self._clamp_mini(x, y)
        self.mini_pos = (x, y)
        box.place(relx=0, rely=0, anchor="nw", x=x, y=y)

    def hide_mini_timer(self):
        """Sembunyikan pop-up sementara; muncul lagi saat pindah menu."""
        if self.mini_timer is not None and self.mini_timer.winfo_exists():
            self.mini_timer.destroy()
        self.mini_timer = None
        self.mini_dismissed = True

    def toggle_timer_from_mini(self):
        if self.timer_running:
            self.pause_timer()
        else:
            self.start_timer()
        self.refresh_mini_timer()

    def request_close(self):
        # Timer berjalan: jendela utama disembunyikan, timer tetap jalan di pop-up kecil.
        if self.timer_running and self.user_id is not None:
            self.root.withdraw()
            self.update_float_timer()
            return
        self.quit_app()

    def quit_app(self):
        self.timer_session_active = False
        self.pause_timer()
        try:
            if pygame is not None and pygame.mixer.get_init():
                pygame.mixer.quit()
        except Exception:
            pass
        self.root.destroy()

    # ---------- Pop-up timer terpisah (saat jendela utama minimize / ditutup) ----------
    def _on_root_visibility(self, event=None):
        if event is not None and event.widget is not self.root:
            return
        self.root.after(120, self.update_float_timer)

    def main_hidden(self):
        try:
            return self.root.state() in ("iconic", "withdrawn")
        except tk.TclError:
            return False

    def update_float_timer(self):
        try:
            if not self.root.winfo_exists():
                return
            exists = self.float_win is not None and self.float_win.winfo_exists()
            show = self.timer_active and self.user_id is not None and self.main_hidden()
            if not show:
                if exists:
                    self.float_win.destroy()
                self.float_win = None
                return
            if not exists:
                self.build_float_timer()
            paused = not self.timer_running
            self.float_phase.config(text=self.phase_text() + (" · DIJEDA" if paused else ""))
            self.float_time.config(text=self.format_time(self.display_seconds()))
            self.float_toggle.config(text="Lanjut" if paused else "Jeda")
        except tk.TclError:
            pass

    def build_float_timer(self):
        win = tk.Toplevel(self.root)
        apply_window_icon(win)
        win.title("Studify Timer")
        win.configure(bg=WHITE, highlightbackground=PRIMARY, highlightthickness=2)
        win.resizable(False, False)
        try:
            win.attributes("-topmost", True)
            icon_path = resource_path("assets/studify.ico")
            if os.path.exists(icon_path):
                win.iconbitmap(icon_path)
        except tk.TclError:
            pass
        win.protocol("WM_DELETE_WINDOW", self.quit_from_float)
        body = tk.Frame(win, bg=WHITE, padx=16, pady=12)
        body.pack()
        self.float_phase = tk.Label(body, text="", bg=WHITE, fg=PRIMARY, font=(FONT, 9, "bold"))
        self.float_phase.pack()
        self.float_time = tk.Label(body, text="", bg=WHITE, fg=DARK, font=(FONT, 30, "bold"))
        self.float_time.pack()
        row = tk.Frame(body, bg=WHITE)
        row.pack(pady=(6, 0))
        self.float_toggle = tk.Button(row, text="Jeda", command=self.toggle_timer_from_float,
                                      bg=PRIMARY, fg="white", activebackground="#5D8FB7",
                                      activeforeground="white", relief="flat", bd=0,
                                      padx=12, pady=5, font=(FONT, 9, "bold"), cursor="hand2")
        self.float_toggle.pack(side="left", padx=3)
        tk.Button(row, text="Buka Studify", command=self.restore_main, bg="#F0F5F9", fg=DARK,
                  activebackground="#E2EDF5", relief="flat", bd=0, padx=12, pady=5,
                  font=(FONT, 9, "bold"), cursor="hand2").pack(side="left", padx=3)
        tk.Button(row, text="Keluar", command=self.quit_from_float, bg="#F0F5F9", fg=RED,
                  activebackground="#E2EDF5", relief="flat", bd=0, padx=12, pady=5,
                  font=(FONT, 9, "bold"), cursor="hand2").pack(side="left", padx=3)
        # Letakkan di kanan bawah layar.
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        x = win.winfo_screenwidth() - w - 24
        y = win.winfo_screenheight() - h - 80
        win.geometry(f"+{x}+{y}")
        self.float_win = win

    def toggle_timer_from_float(self):
        if self.timer_running:
            self.pause_timer()
        else:
            self.start_timer()
        self.update_float_timer()

    def _maximize_root(self):
        """Layar penuh (bukan fullscreen tanpa bingkai): tetap bisa di-minimize dan diubah ukuran."""
        try:
            self.root.state("zoomed")
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", True)   # Linux
            except tk.TclError:
                pass

    def _track_zoom(self, event=None):
        if event is not None and event.widget is not self.root:
            return
        try:
            st = self.root.state()
        except tk.TclError:
            return
        if st == "zoomed":
            self._was_zoomed = True
        elif st == "normal":
            self._was_zoomed = False

    def restore_main(self):
        """Tampilkan kembali jendela utama (dari minimize atau tertutup) tanpa mengubah ukurannya."""
        try:
            st = self.root.state()
            if st in ("iconic", "withdrawn"):
                self.root.deiconify()
                # Kembalikan ke layar penuh bila sebelumnya layar penuh.
                self.root.state("zoomed" if self._was_zoomed else "normal")
            # Bila sudah terlihat (normal/zoomed), jangan ubah ukuran sama sekali.
            self.root.lift()
            self.root.focus_force()
        except tk.TclError:
            pass
        self.update_float_timer()
        self.refresh_mini_timer()

    def quit_from_float(self):
        if self.timer_active and not messagebox.askyesno(
                "Keluar dari Studify", "Timer masih aktif. Hentikan timer dan keluar dari aplikasi?",
                parent=self.float_win):
            return
        self.quit_app()

    def logout(self):
        if self.timer_running and not messagebox.askyesno("Timer berjalan", "Hentikan timer dan logout?"):
            return
        self.timer_session_active = False
        self.pause_timer()
        self.user_id = self.username = None
        self.show_login()

    # ---------- Dashboard ----------
    def dashboard(self):
        self.clear_page()
        # Semua kartu diletakkan langsung di self.page dengan grid (tanpa frame
        # pembungkus berwarna), sehingga gambar latar tetap terlihat di sela-sela kartu.
        page = self.page
        # Kolom 0 dan 5 hanya penjaga margin 25 px; kolom 1-4 berlebar sama.
        page.grid_columnconfigure(0, minsize=25)
        page.grid_columnconfigure(5, minsize=25)
        for c in range(1, 5):
            page.grid_columnconfigure(c, weight=1, uniform="dash")
        page.grid_rowconfigure(3, weight=1)
        # Header utama seperti kartu sapaan pada rancangan Figma.
        title = tk.Frame(page, bg=WHITE, padx=18, pady=10)
        title.grid(row=0, column=1, columnspan=4, sticky="ew", pady=(20, 14))
        self.label(title, "Dashboard", 21, DARK, True, bg=WHITE).pack(anchor="w")
        welcome = tk.Frame(page, bg="#DDECF8", padx=18, pady=13,
                           highlightbackground="#D2E4F1", highlightthickness=1)
        welcome.grid(row=1, column=1, columnspan=4, sticky="ew", pady=(0, 15))
        self.label(welcome, f"Halo, {self.username}!", 16, DARK, True, bg="#DDECF8").pack(anchor="w")
        self.label(welcome, "Ini ringkasan aktivitas belajarmu hari ini.", 9, "#526B80", bg="#DDECF8").pack(anchor="w", pady=(3, 0))
        today = date.today().isoformat()
        with db() as conn:
            study = conn.execute("SELECT COUNT(*) FROM study_schedule WHERE user_id=? AND event_date=?", (self.user_id, today)).fetchone()[0]
            pending = conn.execute("SELECT COUNT(*) FROM tasks WHERE user_id=? AND done=0", (self.user_id,)).fetchone()[0]
            subjects = conn.execute("SELECT COUNT(DISTINCT subject) FROM study_schedule WHERE user_id=? AND event_date=?", (self.user_id, today)).fetchone()[0]
            minutes = conn.execute("SELECT COALESCE(SUM(minutes),0) FROM study_sessions WHERE user_id=? AND session_date=?", (self.user_id, today)).fetchone()[0]
        accents = ["#DDEBF7", "#F9EFCF", "#DDEFE5", "#E3EAF7"]
        for i, (title_text, value, note) in enumerate([
            ("Jadwal hari ini", study, "sesi terjadwal"),
            ("Tugas tersisa", pending, "perlu dikerjakan"),
            ("Mata kuliah", subjects, "hari ini"),
            ("Waktu belajar", f"{minutes} mnt", "hari ini")
        ]):
            box = tk.Frame(page, bg=WHITE, padx=15, pady=13,
                           highlightbackground="#DCE8F1", highlightthickness=1)
            # Jarak antarkartu 12 px dan lebar keempat kartu sama.
            box.grid(row=2, column=i + 1, sticky="nsew",
                     padx=(i * 3, 9 - i * 3))
            tk.Frame(box, bg=accents[i], width=6).pack(side="left", fill="y", padx=(0, 12))
            info = tk.Frame(box, bg=WHITE)
            info.pack(side="left", fill="both", expand=True)
            self.label(info, title_text, 9, MUTED, True, bg=WHITE).pack(anchor="w")
            self.label(info, value, 22, DARK, True, bg=WHITE).pack(anchor="w", pady=(5, 0))
            self.label(info, note, 8, MUTED, bg=WHITE).pack(anchor="w", pady=(1, 0))
        left = tk.Frame(page, bg=WHITE, padx=17, pady=15,
                        highlightbackground="#DCE8F1", highlightthickness=1)
        left.grid(row=3, column=1, columnspan=2, sticky="nsew", padx=(0, 8), pady=17)
        right = tk.Frame(page, bg=WHITE, padx=17, pady=15,
                         highlightbackground="#DCE8F1", highlightthickness=1)
        right.grid(row=3, column=3, columnspan=2, sticky="nsew", padx=(8, 0), pady=17)
        # Isi kartu tidak boleh memaksa lebar kolom, agar kedua kartu selalu sama lebar.
        left.pack_propagate(False)
        right.pack_propagate(False)
        monthbar = tk.Frame(left, bg=WHITE)
        monthbar.pack(fill="x", pady=(0, 7))
        self.label(monthbar, "Kalender", 13, DARK, True, bg=WHITE).pack(side="left")
        self.label(monthbar, date.today().strftime("%B %Y"), 9, PRIMARY, True, bg=WHITE).pack(side="right")
        self.draw_calendar(left, compact=True)
        self.label(right, "Kegiatan hari ini", 13, DARK, True, bg=WHITE).pack(anchor="w", pady=(0, 8))
        t = self.tree(right, ("time", "kind", "title", "status"),
                      ("Jam", "Jenis", "Kegiatan", "Status"), (55, 75, 150, 95))
        with db() as conn:
            studies = conn.execute("SELECT event_time,subject,done FROM study_schedule WHERE user_id=? AND event_date=? ORDER BY event_time", (self.user_id, today)).fetchall()
            tasks = conn.execute("SELECT deadline_time,title,done FROM tasks WHERE user_id=? AND deadline_date=? ORDER BY deadline_time", (self.user_id, today)).fetchall()
        for tm, title_text, done in studies:
            t.insert("", "end", values=(tm, "Belajar", title_text, "Selesai" if done else "Terjadwal"))
        for tm, title_text, done in tasks:
            t.insert("", "end", values=(tm, "Tugas", title_text, "Selesai" if done else "Belum selesai"))
        if not studies and not tasks:
            self.label(right, "Belum ada kegiatan hari ini.", 9, MUTED, bg=WHITE).pack(anchor="w", pady=10)
        self.button(right, "+ Tambah jadwal / tugas", self.show_calendar, False).pack(anchor="e", pady=10)

    # ---------- Calendar ----------
    def show_calendar(self):
        self.clear_page()
        self.page.grid_columnconfigure(0, weight=1)
        self.page.grid_rowconfigure(1, weight=1)
        self.header("Kalender", "Klik tanggal untuk melihat kegiatan atau menambahkan jadwal.", span=2)
        self.calendar_panel = tk.Frame(self.page, bg=WHITE, padx=17, pady=17, highlightbackground=BORDER, highlightthickness=1)
        self.calendar_panel.grid(row=1, column=0, sticky="nsew", padx=(26, 9), pady=(0, 20))
        self.detail_panel = tk.Frame(self.page, bg=WHITE, padx=17, pady=17, width=335, highlightbackground=BORDER, highlightthickness=1)
        self.detail_panel.grid(row=1, column=1, sticky="ns", padx=(9, 26), pady=(0, 20))
        self.detail_panel.pack_propagate(False)
        self.draw_calendar(self.calendar_panel)
        self.draw_date_details()

    def event_count(self, day):
        with db() as conn:
            a = conn.execute("SELECT COUNT(*) FROM study_schedule WHERE user_id=? AND event_date=?",
                             (self.user_id, day)).fetchone()[0]
            b = conn.execute("SELECT COUNT(*) FROM tasks WHERE user_id=? AND deadline_date=?",
                             (self.user_id, day)).fetchone()[0]
        return a + b

    def draw_calendar(self, parent, compact=False):
        for w in parent.winfo_children():
            w.destroy()
        head = tk.Frame(parent, bg=WHITE)
        head.pack(fill="x", pady=(0, 9))

        def shift(delta):
            m = self.cal_month + delta
            y = self.cal_year
            if m < 1: m, y = 12, y - 1
            if m > 12: m, y = 1, y + 1
            self.cal_month, self.cal_year = m, y
            self.draw_calendar(parent, compact)
            if not compact and hasattr(self, "detail_panel"):
                self.draw_date_details()

        tk.Button(head, text="‹", command=lambda: shift(-1), bg=WHITE, relief="flat",
                  font=("Arial", 15)).pack(side="left")
        self.label(head, f"{calendar.month_name[self.cal_month]} {self.cal_year}",
                   12, DARK, True, bg=WHITE).pack(side="left", expand=True)
        tk.Button(head, text="›", command=lambda: shift(1), bg=WHITE, relief="flat",
                  font=("Arial", 15)).pack(side="right")
        grid = tk.Frame(parent, bg=WHITE)
        grid.pack(fill="both", expand=True)
        for c, name in enumerate(["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]):
            self.label(grid, name, 8, MUTED, True, bg=WHITE).grid(row=0, column=c, sticky="nsew", pady=4)
            grid.grid_columnconfigure(c, weight=1)
        for r, week in enumerate(calendar.monthcalendar(self.cal_year, self.cal_month), 1):
            grid.grid_rowconfigure(r, weight=1)
            for c, d in enumerate(week):
                if not d:
                    tk.Label(grid, bg=WHITE).grid(row=r, column=c, sticky="nsew")
                    continue
                is_selected = (self.selected_date == date(self.cal_year, self.cal_month, d))
                cell_bg = "#DCECF7" if is_selected else "#F8FBFD"
                cell = tk.Frame(grid, bg=cell_bg, highlightbackground=BORDER, highlightthickness=1)
                cell.grid(row=r, column=c, sticky="nsew", padx=2, pady=2)
                tk.Button(cell, text=str(d), bg=cell_bg, fg=DARK,
                          relief="flat", bd=0, font=("Arial", 9, "bold" if is_selected else "normal"),
                          command=lambda day=d, small=compact: self.select_date(day, small)).pack(fill="both", expand=True)
                count = self.event_count(date(self.cal_year, self.cal_month, d).isoformat())
                if count:
                    tk.Label(cell, text=f"+{count}", bg=BADGE_BG, fg=BADGE_FG,
                             font=("Arial", 8, "bold"), padx=6, pady=0,
                             highlightbackground=BADGE_BORDER,
                             highlightthickness=1).pack(pady=(0, 5))
        if compact:
            self.button(parent, "Buka kalender lengkap", self.show_calendar, False).pack(anchor="e", pady=(7, 0))

    def select_date(self, day, compact=False):
        self.selected_date = date(self.cal_year, self.cal_month, day)
        if compact:
            self.show_calendar()
        else:
            self.draw_calendar(self.calendar_panel)
            self.draw_date_details()

    def draw_date_details(self):
        if not hasattr(self, "detail_panel"):
            return
        for w in self.detail_panel.winfo_children():
            w.destroy()
        d = self.selected_date.isoformat()
        self.label(self.detail_panel, self.selected_date.strftime("%d %B %Y"),
                   13, DARK, True, bg=WHITE).pack(anchor="w")
        self.label(self.detail_panel, "Kegiatan pada tanggal ini", 9, MUTED, bg=WHITE).pack(anchor="w", pady=(3, 12))
        self.button(self.detail_panel, "+ Jadwal belajar", self.add_study).pack(fill="x", pady=3)
        self.button(self.detail_panel, "+ Jadwal tugas", self.add_task, False).pack(fill="x", pady=3)
        tk.Frame(self.detail_panel, bg=BORDER, height=1).pack(fill="x", pady=11)
        with db() as conn:
            studies = conn.execute("SELECT id,subject,event_time,duration,target,priority,color,done FROM study_schedule WHERE user_id=? AND event_date=? ORDER BY event_time",
                                   (self.user_id, d)).fetchall()
            tasks = conn.execute("SELECT id,title,subject,deadline_time,priority,color,done FROM tasks WHERE user_id=? AND deadline_date=? ORDER BY deadline_time",
                                 (self.user_id, d)).fetchall()
        # Daftar kegiatan berada di area yang bisa di-scroll (mouse atau scrollbar).
        holder = tk.Frame(self.detail_panel, bg=WHITE)
        holder.pack(fill="both", expand=True)
        canvas = tk.Canvas(holder, bg=WHITE, highlightthickness=0, bd=0, yscrollincrement=20, height=140)
        bar = ttk.Scrollbar(holder, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        self.event_list = tk.Frame(canvas, bg=WHITE)
        window_id = canvas.create_window(0, 0, window=self.event_list, anchor="nw")
        self.event_list.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window_id, width=e.width))
        if not studies and not tasks:
            self.label(self.event_list, "Belum ada kegiatan pada tanggal ini.",
                       9, MUTED, bg=WHITE, wraplength=250).pack(anchor="w", pady=8)
        for row in studies:
            self.event_card("study", row)
        for row in tasks:
            self.event_card("task", row)
        self.bind_wheel(self.detail_panel, canvas)   # scroll aktif di seluruh panel kanan

    def bind_wheel(self, widget, canvas):
        """Aktifkan scroll mouse pada widget ini dan seluruh isinya."""
        def on_wheel(e):
            bbox = canvas.bbox("all")
            if not bbox or bbox[3] <= canvas.winfo_height():
                return
            if getattr(e, "num", None) == 4:
                step = -2
            elif getattr(e, "num", None) == 5:
                step = 2
            else:
                step = -int(e.delta / 120) * 2 if e.delta else 0
            canvas.yview_scroll(step, "units")
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(ev, on_wheel, add="+")
        for child in widget.winfo_children():
            self.bind_wheel(child, canvas)

    def event_card(self, kind, row):
        bg = BLUE_SOFT if kind == "study" else YELLOW_SOFT
        box = tk.Frame(self.event_list, bg=bg, padx=8, pady=7)
        box.pack(fill="x", pady=4)
        tk.Frame(box, bg=row[6] if kind == "study" else row[5], width=5).pack(side="left", fill="y", padx=(0, 7))
        info = tk.Frame(box, bg=bg)
        info.pack(side="left", fill="x", expand=True)
        if kind == "study":
            self.label(info, f"{row[2]} · {row[1]}", 9, DARK, True, bg=bg).pack(anchor="w")
            self.label(info, f"{row[3]} menit · Prioritas {row[5]}", 8, MUTED, bg=bg).pack(anchor="w")
            if row[4]:
                self.label(info, f"Target: {row[4]}", 8, MUTED, bg=bg,
                           wraplength=200, justify="left").pack(anchor="w")
            done, item_id = row[7], row[0]
        else:
            self.label(info, f"{row[3]} · {row[1]}", 9, DARK, True, bg=bg).pack(anchor="w")
            self.label(info, f"{row[2] or 'Tanpa mata kuliah'} · Prioritas {row[4]}",
                       8, MUTED, bg=bg).pack(anchor="w")
            done, item_id = row[6], row[0]
        actions = tk.Frame(info, bg=bg)
        actions.pack(fill="x", pady=(4, 0))
        if not done:
            tk.Button(actions, text="Mulai timer", command=lambda: self.start_from_calendar(kind, row),
                      bg=PRIMARY, fg="white", relief="flat", bd=0,
                      font=("Arial", 8)).pack(side="left", padx=(0, 5))
        if not done:
            tk.Button(actions, text="Tandai selesai",
                      command=lambda: self.mark_done(kind, item_id),
                      bg="#EAF3FA", fg=DARK, relief="flat", bd=0,
                      font=("Arial", 8)).pack(side="left")
        else:
            self.label(actions, "✓ Selesai", 8, GREEN, True, bg=bg).pack(side="left")
        tk.Button(actions, text="Hapus", command=lambda: self.delete_event(kind, item_id),
                  bg=bg, fg=RED, relief="flat", bd=0, font=("Arial", 8)).pack(side="right")

    def start_from_calendar(self, kind, row):
        if kind == "study":
            # row: id, subject, time, duration, target, priority, color, done
            with db() as conn:
                rec = conn.execute("SELECT timer_mode,duration FROM study_schedule WHERE id=? AND user_id=?",
                                   (row[0], self.user_id)).fetchone()
            mode, duration = rec if rec else ("pomodoro", row[3])
            self.timer_mode = mode
            self.focus_minutes = 25 if mode == "pomodoro" else max(1, int(duration))
            self.break_minutes = 5
            self.active_study_title = row[1]
        else:
            self.timer_mode = "flexible"
            self.focus_minutes = 25
            self.active_study_title = row[1]
        self.flex_applied = True
        self.timer_phase = "focus"
        self.completed_cycles = 0
        self.timer_remaining = self.focus_minutes * 60
        self.show_timer()
        self.start_timer()

    def mark_done(self, kind, item_id):
        table = "study_schedule" if kind == "study" else "tasks"
        with db() as conn:
            conn.execute(f"UPDATE {table} SET done=1 WHERE id=? AND user_id=?",
                         (item_id, self.user_id))
        self.draw_date_details()

    def delete_event(self, kind, item_id):
        if not messagebox.askyesno("Hapus", "Hapus kegiatan ini?"):
            return
        table = "study_schedule" if kind == "study" else "tasks"
        with db() as conn:
            conn.execute(f"DELETE FROM {table} WHERE id=? AND user_id=?", (item_id, self.user_id))
        self.draw_calendar(self.calendar_panel)
        self.draw_date_details()

    # ---------- Add schedule / task forms ----------
    def event_form(self, title, fields, save_fn):
        win = tk.Toplevel(self.root)
        apply_window_icon(win)
        win.title(title)
        win.geometry("430x640")
        win.configure(bg=WHITE)
        win.transient(self.root)
        win.grab_set()
        canvas = tk.Canvas(win, bg=WHITE, highlightthickness=0)
        scroll = ttk.Scrollbar(win, orient="vertical", command=canvas.yview)
        form = tk.Frame(canvas, bg=WHITE, padx=22, pady=18)
        form.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=form, anchor="nw", width=405)
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.label(form, title, 16, DARK, True, bg=WHITE).pack(anchor="w", pady=(0, 12))
        vars_, color = {}, {"value": BLUE_SOFT}
        mode_var = None
        duration_widget = None
        for name, kind, default, *extra in fields:
            self.label(form, name, 9, MUTED, True, bg=WHITE).pack(anchor="w", pady=(7, 3))
            if kind == "entry":
                v = tk.StringVar(value=default)
                widget = self.entry(form, v)
                widget.pack(fill="x", ipady=5)
                vars_[name] = v
                if name == "Durasi (menit)":
                    duration_widget = widget
            elif kind == "mode":
                v = tk.StringVar(value=default)
                combo = ttk.Combobox(form, textvariable=v, values=["Pomodoro", "Fleksibel"], state="readonly")
                combo.pack(fill="x", ipady=3)
                vars_[name] = v
                mode_var = v
            elif kind == "combo":
                v = tk.StringVar(value=default)
                ttk.Combobox(form, textvariable=v, values=extra[0],
                             state="readonly").pack(fill="x", ipady=3)
                vars_[name] = v
            elif kind == "reminder":
                v = tk.StringVar(value=default)
                ttk.Combobox(form, textvariable=v, values=list(REMINDERS),
                             state="readonly").pack(fill="x", ipady=3)
                vars_[name] = v
            elif kind == "color":
                row = tk.Frame(form, bg=WHITE)
                row.pack(fill="x")
                swatch = tk.Label(row, text="       ", bg=color["value"])
                swatch.pack(side="left", padx=(0, 8))
                def choose():
                    picked = colorchooser.askcolor(color=color["value"], parent=win)
                    if picked and picked[1]:
                        color["value"] = picked[1]
                        swatch.config(bg=picked[1])
                self.button(row, "Pilih warna", choose, False).pack(side="left")

        if mode_var is not None and duration_widget is not None:
            def update_duration(*_, mode_value=mode_var, duration_entry=duration_widget):
                is_flexible = mode_value.get() == "Fleksibel"
                duration_entry.config(state="normal" if is_flexible else "disabled")
                if not is_flexible:
                    vars_["Durasi (menit)"].set("25")
                elif vars_["Durasi (menit)"].get() == "25":
                    vars_["Durasi (menit)"].set("")
            for child in form.winfo_children():
                if isinstance(child, ttk.Combobox) and child.cget("textvariable") == str(mode_var):
                    child.bind("<<ComboboxSelected>>", update_duration)
                    update_duration()
                    break

        def submit():
            save_fn({k: v.get().strip() for k, v in vars_.items()}, color["value"], win)
        self.button(form, "Simpan", submit).pack(fill="x", pady=(18, 8))
        self.button(form, "Batal", win.destroy, False).pack(fill="x")

    def add_study(self):
        fields = [
            ("Mata pelajaran", "entry", ""),
            ("Tanggal (YYYY-MM-DD)", "entry", self.selected_date.isoformat()),
            ("Jam (HH:MM)", "entry", "19:00"),
            ("Mode timer", "mode", "Pomodoro"),
            ("Durasi (menit)", "entry", "25"),
            ("Target belajar", "entry", ""),
            ("Prioritas", "combo", "Sedang", ["Tinggi", "Sedang", "Rendah"]),
            ("Warna", "color", ""),
            ("Pengingat", "reminder", "30 menit sebelumnya")
        ]
        def save(v, color, win):
            try:
                datetime.strptime(v["Tanggal (YYYY-MM-DD)"], "%Y-%m-%d")
                datetime.strptime(v["Jam (HH:MM)"], "%H:%M")
                mode = "pomodoro" if v["Mode timer"] == "Pomodoro" else "flexible"
                duration = 25 if mode == "pomodoro" else int(v["Durasi (menit)"])
                if duration < 1: raise ValueError
            except ValueError:
                messagebox.showerror("Data tidak valid", "Periksa tanggal, jam, dan durasi.", parent=win)
                return
            if not v["Mata pelajaran"]:
                messagebox.showwarning("Data kurang", "Isi mata pelajaran.", parent=win)
                return
            with db() as conn:
                conn.execute("""INSERT INTO study_schedule
                    (user_id,subject,event_date,event_time,duration,target,priority,color,reminder,timer_mode)
                    VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (self.user_id, v["Mata pelajaran"], v["Tanggal (YYYY-MM-DD)"],
                     v["Jam (HH:MM)"], duration, v["Target belajar"], v["Prioritas"],
                     color, REMINDERS[v["Pengingat"]], mode))
            self.selected_date = date.fromisoformat(v["Tanggal (YYYY-MM-DD)"])
            self.cal_year, self.cal_month = self.selected_date.year, self.selected_date.month
            win.destroy()
            self.draw_calendar(self.calendar_panel)
            self.draw_date_details()
        self.event_form("Tambah jadwal belajar", fields, save)

    def add_task(self):
        fields = [
            ("Nama tugas", "entry", ""),
            ("Mata pelajaran", "entry", ""),
            ("Deadline (YYYY-MM-DD)", "entry", self.selected_date.isoformat()),
            ("Jam deadline (HH:MM)", "entry", "23:59"),
            ("Prioritas", "combo", "Sedang", ["Tinggi", "Sedang", "Rendah"]),
            ("Warna", "color", ""),
            ("Pengingat", "reminder", "1 hari sebelumnya")
        ]
        def save(v, color, win):
            try:
                datetime.strptime(v["Deadline (YYYY-MM-DD)"], "%Y-%m-%d")
                datetime.strptime(v["Jam deadline (HH:MM)"], "%H:%M")
            except ValueError:
                messagebox.showerror("Data tidak valid", "Periksa format tanggal dan jam.", parent=win)
                return
            if not v["Nama tugas"]:
                messagebox.showwarning("Data kurang", "Isi nama tugas.", parent=win)
                return
            with db() as conn:
                conn.execute("""INSERT INTO tasks
                    (user_id,title,subject,deadline_date,deadline_time,priority,color,reminder)
                    VALUES(?,?,?,?,?,?,?,?)""",
                    (self.user_id, v["Nama tugas"], v["Mata pelajaran"],
                     v["Deadline (YYYY-MM-DD)"], v["Jam deadline (HH:MM)"],
                     v["Prioritas"], color, REMINDERS[v["Pengingat"]]))
            self.selected_date = date.fromisoformat(v["Deadline (YYYY-MM-DD)"])
            self.cal_year, self.cal_month = self.selected_date.year, self.selected_date.month
            win.destroy()
            self.draw_calendar(self.calendar_panel)
            self.draw_date_details()
        self.event_form("Tambah jadwal tugas", fields, save)

    # ---------- Timer ----------
    def show_timer(self):
        self.clear_page()
        self.on_timer_page = True
        self.page.grid_columnconfigure(0, weight=1)
        self.header("Study Timer", "Pomodoro menggunakan waktu tetap; mode fleksibel tanpa sesi istirahat.")
        panel = tk.Frame(self.page, bg=WHITE, padx=28, pady=25, highlightbackground=BORDER, highlightthickness=1)
        panel.grid(row=1, column=0, sticky="ew", padx=26)
        mode = tk.Frame(panel, bg=WHITE)
        mode.pack()
        self.mode_var = tk.StringVar(value=self.timer_mode)
        ttk.Radiobutton(mode, text="Pomodoro", variable=self.mode_var,
                        value="pomodoro", command=self.change_mode).pack(side="left", padx=8)
        ttk.Radiobutton(mode, text="Fleksibel", variable=self.mode_var,
                        value="flexible", command=self.change_mode).pack(side="left", padx=8)
        settings = tk.Frame(panel, bg=WHITE)
        settings.pack(pady=15)
        flex_idle = self.timer_mode == "flexible" and not self.flex_applied
        self.focus_var = tk.StringVar(value="" if flex_idle else str(self.focus_minutes))
        self.break_var = tk.StringVar(value="5")
        if self.timer_mode == "flexible":
            self.label(settings, "Durasi belajar (menit)", 9, MUTED, bg=WHITE).grid(row=0, column=0, padx=8)
            self.entry(settings, self.focus_var, 10).grid(row=1, column=0, padx=8, ipady=5)
            self.button(settings, "Terapkan durasi", self.apply_timer, False).grid(row=1, column=1, padx=8)
        else:
            self.label(settings, "Belajar 25 menit  ·  Istirahat 5 menit  ·  Otomatis", 10, PRIMARY, True, bg=WHITE).pack()
        self.phase_label = self.label(panel, self.phase_text(), 11, PRIMARY, True, bg=WHITE)
        self.phase_label.pack(pady=(8, 0))
        self.timer_label = self.label(panel, self.format_time(self.display_seconds()), 52, DARK, True, bg=WHITE)
        self.timer_label.pack(pady=5)
        self.cycle_label = self.label(panel, self.cycle_text(), 9, MUTED, bg=WHITE)
        self.cycle_label.pack(pady=(0, 12))
        controls = tk.Frame(panel, bg=WHITE)
        controls.pack()
        self.button(controls, "Mulai", self.start_timer).pack(side="left", padx=5)
        self.button(controls, "Jeda", self.pause_timer, False).pack(side="left", padx=5)
        self.button(controls, "Reset", self.reset_timer, False).pack(side="left", padx=5)
        if self.active_study_title:
            self.label(panel, f"Jadwal: {self.active_study_title}", 9, MUTED, bg=WHITE).pack(pady=(10, 0))
        note = tk.Frame(self.page, bg=GREEN_SOFT, padx=18, pady=15, highlightbackground="#D6E9DC", highlightthickness=1)
        note.grid(row=2, column=0, sticky="ew", padx=26, pady=15)
        note_text = ("Fleksibel: isi durasi lalu terapkan, kemudian tekan Mulai. Timer menghitung mundur tanpa sesi istirahat." if self.timer_mode == "flexible"
                     else "Pomodoro: 25 menit belajar dan 5 menit istirahat. Siklus berjalan otomatis hingga 4 sesi fokus selesai.")
        self.label(note, note_text, 9, DARK, bg=GREEN_SOFT, wraplength=850, justify="left").pack(anchor="w")

    @staticmethod
    def format_time(seconds):
        m, s = divmod(max(0, seconds), 60)
        return f"{m:02d}:{s:02d}"

    def display_seconds(self):
        return self.timer_remaining

    def idle_seconds(self):
        """Waktu yang tampil saat timer belum berjalan: fleksibel belum diterapkan = 00:00."""
        if self.timer_mode == "flexible" and not self.flex_applied:
            return 0
        return self.focus_minutes * 60

    def phase_text(self):
        return "WAKTU FOKUS" if self.timer_phase == "focus" else "WAKTU ISTIRAHAT"

    def cycle_text(self):
        if self.timer_mode == "flexible":
            if self.flex_applied:
                return f"Target durasi: {self.focus_minutes} menit"
            return "Isi durasi lalu tekan Terapkan durasi"
        return f"Sesi fokus selesai: {self.completed_cycles}/4"

    def change_mode(self):
        self.timer_session_active = False
        self.pause_timer()
        self.timer_mode = self.mode_var.get()
        self.flex_applied = False
        if self.timer_mode == "pomodoro":
            self.focus_minutes, self.break_minutes = 25, 5
        else:
            self.focus_minutes = 25
        self.timer_phase = "focus"
        self.completed_cycles = 0
        self.timer_remaining = self.idle_seconds()
        self.show_timer()

    def apply_timer(self):
        if self.timer_mode == "pomodoro":
            self.focus_minutes, self.break_minutes = 25, 5
        else:
            try:
                f = int(self.focus_var.get())
                if not 1 <= f <= 600:
                    raise ValueError
            except (ValueError, TypeError):
                messagebox.showerror("Durasi salah", "Masukkan durasi fleksibel antara 1–600 menit.")
                return
            self.focus_minutes = f
            self.flex_applied = True
        self.timer_phase = "focus"
        self.completed_cycles = 0
        self.timer_remaining = self.focus_minutes * 60
        self.update_timer_display()

    def start_timer(self):
        if self.timer_running:
            return
        if self.timer_mode == "flexible" and not self.flex_applied:
            messagebox.showinfo("Studify Timer", "Isi durasi belajar lalu tekan Terapkan durasi dulu.")
            return
        self.timer_running = True
        self.timer_session_active = True
        self.refresh_mini_timer()
        self.tick()

    def tick(self):
        if not self.timer_running:
            return
        if self.timer_remaining <= 0:
            self.finish_phase()
            return
        self.update_timer_display()
        self.timer_remaining -= 1
        self.timer_after_id = self.root.after(1000, self.tick)

    def pause_timer(self):
        self.timer_running = False
        if self.timer_after_id:
            try: self.root.after_cancel(self.timer_after_id)
            except tk.TclError: pass
            self.timer_after_id = None
        if hasattr(self, "phase_label") and self.phase_label.winfo_exists():
            self.phase_label.config(text=self.phase_text() + " · DIJEDA")
        self.refresh_mini_timer()

    def reset_timer(self):
        self.pause_timer()
        self.timer_session_active = False
        self.timer_phase = "focus"
        self.completed_cycles = 0
        self.timer_remaining = self.idle_seconds()
        self.update_timer_display()

    def finish_phase(self):
        self.timer_running = False
        self.timer_after_id = None
        if self.timer_phase == "focus":
            with db() as conn:
                conn.execute("""INSERT INTO study_sessions
                    (user_id,minutes,session_date,session_type,created_at)
                    VALUES(?,?,?,?,?)""",
                    (self.user_id, self.focus_minutes, date.today().isoformat(),
                     self.timer_mode, datetime.now().isoformat(timespec="seconds")))
            self.play_alarm_sound()
            if self.timer_mode == "flexible":
                self.timer_session_active = False
                self.flex_applied = False
                self.timer_phase = "focus"
                self.timer_remaining = 0
                self.update_timer_display()
                try:
                    if self.focus_var is not None:
                        self.focus_var.set("")
                except (AttributeError, tk.TclError):
                    pass
                self.update_timer_display()
                self.notify_timer_done("Timer fleksibel selesai!")
                return
            self.completed_cycles += 1
            self.timer_phase = "break"
            next_minutes = 5
            msg = "Sesi fokus selesai. Waktu istirahat 5 menit."
        else:
            self.play_alarm_sound()
            if self.completed_cycles >= 4:
                self.timer_phase = "focus"
                self.completed_cycles = 0
                self.timer_remaining = self.focus_minutes * 60
                self.timer_session_active = False
                self.update_timer_display()
                self.notify_timer_done("Siklus Pomodoro selesai. Kerja bagus!")
                return
            self.timer_phase = "focus"
            next_minutes = self.focus_minutes
            msg = "Istirahat selesai. Sesi fokus berikutnya dimulai."
        self.timer_remaining = next_minutes * 60
        self.update_timer_display()
        # Siklus Pomodoro berjalan otomatis tanpa perlu menekan Mulai lagi.
        self.root.after(250, lambda: self.start_next_phase(msg))

    def notify_timer_done(self, message):
        """Tampilkan jendela utama lalu munculkan notifikasi TANPA memblokir aplikasi.
        Dipanggil dari callback timer, jadi dialog ditunda sampai jendela benar-benar tampil."""
        self.restore_main()

        def _show():
            try:
                messagebox.showinfo("Studify Timer", message, modal=False)
            except Exception:
                pass
        self.root.after(350, _show)

    def start_next_phase(self, message):
        if not self.winfo_alive():
            return
        if hasattr(self, "phase_label") and self.phase_label.winfo_exists():
            self.phase_label.config(text=self.phase_text() + " · " + message)
        self.timer_running = True
        self.tick()

    def winfo_alive(self):
        try:
            return bool(self.root.winfo_exists()) and self.user_id is not None
        except tk.TclError:
            return False

    def update_timer_display(self):
        try:
            if hasattr(self, "timer_label") and self.timer_label.winfo_exists():
                self.timer_label.config(text=self.format_time(self.display_seconds()))
                self.phase_label.config(text=self.phase_text())
                self.cycle_label.config(text=self.cycle_text())
        except tk.TclError:
            pass
        self.refresh_mini_timer()

    # ---------- Analytics ----------
    def show_analytics(self):
        self.clear_page()
        # Kolom 0 dan 5 hanya penjaga margin 26 px; kolom 1-4 berlebar sama.
        self.page.grid_columnconfigure(0, minsize=26)
        self.page.grid_columnconfigure(5, minsize=26)
        for c in range(1, 5):
            self.page.grid_columnconfigure(c, weight=1, uniform="stat")
        self.page.grid_rowconfigure(2, weight=1)
        self.header("Analytics", "Rekap hasil belajar dan target yang belum tercapai.",
                    column=1, span=4, padx=0)
        today = date.today()
        days = [today - timedelta(days=i) for i in reversed(range(7))]
        values = []
        with db() as conn:
            for d in days:
                val = conn.execute("SELECT COALESCE(SUM(minutes),0) FROM study_sessions WHERE user_id=? AND session_date=?",
                                   (self.user_id, d.isoformat())).fetchone()[0]
                values.append(val)
            total = conn.execute("SELECT COUNT(*) FROM study_schedule WHERE user_id=?",
                                 (self.user_id,)).fetchone()[0]
            done = conn.execute("SELECT COUNT(*) FROM study_schedule WHERE user_id=? AND done=1",
                                (self.user_id,)).fetchone()[0]
            study_rows = conn.execute("""SELECT event_date,event_time,subject,target,priority
                FROM study_schedule WHERE user_id=? AND done=0""", (self.user_id,)).fetchall()
            task_rows = conn.execute("""SELECT deadline_date,deadline_time,title,subject,priority
                FROM tasks WHERE user_id=? AND done=0""", (self.user_id,)).fetchall()
        now_text = datetime.now().strftime("%Y-%m-%d %H:%M")
        targets = []
        for d, t, subject, target, pr in study_rows:
            targets.append((d, t, "Jadwal belajar", subject, target or "-", pr,
                            "Terlewat" if f"{d} {t}" < now_text else "Belum"))
        for d, t, title, subject, pr in task_rows:
            targets.append((d, t, "Tugas", title, subject or "-", pr,
                            "Terlewat" if f"{d} {t}" < now_text else "Belum"))
        targets.sort(key=lambda r: (r[0], r[1]))
        avg = round(sum(values) / 7, 1)
        pct = round(done / total * 100) if total else 0
        most_i, least_i = values.index(max(values)), values.index(min(values))
        cards = [
            ("Rata-rata belajar harian", f"{avg} mnt", "Rata-rata 7 hari"),
            ("Jadwal belajar selesai", f"{pct}%", f"{done} dari {total} jadwal"),
            ("Hari paling banyak belajar", days[most_i].strftime("%a, %d %b"), f"{values[most_i]} menit"),
            ("Hari paling sedikit belajar", days[least_i].strftime("%a, %d %b"), f"{values[least_i]} menit")
        ]
        for i, item in enumerate(cards):
            # Jarak antarkartu 12 px dan lebar keempat kartu sama.
            self.card(self.page, *item).grid(row=1, column=i + 1, sticky="nsew",
                                             padx=(i * 3, 9 - i * 3))
        # Grafik (kiri, setengah lebar) dan target (kanan, setengah lebar) bersebelahan.
        chart_panel = tk.Frame(self.page, bg=WHITE, padx=18, pady=14)
        chart_panel.grid(row=2, column=1, columnspan=2, sticky="nsew", padx=(0, 8), pady=(16, 18))
        self.label(chart_panel, "Rata-rata belajar harian · 7 hari terakhir",
                   12, DARK, True, bg=WHITE).pack(anchor="w")
        self.draw_chart(chart_panel, days, values)
        target_panel = tk.Frame(self.page, bg=WHITE, padx=18, pady=14)
        target_panel.grid(row=2, column=3, columnspan=2, sticky="nsew", padx=(8, 0), pady=(16, 18))
        self.label(target_panel, "Target belajar & tugas yang belum dicapai", 12, DARK, True, bg=WHITE).pack(anchor="w")
        if not targets:
            self.label(target_panel, "Tidak ada target tertunda.", 9, GREEN, bg=WHITE).pack(anchor="w", pady=10)
        else:
            t = self.tree(target_panel,
                          ("date", "time", "kind", "name", "target", "priority", "status"),
                          ("Tanggal", "Jam", "Jenis", "Nama", "Target / Mapel", "Prioritas", "Status"),
                          (85, 45, 85, 95, 95, 60, 60),
                          height=6, scroll=True)
            t.tag_configure("late", foreground=RED)
            for row in targets:
                t.insert("", "end", values=row, tags=("late",) if row[-1] == "Terlewat" else ())

    def draw_chart(self, parent, days, values):
        canvas = tk.Canvas(parent, height=185, bg=WHITE, highlightthickness=0)
        canvas.pack(fill="both", expand=True, pady=(8, 0))

        def draw(event=None):
            width = max(canvas.winfo_width(), 300)
            height = max(canvas.winfo_height(), 150)
            canvas.delete("all")
            left, right, top, bottom = 30, width - 12, 15, height - 32
            canvas.create_line(left, bottom, right, bottom, fill=BORDER)
            max_val = max(values) or 1
            slot = (right - left) / 7
            bw = min(42, slot * .55)
            for i, (d, val) in enumerate(zip(days, values)):
                x = left + slot * (i + .5)
                h = val / max_val * (bottom - top - 15)
                y = bottom - h
                canvas.create_rectangle(x - bw / 2, y, x + bw / 2, bottom,
                                        fill=PRIMARY, outline="")
                canvas.create_text(x, max(top + 5, y - 8), text=str(val),
                                   fill=DARK, font=("Arial", 8))
                canvas.create_text(x, bottom + 17, text=d.strftime("%a"),
                                   fill=MUTED, font=("Arial", 8))

        canvas.bind("<Configure>", draw)

    # ---------- File management ----------
    def show_file_manager(self):
        self.clear_page()
        self.page.grid_columnconfigure(0, weight=1)
        self.header("Data & Laporan Belajar", "Ekspor data Studify ke CSV/TXT dan buka kembali file hasil ekspor.")
        panel = tk.Frame(self.page, bg=WHITE, padx=24, pady=23, highlightbackground=BORDER, highlightthickness=1)
        panel.grid(row=1, column=0, sticky="ew", padx=26, pady=8)
        self.label(panel, "Ekspor data", 13, DARK, True, bg=WHITE).pack(anchor="w")
        self.button(panel, "Ekspor jadwal belajar dan tugas (CSV)", self.export_csv).pack(anchor="w", pady=(12, 5))
        self.button(panel, "Simpan laporan belajar (TXT)", self.export_report, False).pack(anchor="w", pady=5)
        self.label(panel, "Buka file", 13, DARK, True, bg=WHITE).pack(anchor="w", pady=(20, 4))
        self.button(panel, "Buka dan baca file CSV/TXT", self.open_exported_file, False).pack(anchor="w", pady=5)

    def export_csv(self):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".csv", filetypes=[("CSV", "*.csv")], title="Simpan data Studify")
        if not path: return
        with db() as conn, open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["Jenis", "Nama", "Mata Kuliah", "Tanggal", "Jam", "Durasi", "Mode", "Prioritas", "Status"])
            for r in conn.execute("SELECT subject, event_date,event_time,duration,timer_mode,priority,done FROM study_schedule WHERE user_id=?", (self.user_id,)):
                writer.writerow(["Belajar", r[0], r[0], r[1], r[2], r[3], r[4], r[5], "Selesai" if r[6] else "Terjadwal"])
            for r in conn.execute("SELECT title,subject,deadline_date,deadline_time,priority,done FROM tasks WHERE user_id=?", (self.user_id,)):
                writer.writerow(["Tugas", r[0], r[1] or "", r[2], r[3], "", "", r[4], "Selesai" if r[5] else "Belum selesai"])
        messagebox.showinfo("Ekspor berhasil", f"Data tersimpan di:\n{path}")

    def export_report(self):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".txt", filetypes=[("Text", "*.txt")], title="Simpan laporan belajar")
        if not path: return
        with db() as conn:
            sessions = conn.execute("SELECT session_date, SUM(minutes), COUNT(*) FROM study_sessions WHERE user_id=? GROUP BY session_date ORDER BY session_date", (self.user_id,)).fetchall()
            tasks = conn.execute("SELECT title,deadline_date,done FROM tasks WHERE user_id=? ORDER BY deadline_date", (self.user_id,)).fetchall()
        with open(path, "w", encoding="utf-8") as f:
            f.write("LAPORAN BELAJAR STUDIFY\n")
            f.write(f"Pengguna: {self.username}\n\nREKAP SESI BELAJAR\n")
            for d, mins, count in sessions: f.write(f"{d}: {mins} menit ({count} sesi)\n")
            f.write("\nDAFTAR TUGAS\n")
            for title, deadline, done in tasks: f.write(f"{title} | Deadline: {deadline} | {'Selesai' if done else 'Belum selesai'}\n")
        messagebox.showinfo("Laporan tersimpan", f"File TXT berhasil dibuat:\n{path}")

    def open_exported_file(self):
        path = filedialog.askopenfilename(
            parent=self.root,
            filetypes=[("File CSV/TXT", "*.csv *.txt"), ("Semua file", "*.*")],
            title="Pilih file untuk dibaca")
        if not path:
            return
        name = os.path.basename(path)
        is_csv = path.lower().endswith(".csv")
        try:
            size = os.path.getsize(path)
            if is_csv:
                with open(path, "r", newline="", encoding="utf-8-sig") as f:
                    rows = list(csv.reader(f))
                lines = []
            else:
                with open(path, "r", encoding="utf-8-sig") as f:
                    lines = f.read().splitlines()
                rows = []
        except (OSError, UnicodeError, csv.Error) as e:
            messagebox.showerror("Gagal membuka file", str(e))
            return

        size_text = f"{size} B" if size < 1024 else f"{size / 1024:.1f} KB"
        if is_csv:
            info = f"{max(len(rows) - 1, 0)} baris data · {len(rows[0]) if rows else 0} kolom · {size_text}"
        else:
            info = f"{len(lines)} baris · {size_text}"

        PAPER_BG = "#EEF2F6"
        win = tk.Toplevel(self.root)
        apply_window_icon(win)
        win.title(f"{name} — Studify")
        win.geometry("900x600")
        win.minsize(640, 420)
        win.configure(bg=PAPER_BG)
        win.transient(self.root)

        top = tk.Frame(win, bg=PAPER_BG)
        top.pack(fill="x", padx=24, pady=(16, 8))
        tk.Label(top, text=name, bg=PAPER_BG, fg=DARK, font=(FONT, 12, "bold")).pack(side="left")
        tk.Label(top, text=info, bg=PAPER_BG, fg=MUTED, font=(FONT, 9)).pack(side="right")

        paper = tk.Frame(win, bg=WHITE, highlightthickness=1, highlightbackground="#D5DEE7")
        paper.pack(fill="both", expand=True, padx=24)

        footer = tk.Frame(win, bg=PAPER_BG)
        footer.pack(fill="x", padx=24, pady=14)
        tk.Button(footer, text="Tutup", command=win.destroy, bg=PRIMARY, fg=WHITE,
                  activebackground="#5D8FB7", activeforeground=WHITE, relief="flat", bd=0,
                  font=(FONT, 9, "bold"), padx=22, pady=7, cursor="hand2").pack(side="right")

        if is_csv:
            self._preview_csv(paper, win, rows)
        else:
            copy_btn = tk.Button(footer, text="Salin teks", bg="#E0E8EF", fg=DARK,
                                 activebackground="#D3DEE8", activeforeground=DARK,
                                 relief="flat", bd=0, font=(FONT, 9, "bold"), padx=18, pady=7,
                                 cursor="hand2",
                                 command=lambda: (win.clipboard_clear(),
                                                  win.clipboard_append("\n".join(lines))))
            copy_btn.pack(side="right", padx=(0, 8))
            self._preview_txt(paper, lines)

    def _preview_csv(self, paper, win, rows):
        if not rows:
            tk.Label(paper, text="File CSV ini masih kosong.", bg=WHITE, fg=MUTED,
                     font=(FONT, 11)).pack(pady=40)
            return
        columns = [f"col{i}" for i in range(len(rows[0]))]
        wrap = tk.Frame(paper, bg=WHITE)
        wrap.pack(fill="both", expand=True, padx=2, pady=2)
        ybar = ttk.Scrollbar(wrap, orient="vertical")
        xbar = ttk.Scrollbar(wrap, orient="horizontal")
        style = ttk.Style(win)
        style.configure("Preview.Treeview", font=(FONT, 10), rowheight=30, background=WHITE,
                        fieldbackground=WHITE, foreground=DARK, borderwidth=0)
        style.configure("Preview.Treeview.Heading", font=(FONT, 9, "bold"), background="#F1F5F9",
                        foreground="#526477", padding=(8, 8), relief="flat")
        style.map("Preview.Treeview", background=[("selected", LIGHT)],
                  foreground=[("selected", DARK)])
        tree = ttk.Treeview(wrap, columns=columns, show="headings", style="Preview.Treeview",
                            yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        ybar.config(command=tree.yview)
        xbar.config(command=tree.xview)
        ybar.pack(side="right", fill="y")
        xbar.pack(side="bottom", fill="x")
        tree.pack(side="left", fill="both", expand=True)
        for i, heading in enumerate(rows[0]):
            tree.heading(columns[i], text=heading or f"Kolom {i + 1}")
            tree.column(columns[i], width=max(100, min(180, len(heading) * 11)),
                        minwidth=80, anchor="w", stretch=True)
        tree.tag_configure("even", background="#F7FAFC")
        for index, row in enumerate(rows[1:]):
            padded = row + [""] * (len(columns) - len(row))
            tree.insert("", "end", values=padded[:len(columns)],
                        tags=("even",) if index % 2 else ())

    def _preview_txt(self, paper, lines):
        """Laporan Studify tampil sebagai dua tabel; file TXT lain tampil seperti editor teks."""
        report = bool(lines) and lines[0].strip().upper().startswith("LAPORAN BELAJAR")
        if report and self._preview_report(paper, lines):
            return
        self._preview_plain(paper, lines)

    def _preview_style(self, widget):
        style = ttk.Style(widget)
        style.configure("Preview.Treeview", font=(FONT, 10), rowheight=30, background=WHITE,
                        fieldbackground=WHITE, foreground=DARK, borderwidth=0)
        style.configure("Preview.Treeview.Heading", font=(FONT, 9, "bold"), background="#F1F5F9",
                        foreground="#526477", padding=(8, 8), relief="flat")
        style.map("Preview.Treeview", background=[("selected", LIGHT)],
                  foreground=[("selected", DARK)])

    def _preview_report(self, paper, lines):
        study_re = re.compile(r"^(\d{4}-\d{2}-\d{2}): (\d+) menit \((\d+) sesi\)$")
        task_re = re.compile(r"^(.*) \| Deadline: (.*) \| (Selesai|Belum selesai)$")
        user, sessions, tasks = "-", [], []
        for line in lines[1:]:
            line = line.strip()
            if line.startswith("Pengguna:"):
                user = line.split(":", 1)[1].strip() or "-"
            elif study_re.match(line):
                sessions.append(study_re.match(line).groups())
            elif task_re.match(line):
                tasks.append(task_re.match(line).groups())
        if not sessions and not tasks:
            return False

        self._preview_style(paper)
        body = tk.Frame(paper, bg=WHITE, padx=26, pady=20)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="Laporan belajar", bg=WHITE, fg=DARK,
                 font=(FONT, 16, "bold")).pack(anchor="w")
        total = sum(int(m) for _, m, _ in sessions)
        done = sum(1 for t in tasks if t[2] == "Selesai")
        tk.Label(body, text=f"{user}  ·  {total} menit belajar dalam "
                            f"{sum(int(c) for _, _, c in sessions)} sesi  ·  "
                            f"{done} dari {len(tasks)} tugas selesai",
                 bg=WHITE, fg=MUTED, font=(FONT, 10)).pack(anchor="w", pady=(2, 14))

        cols = tk.Frame(body, bg=WHITE)
        cols.pack(fill="both", expand=True)
        cols.grid_columnconfigure(0, weight=2, uniform="rep")
        cols.grid_columnconfigure(1, weight=3, uniform="rep")
        cols.grid_rowconfigure(0, weight=1)

        def table(col, title, headings, widths, rows, padx):
            box = tk.Frame(cols, bg=WHITE)
            box.grid(row=0, column=col, sticky="nsew", padx=padx)
            tk.Label(box, text=title, bg=WHITE, fg=DARK, font=(FONT, 10, "bold")).pack(anchor="w", pady=(0, 6))
            holder = tk.Frame(box, bg=WHITE, highlightthickness=1, highlightbackground="#E1E8EF")
            holder.pack(fill="both", expand=True)
            names = [f"c{i}" for i in range(len(headings))]
            tree = ttk.Treeview(holder, columns=names, show="headings", style="Preview.Treeview")
            bar = ttk.Scrollbar(holder, orient="vertical", command=tree.yview)
            tree.configure(yscrollcommand=bar.set)
            bar.pack(side="right", fill="y")
            tree.pack(side="left", fill="both", expand=True)
            for n, h, w in zip(names, headings, widths):
                tree.heading(n, text=h)
                tree.column(n, width=w, minwidth=50, anchor="w", stretch=True)
            tree.tag_configure("odd", background="#F7FAFC")
            for i, r in enumerate(rows):
                tree.insert("", "end", values=r, tags=("odd",) if i % 2 else ())

        table(0, "Sesi belajar", ("Tanggal", "Durasi", "Sesi"), (100, 70, 50),
              [(d, f"{m} menit", c) for d, m, c in sessions], (0, 10))
        table(1, "Daftar tugas", ("Tugas", "Deadline", "Status"), (170, 90, 90),
              tasks, (10, 0))
        return True

    def _preview_plain(self, paper, lines):
        """Tampilan teks biasa dengan nomor baris, seperti editor sederhana."""
        wrap = tk.Frame(paper, bg=WHITE)
        wrap.pack(fill="both", expand=True)
        ybar = ttk.Scrollbar(wrap, orient="vertical")
        xbar = ttk.Scrollbar(wrap, orient="horizontal")
        digits = max(3, len(str(max(len(lines), 1))))
        gutter = tk.Text(wrap, width=digits + 1, bg="#F4F6F9", fg="#9AA7B5", relief="flat", bd=0,
                         font=("Consolas", 10), padx=8, pady=12, takefocus=0, cursor="arrow",
                         wrap="none", highlightthickness=0)
        area = tk.Text(wrap, wrap="none", bg=WHITE, fg=DARK, relief="flat", bd=0,
                       font=("Consolas", 10), padx=14, pady=12, cursor="arrow",
                       selectbackground=LIGHT, selectforeground=DARK, insertwidth=0,
                       highlightthickness=0, xscrollcommand=xbar.set,
                       yscrollcommand=lambda a, b: (ybar.set(a, b), gutter.yview_moveto(a)))
        gutter.tag_configure("num", justify="right")
        gutter.insert("1.0", "\n".join(str(i) for i in range(1, max(len(lines), 1) + 1)), "num")
        gutter.config(state="disabled")
        gutter.bind("<MouseWheel>", lambda e: "break")
        area.insert("1.0", "\n".join(lines) if lines else "(File kosong)")
        area.config(state="disabled")
        ybar.config(command=area.yview)
        xbar.config(command=area.xview)
        ybar.pack(side="right", fill="y")
        xbar.pack(side="bottom", fill="x")
        gutter.pack(side="left", fill="y")
        tk.Frame(wrap, bg="#E3EAF1", width=1).pack(side="left", fill="y")
        area.pack(side="left", fill="both", expand=True)

    # ---------- Reminders ----------
    def check_reminders(self):
        if not self.user_id:
            return
        now = datetime.now()
        pending = []
        with db() as conn:
            studies = conn.execute("""SELECT id,subject,event_date,event_time,reminder
                FROM study_schedule WHERE user_id=? AND done=0 AND reminder>0""",
                (self.user_id,)).fetchall()
            tasks = conn.execute("""SELECT id,title,deadline_date,deadline_time,reminder
                FROM tasks WHERE user_id=? AND done=0 AND reminder>0""",
                (self.user_id,)).fetchall()
            events = [("study", r) for r in studies] + [("task", r) for r in tasks]
            for kind, r in events:
                event_id, title, d, tm, lead = r
                try:
                    event_dt = datetime.strptime(f"{d} {tm}", "%Y-%m-%d %H:%M")
                except ValueError:
                    continue
                if event_dt - timedelta(minutes=lead) <= now < event_dt:
                    exists = conn.execute("""SELECT 1 FROM reminder_log
                        WHERE user_id=? AND event_type=? AND event_id=? AND reminder_minutes=?""",
                        (self.user_id, kind, event_id, lead)).fetchone()
                    if not exists:
                        conn.execute("""INSERT OR IGNORE INTO reminder_log
                            (user_id,event_type,event_id,reminder_minutes) VALUES(?,?,?,?)""",
                            (self.user_id, kind, event_id, lead))
                        pending.append((kind, title, event_dt))
        for kind, title, dt in pending:
            label = "Jadwal belajar" if kind == "study" else "Deadline tugas"
            def show_reminder(k=label, t=title, d=dt):
                self.play_notification_sound()
                messagebox.showinfo("Pengingat Studify",
                    f"{k}: {t}\nWaktu: {d.strftime('%d-%m-%Y %H:%M')}", modal=False)
            self.root.after(100, show_reminder)
        self.root.after(15000, self.check_reminders)


if __name__ == "__main__":
    setup_db()
    root = tk.Tk()
    app = StudyPlanner(root)
    root.mainloop()
