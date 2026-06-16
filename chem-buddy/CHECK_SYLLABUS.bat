@echo off
title IGCSE Buddy - Syllabus topic check
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo Run BUILD_INDEX.bat first.
    pause
    exit /b 1
)
call .venv\Scripts\activate.bat
set /p TOPIC="Topic to check (e.g. Haber process): "
if "%TOPIC%"=="" (
    echo No topic entered.
    pause
    exit /b 1
)
python scripts\check_syllabus_topic.py "%TOPIC%"
echo.
pause
