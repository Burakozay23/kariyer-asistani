@echo off
chcp 65001 >nul
REM ============================================================
REM  Kariyer Analiz Asistani - TEK SEFERLIK KURULUM (Windows)
REM  1) Python kutuphanelerini kurar  2) Yerel modelleri indirir (Ollama)
REM  3) Ogrenci klasorunu olusturur
REM ============================================================
cd /d "%~dp0"
echo.
echo [1/3] Python kontrol ediliyor...
where python >nul 2>nul
if errorlevel 1 (
  echo   HATA: Python bulunamadi. https://www.python.org adresinden Python 3.12+ kurun
  echo   ve kurulumda "Add python.exe to PATH" kutusunu isaretleyin.
  pause & exit /b 1
)
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt
if errorlevel 1 ( echo   HATA: kutuphaneler kurulamadi. & pause & exit /b 1 )

echo.
echo [2/3] Yerel dil modeli (Ollama) kontrol ediliyor...
where ollama >nul 2>nul
if errorlevel 1 (
  echo   HATA: Ollama bulunamadi. https://ollama.com adresinden kurup bu dosyayi tekrar calistirin.
  pause & exit /b 1
)
echo   qwen3:8b indiriliyor (~5 GB, ilk seferde uzun surer)...
ollama pull qwen3:8b
echo   qwen3-embedding:0.6b indiriliyor (~0.6 GB)...
ollama pull qwen3-embedding:0.6b

echo.
echo [3/3] Ogrenci klasoru hazirlaniyor...
if not exist "veri\ogrenci\gercek" mkdir "veri\ogrenci\gercek"
echo.
echo Kurulum tamam. Uygulamayi baslatmak icin Kariyer_Asistani.bat dosyasina cift tiklayin.
pause
