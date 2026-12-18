"""Build a self-extracting Windows EXE from the project's virtual environment."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"


def include(path):
    if "__pycache__" in path.parts or path.suffix in {".pyc", ".whl"}:
        return False
    if path.parts[0] == "pip" or path.parts[:2] == ("torch", "include"):
        return False
    if path.parts[0] == "nvidia" and path.suffix == ".dll":
        # CTranslate2 Whisper inference needs cuBLAS and the cuDNN dispatch DLL.
        return path.name in {"cublas64_12.dll", "cublasLt64_12.dll", "cudnn64_9.dll", "cudart64_12.dll"}
    return True


def add_tree(archive, source, target):
    for folder, dirs, files in os.walk(source):
        dirs[:] = [d for d in dirs if d not in {"__pycache__", "site-packages"}]
        for name in files:
            path = Path(folder) / name
            relative = path.relative_to(source)
            if include(relative):
                archive.write(path, target / relative)


def build():
    if os.name != "nt" or sys.prefix == sys.base_prefix:
        raise SystemExit("Windows üzerinde proje sanal ortamını kullanın.")
    base = Path(sys.base_prefix)
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    DIST.mkdir(exist_ok=True)
    output = DIST / "CanliAltyazi.exe"
    with tempfile.TemporaryDirectory(dir=DIST) as temp:
        exe = Path(temp) / output.name
        subprocess.run([str(compiler), "/nologo", "/target:winexe", "/platform:x64",
                        "/codepage:65001", "/reference:System.Windows.Forms.dll",
                        "/reference:System.IO.Compression.FileSystem.dll",
                        f"/out:{exe}", str(ROOT / "launcher.cs")], check=True)
        # Appending stores absolute ZIP offsets so .NET can read the EXE directly.
        with ZipFile(exe, "a", ZIP_DEFLATED, compresslevel=6) as archive:
            for path in [base / "python.exe", base / "LICENSE.txt", *base.glob("*.dll")]:
                archive.write(path, path.name)
            for name in ("Lib", "DLLs", "tcl"):
                add_tree(archive, base / name, Path(name))
            packages = Path("Lib/site-packages")
            add_tree(archive, Path(sys.prefix) / packages, packages)
            archive.writestr(f"python{sys.version_info.major}{sys.version_info.minor}._pth",
                             ".\nLib\nDLLs\nLib/site-packages\n")
            for name in ("main", "models", "video", "audio", "subtitles", "context", "dubbing"):
                archive.write(ROOT / f"{name}.py", f"{name}.py")
            print("Runtime bytes:", sum(entry.file_size for entry in archive.infolist()))
        try:
            exe.replace(output)
        except PermissionError:
            output = DIST / f"CanliAltyazi-{os.getpid()}.exe"
            exe.rename(output)
    print(output, output.stat().st_size)


if __name__ == "__main__":
    build()
