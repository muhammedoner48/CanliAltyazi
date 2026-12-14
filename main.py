"""Canlı Altyazı — Windows için İngilizce → Türkçe masaüstü uygulaması."""
import logging
import math
import queue
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser, messagebox, ttk

from subtitles import DEFAULTS, OPTIONS, Overlay, ReadingQueue, caption_font, caption_text, load_style, save_style


class LiveWorker(threading.Thread):
    def __init__(self, events, model, mode, duration, threshold, translation, technical, hotwords=""):
        super().__init__(daemon=True)
        self.events = events
        self.settings = (model, mode, duration, threshold, translation, technical)
        self.hotwords = hotwords
        self.stop_event = threading.Event()

    def notify(self, kind, message):
        self.events.put((kind, message))

    def run(self):
        capture_thread = None
        try:
            from audio import capture
            from models import Models
            from context import SentenceContext, stitch

            model, mode, duration, threshold, translation, technical = self.settings
            engine = Models(model, mode, self.notify, translation, technical, hotwords=self.hotwords)
            context = SentenceContext()
            previous = ""
            previous_end = None
            if self.stop_event.is_set():
                return
            chunks = queue.Queue(maxsize=2)
            capture_thread = threading.Thread(
                target=capture,
                args=(self.stop_event, chunks, self.notify, duration, threshold),
                daemon=True,
            )
            capture_thread.start()
            while not self.stop_event.is_set():
                try:
                    chunk, timestamp = chunks.get(timeout=0.2)
                except queue.Empty:
                    continue
                if time.monotonic() - timestamp > 5:
                    continue
                start = timestamp - len(chunk.samples) / 16000
                contiguous = previous_end is not None and -0.8 < start - previous_end < 1.2
                overlap = chunk.overlap if contiguous else 0.0
                english = engine.transcribe(chunk.samples, previous if contiguous else "", overlap)
                if overlap and english:
                    english = stitch(previous, english)
                if not english or self.stop_event.is_set():
                    continue
                previous, previous_end = english, timestamp
                source = context.update(english, chunk.hard_cut, start, timestamp)
                turkish = engine.translate(source)
                if turkish and not self.stop_event.is_set():
                    self.notify("subtitle", (turkish, source, time.monotonic() - start,
                                             time.monotonic() - timestamp))
        except Exception as exc:
            logging.exception("Çeviri motoru hatası")
            self.notify("error", f"{type(exc).__name__}: {exc}")
        finally:
            self.stop_event.set()
            if capture_thread:
                capture_thread.join(timeout=3)
            self.notify("done", None)


PANEL = "#121c2b"
BG = "#0b121e"
FIELD = "#182536"
BORDER = "#304155"
TEXT = "#f0f5fc"
MUTED = "#a5b6ca"
MINT = "#58e1bc"
SAMPLE = ("Bugün yeni bir şey öğrenelim.", "Let's learn something new today.")


def label(parent, text="", size=14, color=TEXT, bold=False, **kwargs):
    return tk.Label(parent, text=text, bg=parent["bg"], fg=color, bd=0, padx=0, pady=0,
                    font=("Segoe UI", -size, "bold" if bold else "normal"), **kwargs)


def button(parent, text, command, bg=FIELD, fg=TEXT):
    return tk.Button(parent, text=text, command=command, font=("Segoe UI", -14, "bold"),
                     bg=bg, fg=fg, activebackground=BORDER, activeforeground=TEXT,
                     relief="flat", bd=0, padx=14, pady=7, cursor="hand2")


def theme(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TCombobox", padding=(9, 7), arrowsize=14, arrowcolor=MUTED,
                    bordercolor=BORDER, lightcolor=FIELD, darkcolor=FIELD, background=FIELD)
    style.map("TCombobox", fieldbackground=[("readonly", FIELD)],
              foreground=[("disabled", "#77899f"), ("readonly", TEXT)],
              selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", TEXT)],
              bordercolor=[("focus", MINT), ("active", "#697e98")],
              background=[("active", BORDER), ("readonly", FIELD)])
    for option, value in (("background", FIELD), ("foreground", TEXT),
                          ("selectBackground", MINT), ("selectForeground", BG),
                          ("font", ("Segoe UI", -14))):
        root.option_add(f"*TCombobox*Listbox.{option}", value)


class Preview(tk.Canvas):
    """Küçük önizlemede arka planı ve metni ayrı güncelle."""

    def __init__(self, parent):
        super().__init__(parent, bg="#102337", highlightthickness=0, height=160)
        self.bind("<Configure>", self.resize)
        self.content = None

    def resize(self, event):
        self.delete("all")
        w, h = event.width, event.height
        # Üst üste çizilen iki dalga, koyu ve açık renklerde kontrastı gösterir.
        for i in range(32):
            t = i / 31
            points = []
            for j in range(81):
                x = j / 80
                y = .47 + .24 * math.sin(8 * x + 2.4 * t) + .12 * math.sin(13 * x - t) + .13 * t
                points.extend((w * x, h * y))
            color = f"#{22 + i:02x}{71 + i * 3:02x}{96 + i * 2:02x}"
            self.create_line(points, fill=color, smooth=True)
        if self.content:
            self.show(*self.content)

    def show(self, turkish, english, style):
        self.content = turkish, english, style
        self.delete("caption")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 80:
            return
        width = int(w * int(style["width"][:-1]) / 100)
        size = int(style["size"])
        item = self.create_text(w // 2, h // 2, text=caption_text(turkish, english, style),
                                font=caption_font(style, -size), fill=style["foreground"],
                                width=width - 24, justify="center", tags="caption")
        while self.bbox(item)[3] - self.bbox(item)[1] > h - 24 and size > 10:
            size -= 1
            self.itemconfigure(item, font=caption_font(style, -size))
        _, top, _, bottom = self.bbox(item)
        height = bottom - top + 14
        offset = max(0, (h - height) // 2 - 15)
        dy = {"Üst": -offset, "Orta": 0, "Alt": offset}[style["position"]]
        self.move(item, 0, dy)
        alpha = int(style["opacity"][:-1]) / 100
        rgb = zip(self.winfo_rgb(style["background"]), self.winfo_rgb(self["bg"]))
        fill = "#" + "".join(f"{int((a * alpha + b * (1 - alpha)) / 257):02x}" for a, b in rgb)
        box = self.create_rectangle((w-width)//2, top+dy-7, (w+width)//2, bottom+dy+7,
                                    fill=fill, outline="", tags="caption")
        self.tag_lower(box, item)


class App:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.worker = None
        self.reading = ReadingQueue()
        self.testing = False
        self.controls = []
        self.error = False
        self.style = load_style()
        self.options = {}
        self.colors = {}
        self.hotwords = tk.StringVar()
        root.title("Canlı Altyazı v0.2 | İngilizce → Türkçe")
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        theme(root)
        self.overlay = Overlay(root)

        body = tk.Frame(root, bg=BG, padx=26, pady=20)
        body.pack(fill="both", expand=True)
        self.header(body)
        self.footer(body)
        settings = tk.Frame(body, bg=BG)
        settings.pack(side="bottom", fill="x", pady=(14, 16))
        self.settings(settings)
        original = tk.Frame(body, bg=PANEL, padx=14, pady=10)
        original.pack(side="bottom", fill="x")
        label(original, "EN", 12, MINT, True).pack(side="left", padx=(0, 12))
        self.source = tk.Text(original, height=1, width=1, wrap="word", font=("Segoe UI", -14),
                              bg=PANEL, fg=MUTED, bd=0, highlightthickness=0, takefocus=False)
        self.source.pack(side="left", fill="x", expand=True)
        self.preview = Preview(body)
        self.preview.pack(fill="both", expand=True)
        self.render()
        self.refresh_colors()
        self.select_tab(0)
        root.update_idletasks()
        min_height = root.winfo_reqheight() - 76
        root.minsize(670, min_height)
        root.geometry(f"790x{min(root.winfo_reqheight(), root.winfo_screenheight() - 90)}")
        root.after(80, self.poll)

    def header(self, body):
        header = tk.Frame(body, bg=BG)
        header.pack(fill="x", pady=(0, 18))
        icon = tk.Canvas(header, width=44, height=44, bg=BG, highlightthickness=0)
        icon.pack(side="left", padx=(0, 12))
        icon.create_oval(0, 0, 43, 43, fill=MINT, outline="")
        for x, length in zip((10, 16, 22, 28, 34), (4, 9, 14, 8, 3)):
            icon.create_line(x, 22-length, x, 22+length, width=3, fill=BG, capstyle="round")
        title = tk.Frame(header, bg=BG)
        title.pack(side="left")
        label(title, "Canlı Altyazı", 23, bold=True).pack(anchor="w")
        label(title, "İngilizce   →   Türkçe", 14, MUTED).pack(anchor="w")
        self.action = button(header, "▶   Başlat", self.start, MINT, BG)
        self.action.config(width=12, pady=11, activebackground="#8deed3", activeforeground=BG)
        self.action.pack(side="right")
        self.indicator = label(header, "●  Hazır", 14, MINT, True)
        self.indicator.pack(side="right", padx=18)

    def footer(self, body):
        footer = tk.Frame(body, bg=BG)
        footer.pack(side="bottom", fill="x")
        tk.Frame(footer, bg=BORDER, height=1).pack(fill="x", pady=(0, 10))
        self.status = tk.StringVar(value="Ses kaynağı  ·  Varsayılan Windows çıkışı")
        self.engine = tk.StringVar()
        self.gpu_info = tk.StringVar()
        self.status_label = label(footer, textvariable=self.status, size=13, color=MUTED,
                                  wraplength=590, justify="left")
        self.status_label.pack(anchor="w")
        self.engine_label = label(footer, textvariable=self.engine, size=13, color=MINT)
        self.engine_label.pack(anchor="w", pady=(3, 0))
        self.gpu_label = label(footer, textvariable=self.gpu_info, size=13, color="#ffc888",
                               wraplength=590, justify="left")

    def settings(self, parent):
        bar = tk.Frame(parent, bg=BG)
        bar.pack(fill="x")
        self.test_button = button(bar, "Ekranda dene", self.toggle_test)
        self.test_button.pack(side="right", pady=(0, 5))
        self.latest_button = button(bar, "Canlıya dön", self.latest, MINT, BG)
        self.tabs = []
        for i, text in enumerate(("Çeviri ayarları", "Altyazı görünümü")):
            box = tk.Frame(bar, bg=BG)
            box.pack(side="left", padx=(0, 22))
            tab = button(box, text, lambda index=i: self.select_tab(index), BG)
            tab.configure(padx=2, pady=10)
            tab.pack()
            line = tk.Frame(box, height=3)
            line.pack(fill="x")
            self.tabs.append((tab, line))
        tk.Frame(parent, bg=BORDER, height=1).pack(fill="x")
        pages = tk.Frame(parent, bg=BG)
        pages.pack(fill="x")
        pages.columnconfigure(0, weight=1)
        self.pages = []
        for _ in self.tabs:
            page = tk.Frame(pages, bg=BG)
            page.grid(row=0, column=0, sticky="nsew")
            for col in range(3):
                page.columnconfigure(col, weight=1, uniform="fields")
            self.pages.append(page)
        self.translation_page(self.pages[0])
        self.appearance_page(self.pages[1])

    def select_tab(self, index):
        for i, (tab, line) in enumerate(self.tabs):
            tab.configure(fg=MINT if i == index else MUTED)
            line.configure(bg=MINT if i == index else BG)
        self.pages[index].tkraise()

    def field(self, parent, index, title):
        row, col = divmod(index, 3)
        frame = tk.Frame(parent, bg=BG)
        frame.grid(row=row, column=col, sticky="ew", pady=(12, 0),
                   padx=(8 if col else 0, 8 if col < 2 else 0))
        label(frame, title, 13, MUTED).pack(anchor="w", pady=(0, 5))
        return frame

    def combo(self, parent, index, title, variable, values):
        field = self.field(parent, index, title)
        combo = ttk.Combobox(field, textvariable=variable, values=values, state="readonly",
                             font=("Segoe UI", -15), width=8, cursor="hand2")
        combo.pack(fill="x")
        return combo

    def translation_page(self, parent):
        self.model = tk.StringVar(value="base.en")
        self.mode = tk.StringVar(value="Otomatik")
        self.duration = tk.StringVar(value="2.5")
        self.translation = tk.StringVar(value="OPUS")
        self.technical = tk.StringVar(value="Yazılım")
        self.sensitivity = tk.StringVar(value="Normal")
        for index, (title, variable, choices) in enumerate((
            ("Konuşma modeli", self.model, ("tiny.en", "base.en", "small.en")),
            ("Çeviri modeli", self.translation, ("OPUS", "NLLB")),
            ("İşlem aygıtı", self.mode, ("Otomatik", "CPU")),
            ("Konuşma konusu", self.technical, ("Yazılım", "Genel")),
            ("Ses bloğu (sn)", self.duration, ("2", "2.5", "3", "4", "5")),
            ("Ses hassasiyeti", self.sensitivity, ("Normal", "Yüksek")),
        )):
            self.controls.append(self.combo(parent, index, title, variable, choices))
        terms = tk.Frame(parent, bg=BG)
        terms.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        label(terms, "Terim ipuçları (isteğe bağlı)", 13, MUTED).pack(anchor="w", pady=(0, 5))
        box = tk.Frame(terms, bg=FIELD, highlightthickness=1, highlightbackground=BORDER)
        box.pack(fill="x")
        self.entry = tk.Entry(box, textvariable=self.hotwords, bg=FIELD, fg=TEXT, bd=0,
                              font=("Segoe UI", -15), insertbackground=MINT, disabledbackground=FIELD,
                              disabledforeground=MUTED, validate="key",
                              validatecommand=(parent.register(lambda s: len(s) <= 120), "%P"))
        self.entry.pack(fill="x", padx=10, pady=7)
        label(terms, "Sık geçen İngilizce isimleri virgülle ayır. Örneğin GitHub, Docker, PostgreSQL",
              13, MUTED).pack(anchor="w", pady=(8, 0))

    def appearance_page(self, parent):
        for i, key in enumerate(("font", "size", "speed", "foreground", "background",
                                 "opacity", "position", "width", "timeout")):
            if key in OPTIONS:
                variable = tk.StringVar(value=self.style[key])
                self.options[key] = variable
                combo = self.combo(parent, i, OPTIONS[key][0], variable, OPTIONS[key][1])
                combo.bind("<<ComboboxSelected>>", self.update_style)
            else:
                field = self.field(parent, i, "Yazı rengi" if key == "foreground" else "Arka plan")
                picker = button(field, "", lambda k=key: self.choose_color(k))
                picker.pack(fill="x")
                self.colors[key] = picker
        row = tk.Frame(parent, bg=BG)
        row.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        for key, text in (("bold", "Kalın yazı"), ("bilingual", "İngilizceyi de göster")):
            variable = tk.BooleanVar(value=self.style[key])
            self.options[key] = variable
            tk.Checkbutton(row, text=text, variable=variable, command=self.update_style,
                           font=("Segoe UI", -14), bg=BG, fg=TEXT, selectcolor=FIELD,
                           activebackground=BG, activeforeground=MINT, cursor="hand2",
                           bd=0).pack(side="left", padx=(0, 18))
        button(row, "Sıfırla", self.reset_style, BG, MUTED).pack(side="right")

    def choose_color(self, key):
        color = colorchooser.askcolor(self.style[key], parent=self.root, title="Renk seç")[1]
        if color:
            self.style[key] = color
            self.update_style()

    def refresh_colors(self):
        for key, picker in self.colors.items():
            color = self.style[key]
            r, g, b = self.root.winfo_rgb(color)
            contrast = BG if .299*r + .587*g + .114*b > 33000 else "#ffffff"
            picker.configure(bg=color, fg=contrast, text=color.upper())

    def reset_style(self):
        self.style = DEFAULTS.copy()
        for key, variable in self.options.items():
            variable.set(self.style[key])
        self.overlay.manual = None
        self.update_style()

    def update_style(self, event=None):
        self.style.update({key: var.get() for key, var in self.options.items()})
        self.refresh_colors()
        self.render()

    def toggle_test(self):
        self.testing = not self.testing
        self.test_button.config(text="Örneği kapat" if self.testing else "Ekranda dene")
        self.render()

    def render(self):
        if self.reading.current:
            text, source, latency, processing = self.reading.current
            self.status.set(f"Blok başından {latency:.1f} sn    ·    Son sesten {processing:.1f} sn")
        elif self.worker and not self.testing:
            text, source = "Konuşma bekleniyor…", "—"
        else:
            text, source = SAMPLE
        self.source.configure(state="normal", height=2 if len(source) > 75 else 1)
        self.source.delete("1.0", "end")
        self.source.insert("1.0", source)
        self.source.configure(state="disabled")
        self.preview.show(text, source, self.style)
        if self.testing or self.reading.current:
            self.overlay.show(text, source, self.style)
        else:
            self.overlay.hide()

    def start(self):
        if self.worker:
            return
        if self.testing:
            self.toggle_test()
        self.error = False
        self.status.set("Modeller yükleniyor…")
        self.indicator.config(text="●  Hazırlanıyor", fg="#ffc888")
        self.engine.set("")
        self.gpu_label.pack_forget()
        self.action.config(text="■   Durdur", command=self.stop, bg="#ff9f9f", activebackground="#ffbebe")
        self.test_button.pack_forget()
        for control in [*self.controls, self.entry]:
            control.config(state="disabled")
        self.worker = LiveWorker(
            self.events, self.model.get(), "auto" if self.mode.get() == "Otomatik" else "cpu",
            float(self.duration.get()), 0.0015 if self.sensitivity.get() == "Yüksek" else 0.003,
            self.translation.get(), self.technical.get() == "Yazılım", self.hotwords.get().strip(),
        )
        self.render()
        self.worker.start()

    def stop(self):
        if self.worker:
            self.worker.stop_event.set()
        self.reading = ReadingQueue()
        self.overlay.hide()
        self.latest_button.pack_forget()
        self.indicator.config(text="●  Durduruluyor", fg=MUTED)
        self.action.config(state="disabled")
        self.status.set("İşlemin tamamlanması bekleniyor…")

    def finish(self):
        self.worker = None
        self.reading = ReadingQueue()
        self.latest_button.pack_forget()
        self.test_button.pack(side="right", pady=(0, 5))
        self.action.config(text="▶   Başlat", command=self.start, bg=MINT,
                           activebackground="#8deed3", state="normal")
        for control in self.controls:
            control.config(state="readonly")
        self.entry.config(state="normal")
        self.indicator.config(text="●  Hata" if self.error else "●  Hazır",
                              fg="#ff9f9f" if self.error else MINT)
        if not self.error:
            self.status.set("Durduruldu. Yeniden başlatabilirsin.")
        self.engine.set("")
        self.gpu_label.pack_forget()
        self.render()

    def latest(self):
        if self.reading.advance(time.monotonic(), self.style, latest=True):
            self.render()
        self.latest_button.pack_forget()

    def poll(self):
        while not self.events.empty():
            kind, value = self.events.get_nowait()
            stopped = self.worker and self.worker.stop_event.is_set()
            if kind == "done":
                self.finish()
            elif kind == "error":
                self.error = True
                self.status.set("Hata oluştu. Ayrıntılar hata.log dosyasında.")
                messagebox.showerror("Canlı Altyazı", value, parent=self.root)
            elif stopped:
                continue
            elif kind == "subtitle":
                self.reading.enqueue(value, time.monotonic())
            elif kind == "status":
                self.status.set(value)
                if value.startswith("Dinleniyor"):
                    self.indicator.config(text="●  Dinleniyor", fg=MINT)
            elif kind == "engine":
                self.engine.set(value)
            elif kind == "gpu_info" and self.mode.get() == "Otomatik" and "NVIDIA GPU" not in self.engine.get():
                self.gpu_info.set(value)
                self.gpu_label.pack(anchor="w")
        if self.reading.advance(time.monotonic(), self.style):
            self.render()
        waiting = len(self.reading.pending)
        if waiting:
            self.latest_button.config(text=f"Canlıya dön  ({waiting})")
            if not self.latest_button.winfo_manager():
                self.latest_button.pack(side="right")
        elif self.latest_button.winfo_manager():
            self.latest_button.pack_forget()
        self.root.after(80, self.poll)

    def close(self):
        if self.worker:
            self.worker.stop_event.set()
        try:
            save_style(self.style)
        except OSError:
            logging.exception("Altyazı ayarları kaydedilemedi")
        self.root.destroy()


if __name__ == "__main__":
    logging.basicConfig(filename=Path(__file__).with_name("hata.log"), level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
    root = tk.Tk()
    App(root)
    root.mainloop()
