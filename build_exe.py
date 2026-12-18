"""Build a Windows folder with its own Python, Tcl/Tk and installed dependencies."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
APP = DIST / "CanliAltyazi"


def build():
    if os.name != "nt" or sys.prefix == sys.base_prefix:
        raise SystemExit("Windows üzerinde proje sanal ortamını kullanın.")
    base = Path(sys.base_prefix)
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    DIST.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DIST) as temp:
        staging = Path(temp) / "CanliAltyazi"
        runtime = staging / "_runtime"
        runtime.mkdir(parents=True)
        subprocess.run([str(compiler), "/nologo", "/target:winexe", "/platform:x64",
                        "/codepage:65001", "/reference:System.Windows.Forms.dll",
                        f"/out:{staging / 'CanliAltyazi.exe'}", str(ROOT / "launcher.cs")], check=True)
        for name in ("python.exe", "LICENSE.txt"):
            shutil.copy2(base / name, runtime)
        for dll in base.glob("*.dll"):
            shutil.copy2(dll, runtime)
        for name in ("Lib", "DLLs", "tcl"):
            shutil.copytree(base / name, runtime / name,
                            ignore=shutil.ignore_patterns("site-packages", "__pycache__", "*.pyc"))
        print("Python paketleri kopyalanıyor…", flush=True)
        packages = Path(sys.prefix) / "Lib/site-packages"
        shutil.copytree(packages, runtime / "Lib/site-packages",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.whl"))
        paths = runtime / f"python{sys.version_info.major}{sys.version_info.minor}._pth"
        paths.write_text(".\nLib\nDLLs\nLib/site-packages\n", encoding="ascii")
        for name in ("main", "models", "video", "audio", "subtitles", "context"):
            shutil.copy2(ROOT / f"{name}.py", runtime)
        subprocess.run([str(runtime / "python.exe"), "-B", "-c",
                        "import main, audio, torch, faster_whisper, yt_dlp, winrt.windows.media.control"],
                       cwd=runtime, check=True)
        destination = APP
        number = 2
        while destination.exists():
            destination = DIST / f"CanliAltyazi-{number}"
            number += 1
        staging.rename(destination)
    print(destination / "CanliAltyazi.exe")


if __name__ == "__main__":
    build()
