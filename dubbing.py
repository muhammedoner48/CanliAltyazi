"""Local Turkish narration for prepared videos only."""
import asyncio
import io
import ctypes
import logging
import tempfile
import time
import wave
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


async def synthesize(text, seconds, rate):
    from winrt.windows.media.speechsynthesis import SpeechSynthesizer
    from winrt.windows.storage.streams import DataReader

    voice = next((v for v in SpeechSynthesizer.all_voices if v.language.lower().startswith("tr-")), None)
    if voice is None:
        raise ValueError("Windows konuşma ayarlarından Türkçe bir ses yükle.")
    with SpeechSynthesizer() as speaker:
        speaker.voice = voice
        speed = min(1.35, max(0.7, rate))
        for attempt in range(2):
            speaker.options.speaking_rate = speed
            with await speaker.synthesize_text_to_stream_async(text) as stream:
                data = bytearray(stream.size)
                with DataReader(stream) as reader:
                    await reader.load_async(len(data))
                    reader.read_bytes(data)
            with wave.open(io.BytesIO(data)) as audio:
                duration = audio.getnframes() / audio.getframerate()
            if attempt or duration <= seconds or speed >= 1.35:
                return data
            speed = min(2.0, speed * duration / seconds * 1.05)


def load_voice():
    from huggingface_hub import hf_hub_download
    from piper_tts import PiperVoice

    def fetch(ext):
        return hf_hub_download("rhasspy/piper-voices",
                               "tr/tr_TR/dfki/medium/tr_TR-dfki-medium.onnx" + ext,
                               revision="f91ed70ea42ea6cd64ed84e69e1d005dade0b9d7")

    return PiperVoice.load(fetch(""), config_path=fetch(".json"))


class WavePlayer:
    """Use the Windows playback device's completion state, not subtitle end times."""
    def __init__(self):
        self.directory = tempfile.TemporaryDirectory()
        self.alias = f"speech{id(self)}"
        self.open = False

    def command(self, text):
        result = ctypes.create_unicode_buffer(128)
        error = ctypes.windll.winmm.mciSendStringW(text, result, len(result), None)
        if error:
            raise OSError(f"Windows ses oynatma hatası {error}")
        return result.value

    def stop(self):
        if self.open:
            self.command(f"close {self.alias}")
            self.open = False

    def play(self, data):
        path = Path(self.directory.name) / "speech.wav"
        path.write_bytes(data)
        self.command(f'open "{path}" type waveaudio alias {self.alias}')
        self.open = True
        self.command(f"play {self.alias}")

    def busy(self, paused):
        if not self.open:
            return False
        mode = self.command(f"status {self.alias} mode")
        if mode == "stopped":
            self.stop()
            return False
        if paused and mode == "playing":
            self.command(f"pause {self.alias}")
        elif not paused and mode == "paused":
            self.command(f"resume {self.alias}")
        return True

    def close(self):
        self.stop()
        self.directory.cleanup()


class Dubbing:
    def __init__(self, neural=True):
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.player = WavePlayer()
        self.pending = {}
        self.cursor = self.last = self.voice = None
        self.neural = neural
        self.label = "Piper hazırlanıyor…" if neural else "Windows sesi"

    def silence(self):
        self.player.stop()
        for future in self.pending.values():
            future.cancel()
        self.pending.clear()
        self.cursor = self.last = None

    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.player.close()

    def update(self, video, pos, playing, rate=1.0):
        if pos is None:
            if self.last and self.last[0] >= video.duration - 350:
                pos = video.duration
            else:
                self.player.busy(True)
                return False
        now = time.monotonic()
        if self.last:
            previous, stamp = self.last
            if pos < previous - 200 or pos - previous > 600 + (now - stamp) * 1000 * rate:
                self.silence()
        self.last = pos, now
        cues = video.cues
        if self.cursor is None:
            self.cursor = max(0, bisect_right(cues, pos, key=lambda c: c.start) - 1)
            if pos >= cues[self.cursor].end and pos < video.duration:
                self.cursor += 1
        at_end = pos >= video.duration or (not playing and pos >= video.duration - 200)
        paused = (not playing or rate <= 0) and not at_end
        busy = self.player.busy(paused)
        if paused:
            return False
        # The cursor advances only after a whole clip starts. A late synthesis
        # or an overlong line must never skip the next translation.
        for i in range(self.cursor, min(len(cues), self.cursor + 3)):
            if i not in self.pending:
                end = cues[i + 1].start if i + 1 < len(cues) else video.duration
                seconds = max(0.1, (end - cues[i].start) / (1000 * (rate or 1)))
                self.pending[i] = self.pool.submit(self.generate, cues[i].text, seconds, rate or 1)
        if busy:
            return True
        if self.cursor == len(cues):
            return False
        future = self.pending[self.cursor]
        if pos >= cues[self.cursor].start and future.done():
            self.player.play(future.result())
            del self.pending[self.cursor]
            self.cursor += 1
        return True

    def generate(self, text, seconds, rate):
        if self.neural:
            try:
                from piper_tts import SynthesisConfig
                if self.voice is None:
                    self.voice = load_voice()
                self.label = "Piper · Türkçe DFKI"
                speed = min(1.25, max(0.85, rate, len(text) / (seconds * 16)))
                output = io.BytesIO()
                with wave.open(output, "wb") as wav:
                    config = SynthesisConfig(length_scale=1 / speed, sentence_silence=0.16)
                    self.voice.synthesize_wav(text, wav, syn_config=config)
                return output.getvalue()
            except Exception:
                logging.exception("Piper kullanılamadı")
                self.neural = False
                self.label = "Piper açılamadı · Windows sesi kullanılıyor"
        return asyncio.run(synthesize(text, seconds, rate))
