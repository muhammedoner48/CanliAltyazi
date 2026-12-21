"""Windows GPU desteği, yerel ASR ve İngilizce-Türkçe çeviri."""
import logging
import os
import re
import sys
import tempfile
from pathlib import Path

MODEL_ID = "Helsinki-NLP/opus-mt-tc-big-en-tr"
NLLB_ID = "facebook/nllb-200-distilled-600M"
_DLL_HANDLES = []
_CONFIGURED = False

COMMAND = re.compile(
    r"`[^`\n]+`|\b\w+\s*(?:<=|>=|==|!=|<|>)\s*-?\d+(?:\.\d+)?\b"
    r"|(?<=return )(?:true|false|null)\b"
    r"|\b(?:pip (?:install|uninstall)|npm install) (?!and\b|or\b|to\b|in\b|on\b|the\b|for\b|with\b|is\b)"
    r"[@\w][\w./-]*\b|\bpython3? [\w./-]+\.py\b"
    r"|\b(?:git (?:status|commit|push|pull|clone|checkout|add|diff|merge|init|log|fetch|rebase)"
    r"|npm (?:install|start|run|test)|pip (?:install|uninstall)|docker (?:run|build|pull))\b",
    re.IGNORECASE,
)
COMMAND_MARKER = re.compile(r"\bCMD[0-9]+\b", re.IGNORECASE)
TERM_MARKER = re.compile(r"\b(CMD[0-9]+)\b(?:['’](y?[ıiuüae]|n?[ıiuü]n|[dt][ae]n?|l[ae]r)\b)?", re.I)


def inflect_term(term, suffix):
    """Adapt common case suffixes attached to a placeholder for a Turkish common noun."""
    vowels = re.findall("[aeıioöuü]", term)
    if not vowels or not re.fullmatch("[a-zçğıöşü ]+", term):
        return term + "'" + suffix
    last = vowels[-1]
    high = dict(zip("aeıioöuü", "ıiıiuüuü"))[last]
    low = "a" if last in "aıou" else "e"
    if suffix.startswith("l"):
        return term + "l" + low + "r"
    if suffix[0] in "dt":
        return term + ("t" if term[-1] in "fstkçşhp" else "d") + low + suffix[2:]
    genitive = suffix.endswith("n")
    join = ("n" if genitive else "y") if term[-1] in "aeıioöuü" else ""
    if term.endswith("k") and len(re.findall("[aeıioöuü]", term.split()[-1])) > 1 and term[-2] in "aeıioöuü":
        term = term[:-1] + "ğ"
    return term + join + (low if suffix[-1] in "ae" else high) + ("n" if genitive else "")


def parse_terms(value):
    hints, glossary = [], {}
    for item in value.split(","):
        source, _, target = item.partition("=")
        source, target = source.strip(), target.strip()
        if source:
            hints.append(source)
            if target:
                glossary[source.casefold()] = target
    return ", ".join(hints), glossary


def configure_cuda():
    global _CONFIGURED
    if os.name != "nt" or _CONFIGURED:
        return
    _CONFIGURED = True
    paths = os.environ.get("PATH", "").split(os.pathsep)
    cuda_path = os.environ.get("CUDA_PATH")
    if cuda_path:
        paths.append(str(Path(cuda_path) / "bin"))
    # NVIDIA pip paketlerinin Windows DLL klasörleri; kullanıcı PATH düzenlemez.
    for base in sys.path:
        nvidia = Path(base) / "nvidia"
        if nvidia.is_dir():
            paths.extend(str(p.parent) for p in nvidia.rglob("*.dll"))
    added = []
    for path in dict.fromkeys(paths):
        if not path:
            continue
        folder = Path(path.strip('"'))
        try:
            if folder.is_dir() and any(folder.glob("*.dll")):
                if (folder / "cublas64_12.dll").is_file() or (folder / "cudnn64_9.dll").is_file() or (folder / "cudart64_12.dll").is_file() or "nvidia" in folder.parts:
                    _DLL_HANDLES.append(os.add_dll_directory(str(folder)))
                    added.append(str(folder))
        except OSError:
            pass
    os.environ["PATH"] = os.pathsep.join(added + [os.environ.get("PATH", "")])


def gpu_available():
    import ctypes
    configure_cuda()
    try:
        if os.name == "nt":
            for dll in ("cublas64_12.dll", "cudnn64_9.dll"):
                _DLL_HANDLES.append(ctypes.WinDLL(dll))
        import ctranslate2
        if ctranslate2.get_cuda_device_count() < 1:
            return False, "CUDA aygıtı bulunamadı; NVIDIA sürücüsünü kontrol et."
        return True, "CUDA hazır"
    except Exception as exc:
        logging.warning("GPU kontrolü: %s", exc)
        return False, f"CUDA kullanılamıyor: {exc}"


def whisper_source(size):
    """Eksiksiz yerel kopya varsa başlangıçta ağ isteğini atla."""
    from faster_whisper.utils import download_model
    from huggingface_hub.errors import LocalEntryNotFoundError

    if Path(size).is_dir():
        return size
    try:
        folder = Path(download_model(size, local_files_only=True))
    except LocalEntryNotFoundError:
        return size
    required = ("config.json", "model.bin", "tokenizer.json")
    if all((folder / name).is_file() for name in required) and any(
        path.is_file() for path in folder.glob("vocabulary.*")
    ):
        return str(folder)
    return size


def opus_source():
    from huggingface_hub import snapshot_download
    from huggingface_hub.errors import LocalEntryNotFoundError

    try:
        folder = Path(snapshot_download(MODEL_ID, local_files_only=True))
    except LocalEntryNotFoundError:
        return MODEL_ID
    required = ("config.json", "source.spm", "target.spm", "vocab.json")
    weights = ("model.safetensors", "pytorch_model.bin")
    if all((folder / name).is_file() for name in required) and any(
        (folder / name).is_file() for name in weights
    ):
        return str(folder)
    return MODEL_ID


def model_cache():
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "CanliAltyazi" / "models"


def load_int8_translator(source, cache_name, threads, notify, *, local_only=False):
    import ctranslate2

    cache = model_cache()
    model = cache / cache_name
    if not local_only and not (model / "model.bin").is_file():
        from ctranslate2.converters import TransformersConverter

        notify("status", "İlk kullanım için 8 bit çeviri modeli hazırlanıyor...")
        cache.mkdir(parents=True, exist_ok=True)
        # Dönüşüm bitmeden diğer uygulama örnekleri bu modeli görmesin.
        with tempfile.TemporaryDirectory(dir=cache) as temp:
            output = Path(temp) / "model"
            TransformersConverter(source).convert(str(output), quantization="int8")
            try:
                output.rename(model)
            except OSError:
                # Eşzamanlı başka bir dönüşüm tamamlandıysa onun sonucunu kullan.
                if not (model / "model.bin").is_file():
                    raise
    return ctranslate2.Translator(str(model), device="cpu", compute_type="int8",
                                  intra_threads=threads)


class Models:
    automatic = False

    def __init__(self, size, mode, notify, translation="OPUS", technical=False, hotwords=""):
        configure_cuda()
        import torch

        self.notify = notify
        self.size = size
        self.device = "cpu"
        self.threads = max(1, min(4, (os.cpu_count() or 4) // 2))
        torch.set_num_threads(self.threads)
        self.torch = torch
        self.technical = technical
        self.hotwords, self.glossary = parse_terms(hotwords)
        self.translation = "OPUS"
        self.gpu_reason = "CPU seçildi"
        if size is not None:
            self.load_whisper(mode)

        self.load_translation(translation)
        self.report_engine()

    def load_translation(self, translation):
        self.automatic = translation == "Otomatik"
        if translation == "NLLB" or (self.automatic and
                                     (model_cache() / "nllb-600m-int8/model.bin").is_file()):
            try:
                self.load_nllb(local_only=self.automatic)
                self.translation = "NLLB"
                return
            except Exception:
                logging.exception("NLLB yükleme; OPUS'a dönülüyor")
                self.notify("status", "NLLB yüklenemedi. OPUS modeline dönülüyor...")
        self.load_opus()

    def load_whisper(self, mode):
        from faster_whisper import WhisperModel

        self.whisper_class = WhisperModel
        self.notify("status", "İngilizce konuşma modeli hazırlanıyor...")
        self.whisper_path = whisper_source(self.size)
        available, self.gpu_reason = gpu_available() if mode == "auto" else (False, "CPU seçildi")
        if available:
            try:
                self.whisper = self.whisper_class(self.whisper_path, device="cuda", compute_type="int8_float32")
                self.device = "cuda"
            except Exception as exc:
                logging.exception("GPU model yükleme")
                self.gpu_reason = f"GPU başlatılamadı: {exc}"
                self.whisper = self.cpu_whisper()
        else:
            self.whisper = self.cpu_whisper()

    def report_engine(self):
        if self.size is None:
            self.notify("engine", f"İngilizce altyazı  ·  Çeviri: {self.translation} (CPU)")
            return
        device = "NVIDIA GPU" if self.device == "cuda" else "CPU"
        self.notify("engine", f"Konuşma: {device} | Çeviri: {self.translation} (CPU)")
        if self.device == "cpu":
            self.notify("gpu_info", self.gpu_reason[:180])
        else:
            self.notify("gpu_info", "NVIDIA hızlandırması etkin.")

    def load_opus(self):
        from transformers import MarianTokenizer

        self.notify("status", "OPUS çeviri modeli hazırlanıyor...")
        source = opus_source()
        self.tokenizer = MarianTokenizer.from_pretrained(source)
        try:
            self.translator = load_int8_translator(
                source, "opus-mt-tc-big-en-tr-int8", self.threads, self.notify
            )
            self.translation = "OPUS INT8"
        except Exception:
            logging.exception("OPUS INT8 yüklenemedi, standart OPUS kullanılıyor")
            self.load_standard_opus(source)

    def load_standard_opus(self, source):
        from transformers import MarianMTModel

        self.notify("status", "Standart OPUS modeli yükleniyor...")
        self.translator = MarianMTModel.from_pretrained(source).eval().to("cpu")
        self.translation = "OPUS"

    def load_nllb(self, *, local_only=False):
        from transformers import AutoTokenizer

        self.notify("status", "Yerel NLLB yükleniyor..." if local_only else
                    "NLLB hazırlanıyor (ilk seferde yaklaşık 2.5 GB model indirilir)...")
        self.translator = load_int8_translator(NLLB_ID, "nllb-600m-int8", self.threads,
                                               self.notify, local_only=local_only)
        self.tokenizer = AutoTokenizer.from_pretrained(NLLB_ID, src_lang="eng_Latn",
                                                       local_files_only=local_only)

    def cpu_whisper(self):
        return self.whisper_class(self.whisper_path, device="cpu", compute_type="int8", cpu_threads=self.threads)

    def prompt(self, prior=""):
        text = "Programming, source code, Bash, terminal, Git, array, variable, function, index, loop." if self.technical else ""
        return (text + " " + " ".join(prior.split()[-30:])).strip() or None

    def transcribe(self, samples, prior="", overlap=0.0):
        def run():
            segments, _ = self.whisper.transcribe(
                samples, language="en", task="transcribe",
                beam_size=3 if self.device == "cuda" else 1,
                condition_on_previous_text=False, initial_prompt=self.prompt(prior),
                hotwords=self.hotwords or None,
                word_timestamps=overlap > 0, vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 250},
            )
            if overlap > 0:
                words = []
                for s in segments:
                    if s.words:
                        words.extend(w.word for w in s.words if w.end > overlap + 0.04)
                    elif s.end > overlap:
                        words.append(s.text)
                return "".join(words).strip()
            return " ".join(s.text.strip() for s in segments).strip()

        return self.with_cpu_fallback(run)

    def with_cpu_fallback(self, run):
        try:
            return run()
        except Exception as exc:
            if self.device != "cuda":
                raise
            logging.exception("GPU çıkarım hatası")
            self.whisper = self.cpu_whisper()
            self.device = "cpu"
            self.gpu_reason = f"GPU çıkarımı başarısız: {exc}"
            self.report_engine()
            return run()

    def translate(self, text):
        if not self.automatic:
            return self.translate_with_terms(text)
        while True:
            try:
                result = self.translate_with_terms(text)
                if not result.strip() and text.strip():
                    raise ValueError("Model boş çeviri döndürdü.")
                return result
            except Exception:
                if self.translation not in ("NLLB", "OPUS INT8"):
                    raise
                logging.exception("%s çeviri hatası, yedek modele geçiliyor", self.translation)
                if self.translation == "NLLB":
                    self.load_opus()
                else:
                    self.load_standard_opus(opus_source())
                self.report_engine()

    def translate_with_terms(self, text):
        glossary = self.glossary
        if not (self.technical or glossary) or COMMAND_MARKER.search(text):
            return self._translate(text)

        # OPUS bazen "git status" gibi komutları da Türkçeye çeviriyor.
        commands = {}
        terms = set()

        def protect(match):
            marker = f"CMD{len(commands)}"
            value = match.group()
            if value.casefold() in glossary:
                commands[marker] = glossary[value.casefold()]
                terms.add(marker)
            elif re.match(r"^(?:git|npm|pip|docker) \w+$", value, re.I):
                commands[marker] = value.lower()
            else:
                commands[marker] = value
            return marker

        patterns = []
        if glossary:
            alternatives = "|".join(re.escape(k) for k in sorted(glossary, key=len, reverse=True))
            patterns.append(rf"(?<!\w)(?:{alternatives})(?!\w)")
        if self.technical:
            patterns.append(COMMAND.pattern)
        masked = re.sub("|".join(patterns), protect, text, flags=re.I)
        if not commands:
            return self._translate(text)
        translated = self._translate(masked)
        translated = re.sub(r"\bCMD +(?=\d+\b)", "CMD", translated, flags=re.I)
        markers = [m.upper() for m in COMMAND_MARKER.findall(translated)]
        if sorted(markers) != sorted(commands):
            return self._translate(text)
        def restore(match):
            key = match[1].upper()
            value = commands[key]
            if key not in terms:
                return value + match[0][len(key):]
            if match[2]:
                value = inflect_term(value, match[2].lower())
            if match.start() == 0 and value.islower():
                value = ("İ" if value[0] == "i" else value[0].upper()) + value[1:]
            return value

        return TERM_MARKER.sub(restore, translated)

    def prefers_revision(self, source, original, revision):
        """Compare both Turkish readings under the same English context."""
        inputs = self.tokenizer(source)
        if len(inputs.input_ids) > 240:
            return False
        if self.translation == "OPUS":
            batch = self.tokenizer([source, source], text_target=[original, revision],
                                   return_tensors="pt", padding=True)
            labels = batch.labels
            with self.torch.inference_mode():
                logits = self.translator(**batch).logits.log_softmax(-1)
                values = logits.gather(-1, labels.unsqueeze(-1)).squeeze(-1)
                mask = labels.ne(self.tokenizer.pad_token_id)
                before, after = ((values * mask).sum(1) / mask.sum(1)).tolist()
        else:
            tokens = self.tokenizer.convert_ids_to_tokens
            targets = []
            for text in (original, revision):
                if self.translation == "NLLB":
                    target = ["tur_Latn", *tokens(self.tokenizer.encode(text, add_special_tokens=False)), "</s>"]
                else:
                    target = tokens(self.tokenizer(text_target=text).input_ids)
                targets.append(target)
            scores = self.translator.score_batch([tokens(inputs.input_ids)] * 2, targets)
            before, after = (sum(s.log_probs) / len(s.log_probs) for s in scores)
        # Small differences are often just a stylistic paraphrase.
        return after > before + 0.02

    def _translate(self, text):
        if self.translation in ("OPUS INT8", "NLLB"):
            if self.translation == "NLLB":
                ids = self.tokenizer.encode(text)
                prefix = [["tur_Latn"]]
            else:
                ids = self.tokenizer.encode(text, truncation=True, max_length=256)
                prefix = None
            source = self.tokenizer.convert_ids_to_tokens(ids)
            result = self.translator.translate_batch([source], target_prefix=prefix,
                                                     beam_size=3, max_decoding_length=128)
            target = result[0].hypotheses[0]
            if prefix:
                target = target[1:]
            return self.tokenizer.decode(self.tokenizer.convert_tokens_to_ids(target),
                                         skip_special_tokens=True).strip()
        inputs = self.tokenizer(text, return_tensors="pt", truncation=True, max_length=256)
        with self.torch.inference_mode():
            output = self.translator.generate(**inputs, num_beams=3, max_new_tokens=128)
        return self.tokenizer.decode(output[0], skip_special_tokens=True).strip()


if __name__ == "__main__":
    ok, reason = gpu_available()
    print(reason)
    raise SystemExit(0 if ok else 1)
