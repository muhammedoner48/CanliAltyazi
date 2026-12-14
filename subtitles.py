"""Altyazı görünümü, ekranda kalma süresi ve sürüklenebilir pencere."""
import json
import os
import re
import tempfile
import tkinter as tk
from collections import deque
from pathlib import Path


OPTIONS = {
    "font": ("Yazı tipi", ("Segoe UI", "Arial", "Calibri", "Verdana", "Georgia", "Consolas")),
    "size": ("Boyut (pt)", tuple(map(str, range(14, 41)))),
    "speed": ("Okuma hızı", ("Yavaş", "Normal", "Hızlı")),
    "opacity": ("Pencere opaklığı", ("50%", "60%", "70%", "80%", "90%", "93%", "100%")),
    "position": ("Konum", ("Üst", "Orta", "Alt")),
    "width": ("Ekran genişliği", ("45%", "55%", "65%", "75%", "85%", "95%")),
    "timeout": ("Sessizlikte gizle (sn)", ("3", "5", "8", "10", "15", "30")),
}
DEFAULTS = {
    "font": "Segoe UI", "size": "22", "speed": "Normal",
    "foreground": "#ffffff", "background": "#101820", "opacity": "93%",
    "position": "Alt", "width": "65%", "timeout": "8",
    "bold": True, "bilingual": False,
}
SETTINGS = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "CanliAltyazi" / "appearance.json"


def load_style(path=SETTINGS):
    style = DEFAULTS.copy()
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return style
    if isinstance(saved, dict):
        for key, default in DEFAULTS.items():
            value = saved.get(key)
            if key in OPTIONS:
                valid = value in OPTIONS[key][1]
            elif isinstance(default, bool):
                valid = isinstance(value, bool)
            else:
                valid = isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value)
            if valid:
                style[key] = value
    return style


def save_style(style, path=SETTINGS):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as directory:
        temp = Path(directory) / path.name
        temp.write_text(json.dumps(style, ensure_ascii=False), encoding="utf-8")
        temp.replace(path)


class ReadingQueue:
    """Her çeviriyi metin uzunluğuna göre ekranda tut."""

    def __init__(self):
        self.pending = deque()
        self.current = None
        self.since = 0

    def enqueue(self, subtitle, now):
        # Bekleyen parçanın tümü yeni çeviride tamamlandıysa tek seferde göster.
        if self.pending:
            previous, _ = self.pending[-1]
            source = previous[1]
            if not source.endswith((".", "!", "?")) and subtitle[1].startswith(source + " "):
                self.pending.pop()
        self.pending.append((subtitle, now))

    def advance(self, now, style, latest=False):
        if self.current:
            rate = {"Yavaş": 13, "Normal": 17, "Hızlı": 23}[style["speed"]]
            minimum = max(1.2, len(caption_text(*self.current[:2], style)) / rate)
            elapsed = now - self.since
            if not latest and elapsed < minimum:
                return False
            if not self.pending and elapsed >= int(style["timeout"]):
                self.current = None
                return True
        if not self.pending:
            return False
        subtitle, received = self.pending.pop() if latest else self.pending.popleft()
        text, source, latency, processing = subtitle
        delay = now - received
        self.current = text, source, latency + delay, processing + delay
        if latest:
            self.pending.clear()
        self.since = now
        return True


def caption_text(turkish, english, style):
    return f"{turkish}\n{english}" if style["bilingual"] else turkish


def caption_font(style, size):
    return style["font"], size, "bold" if style["bold"] else "normal"


class Overlay:
    def __init__(self, root):
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.label = tk.Label(self.window, justify="center", padx=18, pady=12, cursor="fleur")
        self.label.pack(fill="both", expand=True)
        self.label.bind("<ButtonPress-1>", self.begin_drag)
        self.label.bind("<B1-Motion>", self.drag)
        self.manual = None
        self.position = None

    def begin_drag(self, event):
        self.offset = event.x_root - self.window.winfo_x(), event.y_root - self.window.winfo_y()

    def drag(self, event):
        self.manual = event.x_root - self.offset[0], event.y_root - self.offset[1]
        self.place(*self.manual)

    def place(self, x, y):
        x = max(0, min(x, self.window.winfo_screenwidth() - self.width))
        y = max(0, min(y, self.window.winfo_screenheight() - self.height))
        self.window.geometry(f"{self.width}x{self.height}+{x}+{y}")

    def show(self, turkish, english, style):
        screen_w = self.window.winfo_screenwidth()
        screen_h = self.window.winfo_screenheight()
        self.width = screen_w * int(style["width"][:-1]) // 100
        self.window.attributes("-alpha", int(style["opacity"][:-1]) / 100)
        size = int(style["size"])
        self.label.configure(text=caption_text(turkish, english, style), wraplength=self.width - 40,
                             fg=style["foreground"], bg=style["background"], font=caption_font(style, size))
        # Çok uzun çift dilli metinlerde alt satırların ekran dışında kalmasını önle.
        while self.label.winfo_reqheight() > screen_h - 80 and size > 10:
            size -= 1
            self.label.configure(font=caption_font(style, size))
        self.height = self.label.winfo_reqheight()
        if self.position != style["position"]:
            self.position = style["position"]
            self.manual = None
        space = screen_h - self.height
        margin = screen_h // 10
        y = {"Üst": margin, "Orta": space // 2, "Alt": space - margin}[self.position]
        self.place(*(self.manual or ((screen_w - self.width) // 2, y)))
        self.window.deiconify()
        self.window.lift()

    def hide(self):
        self.window.withdraw()
