@echo off
title IGCSE Buddy - DIAGNOSE
cd /d "%~dp0"
call .venv\Scripts\activate.bat 2>nul
pip install -r requirements.txt -q
python scripts\diagnose_build.py
echo.
python scripts\check_status.py
echo.
pause
