@echo off
title IGCSE Buddy - Web
color 0A
cd /d "%~dp0"

echo.
echo ============================================
echo   IGCSE Buddy - Modern Web UI
echo ============================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv .venv
)

call .venv\Scripts\activate.bat
pip install -r requirements.txt -q

for /d /r %%D in (__pycache__) do @if exist "%%D" rmdir /s /q "%%D" 2>nul

for %%P in (8080) do (
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R /C:":%%P .*LISTENING"') do (
        taskkill /PID %%a /F >nul 2>&1
    )
)

echo.
echo Open in your browser:  http://localhost:8080
echo Keep this window open while you study.
echo.

python -m uvicorn app.web_server:app --host 127.0.0.1 --port 8080

pause
