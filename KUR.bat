@echo off
setlocal
cd /d "%~dp0"
echo Canli Altyazi kurulumu - Python 3.11 veya 3.12, 64 bit gerekir.
where py >nul 2>nul
if errorlevel 1 goto usepython
py -3.11 -m venv .venv
if not errorlevel 1 goto install
py -3.12 -m venv .venv
if not errorlevel 1 goto install
:usepython
python -c "import sys,struct; assert sys.version_info[:2] in [(3,11),(3,12)] and struct.calcsize('P')==8"
if errorlevel 1 goto fail
python -m venv .venv
if errorlevel 1 goto fail
:install
".venv\Scripts\python.exe" -c "import struct; assert struct.calcsize('P')==8"
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install "torch>=2.6,<3" --index-url https://download.pytorch.org/whl/cpu
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo Kurulum tamamlandi. BASLAT.bat dosyasini ac.
pause
exit /b 0
:fail
echo Kurulum basarisiz. Python 3.11/3.12 64 bit ve internet baglantisini kontrol et.
pause
exit /b 1
