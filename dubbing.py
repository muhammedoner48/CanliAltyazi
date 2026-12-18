"""Local Turkish narration for prepared videos only."""
import asyncio
import io
import tempfile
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
        speed = min(2.0, max(0.7, rate))
        for attempt in range(2):
            speaker.options.speaking_rate = speed
            with await speaker.synthesize_text_to_stream_async(text) as stream:
                data = bytearray(stream.size)
                with DataReader(stream) as reader:
                    await reader.load_async(len(data))
                    reader.read_bytes(data)
            with wave.open(io.BytesIO(data)) as audio:
                duration = audio.getnframes() / audio.getframerate()
            if attempt or duration <= seconds or speed >= 2:
                return data
            speed = min(2.0, speed * duration / seconds * 1.05)


class Dubbing:
    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pending = {}
        self.active = self.last = self.directory = None

    def silence(self):
        if self.active is not None:
            import winsound
            winsound.PlaySound(None, 0)
        self.active = self.last = None

    def close(self):
        self.silence()
        self.pool.shutdown(wait=False, cancel_futures=True)
        if self.directory:
            self.directory.cleanup()

    def update(self, video, pos, playing, rate=1.0):
        if pos is None or not playing or rate <= 0:
            self.silence()
            return
        cues = video.cues
        index = bisect_right(cues, pos, key=lambda cue: cue.start) - 1
        if self.last is not None and (pos < self.last - 150 or pos - self.last > 700 * max(1, rate)):
            self.silence()
        self.last = pos
        # Prepare only the current line and the next two, even for long videos.
        keys = [(i, rate) for i in range(max(0, index), min(len(cues), index + 3))]
        for key in list(self.pending):
            if key not in keys:
                self.pending.pop(key).cancel()
        for key in keys:
            if key not in self.pending:
                i = key[0]
                end = cues[i + 1].start if i + 1 < len(cues) else video.duration
                seconds = max(0.1, (end - cues[i].start) / (1000 * rate))
                self.pending[key] = self.pool.submit(self.generate, cues[i].text, seconds, rate)
        current = (index, rate)
        if index < 0 or current == self.active:
            return
        if self.active is not None:
            self.silence()
        if self.pending[current].done():
            data = self.pending[current].result()
            offset = max(0, pos - cues[index].start) / (1000 * rate)
            self.play(data, offset if offset > 0.3 else 0)
            self.active = current

    @staticmethod
    def generate(text, seconds, rate):
        return asyncio.run(synthesize(text, seconds, rate))

    def play(self, data, offset):
        import winsound
        if self.directory is None:
            self.directory = tempfile.TemporaryDirectory()
        path = Path(self.directory.name) / "speech.wav"
        with wave.open(io.BytesIO(data)) as source:
            start = round(source.getframerate() * offset)
            if start >= source.getnframes():
                return
            source.setpos(start)
            with wave.open(str(path), "wb") as output:
                output.setparams(source.getparams())
                output.writeframes(source.readframes(source.getnframes()))
        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
