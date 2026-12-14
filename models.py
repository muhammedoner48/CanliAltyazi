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
    r"\b(?:git (?:status|commit|push|pull|clone|checkout|add|diff|merge|init|log|fetch|rebase)"
    r"|npm (?:install|start|run|test)|pip (?:install|uninstall)|docker (?:run|build|pull))\b",
    re.IGNORECASE,
)
COMMAND_MARKER = re.compile(r"\bCMD[0-9]+\b", re.IGNORECASE)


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


def load_int8_translator(source, cache_name, threads, notify):
    import ctranslate2

    cache = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "CanliAltyazi" / "models"
    model = cache / cache_name
    if not (model / "model.bin").is_file():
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
        self.hotwords = hotwords
        self.translation = "OPUS"
        self.gpu_reason = "CPU seçildi"
        if size is not None:
            self.load_whisper(mode)

        if translation == "NLLB":
            try:
                self.load_nllb()
                self.translation = "NLLB"
            except Exception:
                logging.exception("NLLB yükleme; OPUS'a dönülüyor")
                notify("status", "NLLB yüklenemedi. OPUS modeline dönülüyor...")
        if self.translation == "OPUS":
            self.load_opus()
        self.report_engine()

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
            from transformers import MarianMTModel

            self.notify("status", "Standart OPUS modeli yükleniyor...")
            self.translator = MarianMTModel.from_pretrained(source).eval().to("cpu")
            self.translation = "OPUS"

    def load_nllb(self):
        from transformers import AutoTokenizer

        self.notify("status", "NLLB hazırlanıyor (ilk seferde yaklaşık 2.5 GB model indirilir)...")
        self.translator = load_int8_translator(NLLB_ID, "nllb-600m-int8", self.threads, self.notify)
        self.tokenizer = AutoTokenizer.from_pretrained(NLLB_ID, src_lang="eng_Latn")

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
        if not self.technical or not COMMAND.search(text) or COMMAND_MARKER.search(text):
            return self._translate(text)

        # OPUS bazen "git status" gibi komutları da Türkçeye çeviriyor.
        commands = {}

        def protect(match):
            marker = f"CMD{len(commands)}"
            commands[marker] = match.group().lower()
            return marker

        masked = COMMAND.sub(protect, text)
        translated = self._translate(masked)
        markers = [m.upper() for m in COMMAND_MARKER.findall(translated)]
        if sorted(markers) != sorted(commands):
            return self._translate(text)
        return COMMAND_MARKER.sub(lambda m: commands[m.group().upper()], translated)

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
