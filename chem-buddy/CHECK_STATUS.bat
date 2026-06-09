@echo off
title IGCSE Buddy - Status Check
cd /d "%~dp0"
call .venv\Scripts\activate.bat 2>nul
python scripts\check_status.py
echo.
pause
