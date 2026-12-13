@echo off
chcp 65001 >nul
REM Kariyer Analiz Asistani - yerel arayuz. Cift tiklayin; tarayicida http://localhost:8501 acilir.
REM Ilk kez calistiriyorsaniz once Kurulum.bat dosyasini calistirin.
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 ( echo Python bulunamadi. Once Kurulum.bat dosyasini calistirin. & pause & exit /b 1 )
python -c "import streamlit, lightgbm, pdfplumber, docx" >nul 2>nul
if errorlevel 1 ( echo Gerekli kutuphaneler eksik. Once Kurulum.bat dosyasini calistirin. & pause & exit /b 1 )
if not exist "veri\ogrenci\gercek" mkdir "veri\ogrenci\gercek"
start "" http://localhost:8501
python -m streamlit run arayuz.py
