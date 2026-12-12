@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Once KUR.bat dosyasini calistir.
    pause
    exit /b 1
)
echo NVIDIA GPU kutuphaneleri kuruluyor. Birkac GB disk alani gerekebilir.
".venv\Scripts\python.exe" -m pip install "nvidia-cublas-cu12>=12.4,<13" "nvidia-cudnn-cu12>=9.1,<10" "nvidia-cuda-runtime-cu12>=12.4,<13"
if errorlevel 1 goto fail
".venv\Scripts\python.exe" models.py
if errorlevel 1 goto fail
echo GPU kontrolu basarili. BASLAT.bat dosyasini ac.
pause
exit /b 0
:fail
echo GPU kurulumu veya kontrolu basarisiz. NVIDIA surucusunu kontrol et.
echo CPU modu ile uygulamayi kullanmaya devam edebilirsin.
pause
exit /b 1
