"""Windows WASAPI ses yakalama ve konuşma bloklarına ayırma."""
import math
import logging
import queue
import time
from collections import deque
from dataclasses import dataclass

import numpy as np
from scipy.signal import resample_poly


def put_latest(target, item):
    """Kuyruk dolunca eski işi at; canlı yayın gerisinde birikme olmasın."""
    while True:
        try:
            target.put_nowait(item)
            return
        except queue.Full:
            try:
                target.get_nowait()
            except queue.Empty:
                pass


def to_mono(data, channels):
    samples = np.frombuffer(data, dtype=np.int16)
    return samples.reshape(-1, channels).astype(np.float32).mean(axis=1) / 32768.0


def to_16k(samples, rate):
    divisor = math.gcd(rate, 16000)
    return resample_poly(samples, 16000 // divisor, rate // divisor).astype(np.float32)


@dataclass
class AudioChunk:
    samples: np.ndarray
    overlap: float
    hard_cut: bool

    def __len__(self):
        return len(self.samples)


class SpeechChunks:
    """Kısa sessizliklerde böl; sürekli konuşmada gecikmeyi sınırla."""
    def __init__(self, rate, max_seconds=2.5, threshold=0.003):
        self.rate = rate
        self.max_samples = int(rate * max_seconds)
        self.min_samples = int(rate * 0.9)
        self.pause_samples = int(rate * (0.48 if max_seconds >= 4 else 0.30))
        self.threshold = threshold
        self.before = deque(maxlen=4)  # yaklaşık 200 ms ön ses
        self.active = []
        self.total = self.quiet = self.voiced = 0
        self.tail = None
        self.overlap = 0.0

    def feed(self, samples):
        loud = float(np.sqrt(np.mean(samples ** 2))) >= self.threshold
        if not self.active:
            if not loud:
                self.tail = None
                self.before.append(samples)
                return None
            self.active = list(self.before)
            self.overlap = 0.0
            if self.tail is not None:
                self.active.insert(0, self.tail)
                self.overlap = len(self.tail) / self.rate
                self.tail = None
            self.total = sum(len(x) for x in self.active)
            self.before.clear()
        self.active.append(samples)
        self.total += len(samples)
        self.voiced += len(samples) if loud else 0
        self.quiet = 0 if loud else self.quiet + len(samples)
        if self.total >= self.min_samples and self.quiet >= self.pause_samples:
            return self.flush()
        if self.total >= self.max_samples + int(self.rate * self.overlap):
            return self.flush(hard_cut=True)
        return None

    def flush(self, hard_cut=False):
        result = None
        if self.active and self.voiced >= int(self.rate * 0.22):
            samples = np.concatenate(self.active)
            result = AudioChunk(samples, self.overlap, hard_cut)
            self.tail = samples[-int(self.rate * 0.4):].copy() if hard_cut else None
        else:
            self.tail = None
        self.overlap = 0.0
        self.active = []
        self.total = self.quiet = self.voiced = 0
        self.before.clear()
        return result


def capture(stop, output, notify, max_seconds, threshold):
    """Mikrofon değil, Windows'un varsayılan hoparlör/kulaklık sesini alır."""
    raw = queue.Queue(maxsize=80)
    pa = stream = None
    try:
        import pyaudiowpatch as pyaudio
        pa = pyaudio.PyAudio()
        device = pa.get_default_wasapi_loopback()
        rate = int(device["defaultSampleRate"])
        channels = int(device["maxInputChannels"])
        if channels < 1:
            raise RuntimeError("Varsayılan ses çıkışında loopback kanalı bulunamadı.")
        block = max(1, int(rate * 0.05))
        chunker = SpeechChunks(rate, max_seconds, threshold)

        def callback(data, frame_count, time_info, status):
            if data and not stop.is_set():
                put_latest(raw, data)
            return (None, pyaudio.paComplete if stop.is_set() else pyaudio.paContinue)

        stream = pa.open(
            format=pyaudio.paInt16, channels=channels, rate=rate,
            input=True, input_device_index=device["index"],
            frames_per_buffer=block, stream_callback=callback, start=False,
        )
        stream.start_stream()
        notify("status", f"Dinleniyor • {device['name']}")
        last_audio = time.monotonic()
        while not stop.is_set():
            try:
                data = raw.get(timeout=0.15)
            except queue.Empty:
                if time.monotonic() - last_audio > 0.65:
                    segment = chunker.flush()
                    if segment is not None:
                        put_latest(output, (AudioChunk(to_16k(segment.samples, rate), segment.overlap, segment.hard_cut), last_audio))
                if not stream.is_active() and not stop.is_set():
                    raise RuntimeError("Ses aygıtı durdu. Durdurup tekrar başlat.")
                continue
            last_audio = time.monotonic()
            samples = to_mono(data, channels)
            if not len(samples):
                continue
            chunk = chunker.feed(samples)
            if chunk is not None:
                put_latest(output, (AudioChunk(to_16k(chunk.samples, rate), chunk.overlap, chunk.hard_cut), last_audio))
    except Exception as exc:
        if not stop.is_set():
            logging.exception("Ses yakalama hatası")
            notify("error", f"Ses yakalama başarısız: {exc}")
            stop.set()
    finally:
        if stream is not None:
            try:
                if stream.is_active():
                    stream.stop_stream()
                stream.close()
            except Exception:
                pass
        if pa is not None:
            pa.terminate()
