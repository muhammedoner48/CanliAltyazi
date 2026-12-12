"""Windows GPU desteği, yerel ASR ve İngilizce-Türkçe çeviri."""
import logging
import os
import sys
from pathlib import Path

MODEL_ID = "Helsinki-NLP/opus-mt-tc-big-en-tr"
NLLB_ID = "facebook/nllb-200-distilled-600M"
_DLL_HANDLES = []
_CONFIGURED = False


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


class Models:
    def __init__(self, size, mode, notify, translation="OPUS", technical=False):
        configure_cuda()
        import torch
        from faster_whisper import WhisperModel
        from transformers import MarianMTModel, MarianTokenizer

        self.notify = notify
        self.size = size
        self.whisper_class = WhisperModel
        self.device = "cpu"
        self.threads = max(1, min(4, (os.cpu_count() or 4) // 2))
        torch.set_num_threads(self.threads)
        self.torch = torch
        self.technical = technical
        self.translation = "OPUS"
        self.gpu_reason = "CPU seçildi"
        notify("status", "İngilizce konuşma modeli hazırlanıyor...")
        available, self.gpu_reason = gpu_available() if mode == "auto" else (False, "CPU seçildi")
        if available:
            try:
                self.whisper = WhisperModel(size, device="cuda", compute_type="int8_float32")
                self.device = "cuda"
            except Exception as exc:
                logging.exception("GPU model yükleme")
                self.gpu_reason = f"GPU başlatılamadı: {exc}"
                self.whisper = self.cpu_whisper()
        else:
            self.whisper = self.cpu_whisper()

        if translation == "NLLB":
            try:
                self.load_nllb()
                self.translation = "NLLB"
            except Exception:
                logging.exception("NLLB yükleme; OPUS'a dönülüyor")
                notify("status", "NLLB yüklenemedi. OPUS modeline dönülüyor...")
        if self.translation == "OPUS":
            notify("status", "OPUS çeviri modeli hazırlanıyor...")
            self.tokenizer = MarianTokenizer.from_pretrained(MODEL_ID)
            self.translator = MarianMTModel.from_pretrained(MODEL_ID).eval().to("cpu")
        self.report_engine()

    def report_engine(self):
        device = "NVIDIA GPU" if self.device == "cuda" else "CPU"
        self.notify("engine", f"Konuşma: {device} | Çeviri: {self.translation} (CPU)")
        if self.device == "cpu":
            self.notify("gpu_info", self.gpu_reason[:180])
        else:
            self.notify("gpu_info", "NVIDIA hızlandırması etkin.")

    def load_nllb(self):
        import ctranslate2
        from transformers import AutoTokenizer
        from ctranslate2.converters import TransformersConverter
        import shutil
        cache = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "CanliAltyazi" / "models"
        cache.mkdir(parents=True, exist_ok=True)
        model = cache / "nllb-600m-int8"
        temp = cache / "nllb-600m-int8-temp"
        self.notify("status", "NLLB hazırlanıyor (ilk seferde yaklaşık 2.5 GB model indirilir)...")
        if not (model / "model.bin").is_file():
            if temp.exists():
                shutil.rmtree(temp)
            TransformersConverter(NLLB_ID).convert(str(temp), quantization="int8")
            if model.exists():
                shutil.rmtree(model)
            temp.rename(model)
        self.tokenizer = AutoTokenizer.from_pretrained(NLLB_ID, src_lang="eng_Latn")
        self.translator = ctranslate2.Translator(str(model), device="cpu", compute_type="int8",
                                                   intra_threads=self.threads)

    def cpu_whisper(self):
        return self.whisper_class(self.size, device="cpu", compute_type="int8", cpu_threads=self.threads)

    def transcribe(self, samples, prior="", overlap=0.0):
        def run():
            prompt = "Programming, source code, Bash, terminal, Git, array, variable, function, index, loop." if self.technical else ""
            if prior:
                prompt += " " + " ".join(prior.split()[-30:])
            segments, _ = self.whisper.transcribe(
                samples, language="en", task="transcribe",
                beam_size=3 if self.device == "cuda" else 1,
                condition_on_previous_text=False, initial_prompt=prompt.strip() or None,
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
        if self.translation == "NLLB":
            source = self.tokenizer.convert_ids_to_tokens(self.tokenizer.encode(text))
            result = self.translator.translate_batch([source], target_prefix=[["tur_Latn"]],
                                                     beam_size=3, max_decoding_length=128)
            target = result[0].hypotheses[0][1:]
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
