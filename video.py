"""Video bağlantısından zaman kodlu İngilizce ve Türkçe altyazı hazırla."""
import asyncio
import html
import json
import logging
import re
import tempfile
import threading
from bisect import bisect_right
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from context import unfinished, stitch
from models import COMMAND, Models


@dataclass(frozen=True)
class Cue:
    start: int  # milisaniye
    end: int
    source: str
    text: str = ""
    original: str = ""


@dataclass
class Video:
    url: str
    title: str
    duration: int
    cues: list[Cue]
    review_status: str = ""

    def at(self, position):
        index = bisect_right(self.cues, position, key=lambda cue: cue.start) - 1
        if index >= 0 and position < self.cues[index].end:
            return self.cues[index]
        return None

    def srt(self):
        return "".join(
            f"{n}\n{timestamp(c.start)} --> {timestamp(c.end)}\n{c.text}\n\n"
            for n, c in enumerate(self.cues, 1)
        )

    def save(self, path):
        with tempfile.TemporaryDirectory(dir=path.parent) as folder:
            output = Path(folder) / "subtitles.srt"
            output.write_text(self.srt(), encoding="utf-8-sig")
            output.replace(path)


def timestamp(ms):
    seconds, millis = divmod(int(ms), 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02},{millis:03}"


def parse_time(value):
    clock, fraction = re.split("[.,]", value)
    seconds = 0
    for part in clock.split(":"):
        seconds = seconds * 60 + int(part)
    return seconds * 1000 + int(fraction.ljust(3, "0"))


def parse_track(data, ext):
    if ext == "json3":
        for event in json.loads(data)["events"]:
            if not event.get("segs") or not event.get("dDurationMs"):
                continue
            start = event["tStartMs"]
            text = "".join(s.get("utf8", "") for s in event["segs"])
            yield Cue(start, start + event["dDurationMs"], text)
    else:
        for block in re.split(r"\n\s*\n", data.replace("\r", "")):
            match = re.search(r"^([\d:]+[.,]\d{1,3})\s+-->\s+([\d:]+[.,]\d{1,3}).*\n", block, re.M)
            if match:
                yield Cue(parse_time(match[1]), parse_time(match[2]), block[match.end():])


CAPTION_TAG = re.compile(
    r"</?(?:b|i|u|ruby|rt|font|v|lang|c)(?:\.[\w.-]+)?(?:\s+[^>]*)?>"
    r"|<(?:\d+:)?\d{2}:\d{2}\.\d{3}>", re.I
)


def sentences(cues):
    """Kısa satırları cümle bitene kadar birleştir, uzun durakları koru."""
    result = []
    for cue in cues:
        text = " ".join(html.unescape(CAPTION_TAG.sub("", cue.source)).split())
        if not text or cue.end <= cue.start or cue.start < 0:
            continue
        start = cue.start
        if result:
            prev = result[-1]
            if start < prev.start:
                continue
            if start < prev.end:
                # Bazı altyazı parçaları önceki satırı da tekrar içerir.
                if text.startswith(prev.source + " "):
                    text = text[len(prev.source):].strip()
                elif text == prev.source:
                    text = ""
                else:
                    text = stitch(prev.source, text, max_overlap=20)
                if not text:
                    result[-1] = Cue(prev.start, max(prev.end, cue.end), prev.source)
                    continue
            # Cümleyi tek bir edat veya olumsuzluk sözcüğünde bölme.
            continuing = unfinished(prev.source) or prev.source.endswith((",", ":")) or (
                text[0].islower() and text.endswith((".", "?", "!")))
            max_time, max_chars = (14000, 210) if continuing else (7500, 115)
            if (start - prev.end <= 650 and cue.end - prev.start <= max_time
                    and len(prev.source) + len(text) <= max_chars
                    and not re.search(r'[.!?]["”\x27]?$', prev.source)):
                result[-1] = Cue(prev.start, max(prev.end, cue.end), prev.source + " " + text)
                continue
            if start < prev.end:
                if start == prev.start:
                    result[-1] = Cue(start, max(prev.end, cue.end), prev.source + " " + text)
                    continue
                result[-1] = Cue(prev.start, start, prev.source)
        result.append(Cue(start, cue.end, text))
    return result


def english_track(client, info, check):
    for kind in ("subtitles", "automatic_captions"):
        tracks = info.get(kind) or {}
        for lang in sorted(tracks, key=lambda key: (key != "en-orig", key != "en")):
            if lang != "en" and not lang.startswith("en-"):
                continue
            for ext in ("json3", "vtt", "srt"):
                track = next((t for t in tracks[lang] if t.get("ext") == ext), None)
                if not track or track.get("protocol") == "m3u8_native":
                    continue
                check()
                try:
                    raw = track.get("data")
                    if not raw:
                        with client.urlopen(track["url"]) as response:
                            raw = response.read(16_000_001).decode("utf-8-sig")
                    if len(raw) > 16_000_000 or raw.startswith("#EXTM3U"):
                        continue
                    cues = sentences(parse_track(raw, ext))
                    if cues:
                        return cues
                except Exception as exc:
                    logging.warning("Altyazı okunamadı (%s, %s): %s", lang, ext, type(exc).__name__)
    return []


def recognize(engine, path, notify, stopped):
    def run():
        segments, info = engine.whisper.transcribe(
            str(path), language="en", task="transcribe", beam_size=5,
            initial_prompt=engine.prompt(), hotwords=engine.hotwords or None,
            word_timestamps=True, vad_filter=True, condition_on_previous_text=True,
        )
        cues = []
        for part in segments:
            if stopped.is_set():
                return [], 0
            notify("status", f"Konuşma tanınıyor  ·  {part.end:.0f} / {info.duration:.0f} sn")
            cues.append(Cue(round(part.start * 1000), round(part.end * 1000), part.text))
        return sentences(cues), round(info.duration * 1000)

    return engine.with_cpu_fallback(run)


class Cancelled(Exception):
    pass


def needs_context(cue):
    """Prioritize fragments, ambiguous references and suspicious translations."""
    source = cue.source.strip()
    return (not source.endswith((".", "?", "!")) or unfinished(source)
            or source.casefold() == cue.text.casefold()
            or len(cue.text) < 0.55 * len(source)
            or bool(re.search(r"^(?:-\s*)?(it|this|that|they|he|she|these|those)\b", source, re.I))
            or re.findall(r"\d+", source) != re.findall(r"\d+", cue.text))


def review_line(engine, cues, index, check):
    cue = cues[index]
    # Do not rewrite commands or a user-specified translation.
    if COMMAND.search(cue.source) or any(k in cue.source.casefold() for k in engine.glossary):
        return cue
    left = index
    right = index + 1
    if index and cue.start - cues[index-1].end <= 1800:
        left -= 1
    if right < len(cues) and cues[right].start - cue.end <= 1800:
        right += 1
    group = cues[left:right]
    if len(group) < 2 or any(re.search(r"\[\s*\d+\s*\]", c.source) for c in group):
        return cue

    def join(lines):
        return lines[0] + "".join(f" [{n}] {line}" for n, line in enumerate(lines[1:], 1))

    source = join([c.source for c in group])
    if len(source) > 300:
        return cue
    translated = engine.translate(source)
    check()
    markers = re.findall(r"\[\s*(\d+)\s*\]", translated)
    if markers != [str(n) for n in range(1, len(group))]:
        return cue
    lines = [s.strip() for s in re.split(r"\[\s*\d+\s*\]", translated)]
    new = lines[index-left]
    if not all(lines) or new.casefold() == cue.text.casefold():
        return cue
    if not 0.5 <= len(new) / len(cue.text) <= 1.8:
        return cue
    if any(new == c.text for c in group if c is not cue):
        return cue
    # A shorter revision must not drop sound cues present in both inputs.
    if new.count("(") < min(cue.source.count("("), cue.text.count("(")):
        return cue
    numbers = re.findall(r"\d+", new)
    if numbers != re.findall(r"\d+", cue.text) and not (numbers and numbers == re.findall(r"\d+", cue.source)):
        return cue
    if cue.text.endswith("?") != new.endswith("?"):
        return cue
    if re.search(r"\b(no|not|never|without|cannot)\b|n['’]t\b", cue.source, re.I):
        return cue
    revision = join(lines)
    lines[index-left] = cue.text
    if engine.prefers_revision(source, join(lines), revision):
        return replace(cue, text=new, original=cue.text)
    return cue


def review_translations(engine, cues, notify, check, *, selective=False):
    if len(cues) < 2:
        return cues, "Komşu satır bulunamadı. İlk çeviri korundu."
    reviewed = list(cues)
    indices = [i for i, cue in enumerate(cues) if not selective or needs_context(cue)]
    for step, i in enumerate(indices, 1):
        check()
        notify("status", f"Yerel ikinci kontrol  ·  {step} / {len(indices)}")
        try:
            reviewed[i] = review_line(engine, cues, i, check)
        except Cancelled:
            raise
        except Exception:
            logging.exception("İkinci çeviri kontrolü tamamlanamadı")
            return cues, "Kontrol tamamlanamadı. İlk çeviri korundu."
    count = sum(bool(c.original) for c in reviewed)
    return reviewed, f"İkinci kontrol  ·  {len(indices)} satır seçildi  ·  {count} değişiklik"


def prepare(url, size, mode, translation, technical, hotwords, notify, stopped, review=False):
    import yt_dlp

    def check():
        if stopped.is_set():
            raise Cancelled

    def progress(event):
        check()
        total = event.get("total_bytes") or event.get("total_bytes_estimate")
        if total and event["status"] == "downloading":
            percent = min(100, int(100 * event.get("downloaded_bytes", 0) / total))
            notify("status", f"Ses indiriliyor  ·  %{percent}")

    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("Geçerli bir HTTP veya HTTPS video bağlantısı gir.")
    check()
    notify("status", "Video ve İngilizce altyazılar aranıyor…")
    with tempfile.TemporaryDirectory() as folder:
        options = {
            "quiet": True, "noprogress": True, "noplaylist": True, "playlist_items": "1",
            "format": "bestaudio/best", "ignore_no_formats_error": True,
            "outtmpl": str(Path(folder) / "audio.%(ext)s"), "progress_hooks": [progress],
            "js_runtimes": {"node": {}, "deno": {}}, "socket_timeout": 15, "retries": 2,
        }
        with yt_dlp.YoutubeDL(options) as client:
            info = client.extract_info(url, download=False)
            check()
            if not info or "entries" in info or info.get("is_live") or info.get("live_status") == "is_upcoming":
                raise ValueError("Yayın veya oynatma listesi yerine tek bir kayıtlı video seç.")
            title = info.get("title") or "Video"
            duration = round((info.get("duration") or 0) * 1000)
            notify("video_title", title)
            cues = english_track(client, info, check)
            if not cues:
                check()
                if not info.get("url"):
                    raise ValueError("Bu videonun İngilizce altyazısına veya sesine erişilemedi.")
                notify("status", "İngilizce altyazı bulunamadı. Ses indiriliyor…")
                client.process_info(info)
                path = Path(client.prepare_filename(info))
                if not path.is_file():
                    raise ValueError("Video sesi indirilemedi.")
        check()
        engine = Models(None if cues else size, mode, notify, translation, technical, hotwords)
        check()
        if not cues:
            cues, audio_duration = recognize(engine, path, notify, stopped)
            duration = max(duration, audio_duration)
        check()
    if not cues:
        raise ValueError("Videoda İngilizce konuşma algılanamadı.")
    translated = []
    for index, cue in enumerate(cues, 1):
        check()
        notify("status", f"Türkçeye çevriliyor  ·  {index} / {len(cues)}")
        text = engine.translate(cue.source)
        if text:
            translated.append(Cue(cue.start, cue.end, cue.source, text))
    check()
    if not translated:
        raise ValueError("Videodan çeviri üretilemedi.")
    status = ""
    if review:
        translated, status = review_translations(engine, translated, notify, check,
                                                 selective=translation == "Otomatik")
        check()
    duration = max(translated[-1].end, duration)
    return Video(url, title, duration, translated, status)


class VideoWorker(threading.Thread):
    def __init__(self, events, url, size, mode, translation, technical, hotwords, review=False):
        super().__init__(daemon=True)
        self.events = events
        self.settings = url, size, mode, translation, technical, hotwords
        self.review = review
        self.stop_event = threading.Event()

    def notify(self, kind, message):
        self.events.put((kind, message))

    def run(self):
        try:
            result = prepare(*self.settings, self.notify, self.stop_event, self.review)
            self.notify("video_ready", result)
        except Cancelled:
            pass
        except Exception as exc:
            if not self.stop_event.is_set():
                logging.exception("Video hazırlanamadı")
                self.notify("error", str(exc))
        finally:
            self.notify("done", None)


def media_position(timeline, playing, rate, now):
    seconds = timeline.position.total_seconds()
    if playing:
        seconds += max(0, (now - timeline.last_updated_time).total_seconds()) * rate
    return max(0, round(seconds * 1000))


class MediaClock(threading.Thread):
    """Yalnızca hazırlanan videonun Windows medya oturumunu izle."""

    def __init__(self, title):
        super().__init__(daemon=True)
        self.title = title.casefold().strip()
        self.stop_event = threading.Event()
        self.state = (None, False, 1.0)
        self.failed = False

    def run(self):
        try:
            asyncio.run(self.watch())
        except Exception:
            logging.exception("Windows medya oturumuna erişilemedi")
            self.failed = True

    async def watch(self):
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as Manager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
        )

        manager = await Manager.request_async()
        while not self.stop_event.is_set():
            state = (None, False, 1.0)
            for session in manager.get_sessions():
                try:
                    meta = await session.try_get_media_properties_async()
                    if not meta or meta.title.casefold().strip() != self.title:
                        continue
                    info = session.get_playback_info()
                    timeline = session.get_timeline_properties()
                    if not info or not timeline or timeline.end_time.total_seconds() <= 0:
                        continue
                    playing = info.playback_status == Status.PLAYING
                    rate = info.playback_rate or 1.0
                    position = media_position(timeline, playing, rate, datetime.now(timezone.utc))
                    state = (position, playing, rate)
                    if playing:
                        break
                except OSError:
                    # Tarayıcı sekmesi sorgu sırasında kapatılmış olabilir.
                    continue
            self.state = state
            await asyncio.sleep(0.15 if state[0] is not None else 1)
