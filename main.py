"""Canlı Altyazı — Windows için İngilizce → Türkçe masaüstü uygulaması."""
import logging
import queue
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox


class LiveWorker(threading.Thread):
    def __init__(self, events, model, mode, duration, threshold, translation, technical):
        super().__init__(daemon=True)
        self.events = events
        self.settings = (model, mode, duration, threshold, translation, technical)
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
            engine = Models(model, mode, self.notify, translation, technical)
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


class Overlay:
    def __init__(self, root):
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.attributes("-alpha", 0.93)
        self.window.configure(bg="#101820")
        self.width = min(1050, root.winfo_screenwidth() - 100)
        x = (root.winfo_screenwidth() - self.width) // 2
        y = max(0, root.winfo_screenheight() - 240)
        self.window.geometry(f"{self.width}x132+{x}+{y}")
        self.label = tk.Label(
            self.window, text="", bg="#101820", fg="#ffffff",
            font=("Segoe UI", 22, "bold"), wraplength=self.width - 40,
            justify="center", padx=16, pady=8,
        )
        self.label.pack(fill="both", expand=True)
        for widget in (self.window, self.label):
            widget.bind("<ButtonPress-1>", self.begin_drag)
            widget.bind("<B1-Motion>", self.drag)

    def begin_drag(self, event):
        self.offset = (event.x_root - self.window.winfo_x(), event.y_root - self.window.winfo_y())

    def drag(self, event):
        self.window.geometry(f"+{event.x_root - self.offset[0]}+{event.y_root - self.offset[1]}")

    def show(self, text, size):
        self.label.configure(text=text, font=("Segoe UI", size, "bold"))
        self.window.update_idletasks()
        height = max(100, min(240, self.label.winfo_reqheight() + 12))
        self.window.geometry(f"{self.width}x{height}")
        self.window.deiconify()
        self.window.lift()

    def hide(self):
        self.window.withdraw()


class App:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.worker = None
        self.last_subtitle = 0
        root.title("Canlı Altyazı v0.2 | İngilizce → Türkçe")
        root.geometry("690x685")
        root.minsize(590, 645)
        root.configure(bg="#13212e")
        root.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background="#13212e")
        style.configure("TLabel", background="#13212e", foreground="#e8f0f6", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 11, "bold"), padding=8)
        panel = ttk.Frame(root, padding=22)
        panel.pack(fill="both", expand=True)
        tk.Label(panel, text="CANLI ALTYAZI", bg="#13212e", fg="#50dfc1",
                 font=("Segoe UI", 23, "bold")).pack(anchor="w")
        ttk.Label(panel, text="İngilizce videolar • Türkçe altyazı • Yerel yapay zekâ").pack(anchor="w", pady=(2, 18))

        settings = ttk.Frame(panel)
        settings.pack(fill="x")
        settings.columnconfigure(1, weight=1)
        self.model = tk.StringVar(value="base.en")
        self.mode = tk.StringVar(value="Otomatik")
        self.duration = tk.StringVar(value="2.5")
        self.translation = tk.StringVar(value="OPUS")
        self.technical = tk.StringVar(value="Yazılım")
        self.sensitivity = tk.StringVar(value="Normal")
        self.font_size = tk.IntVar(value=22)
        self.controls = []
        for row, title, var, vals in (
            (0, "Konuşma modeli", self.model, ["tiny.en", "base.en", "small.en"]),
            (1, "İşlem aygıtı", self.mode, ["Otomatik", "CPU"]),
            (2, "Ses bloğu (saniye)", self.duration, ["2", "2.5", "3", "4", "5"]),
            (3, "Ses hassasiyeti", self.sensitivity, ["Normal", "Yüksek"]),
            (4, "Çeviri modeli", self.translation, ["OPUS", "NLLB"]),
            (5, "Konuşma konusu", self.technical, ["Yazılım", "Genel"]),
        ):
            ttk.Label(settings, text=title).grid(row=row, column=0, sticky="w", pady=5, padx=(0, 12))
            combo = ttk.Combobox(settings, textvariable=var, values=vals, state="readonly")
            combo.grid(row=row, column=1, sticky="ew", pady=5)
            self.controls.append(combo)
        ttk.Label(settings, text="Altyazı boyutu").grid(row=6, column=0, sticky="w", pady=5)
        ttk.Spinbox(settings, from_=16, to=30, textvariable=self.font_size,
                    state="readonly", width=8).grid(row=6, column=1, sticky="w")
        buttons = ttk.Frame(panel)
        buttons.pack(fill="x", pady=(16, 12))
        self.start_btn = ttk.Button(buttons, text="▶ Başlat", command=self.start)
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.stop_btn = ttk.Button(buttons, text="■ Durdur", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", fill="x", expand=True, padx=(5, 0))

        self.status = tk.StringVar(value="Hazır. Video oynatmadan önce Başlat'a bas.")
        self.engine = tk.StringVar(value="Modeller henüz yüklenmedi.")
        self.gpu_info = tk.StringVar(value="")
        self.source_text = tk.StringVar(value="Son algılanan İngilizce: —")
        self.status_label = ttk.Label(panel, textvariable=self.status, wraplength=550)
        self.status_label.pack(anchor="w", fill="x", pady=(4, 7))
        ttk.Label(panel, textvariable=self.engine, wraplength=610).pack(anchor="w")
        ttk.Label(panel, textvariable=self.gpu_info, wraplength=610).pack(anchor="w", pady=(2, 4))
        ttk.Label(panel, textvariable=self.source_text, wraplength=610).pack(anchor="w", pady=(4, 0))
        ttk.Label(panel, text="Altyazıyı fareyle sürükleyebilirsin. Varsayılan ses çıkışı dinlenir.",
                  wraplength=550).pack(anchor="w", pady=(10, 0))
        self.overlay = Overlay(root)
        root.after(100, self.poll)

    def start(self):
        if self.worker and self.worker.is_alive():
            return
        self.status.set("Modeller yükleniyor. İlk açılış biraz sürebilir...")
        self.engine.set("Hazırlanıyor...")
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        for control in self.controls:
            control.config(state="disabled")
        self.worker = LiveWorker(
            self.events, self.model.get(), "auto" if self.mode.get() == "Otomatik" else "cpu",
            float(self.duration.get()), 0.0015 if self.sensitivity.get() == "Yüksek" else 0.003,
            self.translation.get(), self.technical.get() == "Yazılım",
        )
        self.worker.start()

    def stop(self):
        if self.worker:
            self.worker.stop_event.set()
        self.overlay.hide()
        self.status.set("Durduruluyor...")
        self.stop_btn.config(state="disabled")

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                stopped = self.worker and self.worker.stop_event.is_set()
                if kind == "subtitle" and not stopped:
                    text, source, latency, processing = value
                    self.source_text.set("Algılanan İngilizce: " + source)
                    self.overlay.show(text, self.font_size.get())
                    self.last_subtitle = time.monotonic()
                    self.status.set(f"Blok başından: {latency:.1f} sn | Son sesten: {processing:.1f} sn")
                elif kind == "status" and not stopped:
                    self.status.set(value)
                elif kind == "engine":
                    self.engine.set(value)
                elif kind == "gpu_info":
                    self.gpu_info.set(value)
                elif kind == "error":
                    self.status.set("Hata oluştu. Ayrıntılar hata.log dosyasında.")
                    messagebox.showerror("Canlı Altyazı", value, parent=self.root)
                elif kind == "done":
                    self.overlay.hide()
                    self.start_btn.config(state="normal")
                    self.stop_btn.config(state="disabled")
                    for control in self.controls:
                        control.config(state="readonly")
                    if not self.status.get().startswith("Hata"):
                        self.status.set("Durduruldu. Yeniden başlatabilirsin.")
        except queue.Empty:
            pass
        if self.last_subtitle and time.monotonic() - self.last_subtitle > 8:
            self.overlay.hide()
            self.last_subtitle = 0
        self.root.after(100, self.poll)

    def close(self):
        if self.worker:
            self.worker.stop_event.set()
        self.root.destroy()


if __name__ == "__main__":
    logging.basicConfig(filename=Path(__file__).with_name("hata.log"), level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
    root = tk.Tk()
    App(root)
    root.mainloop()
