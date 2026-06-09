@echo off
title IGCSE Buddy - STOP APP
echo Closing IGCSE Buddy / Streamlit...
taskkill /F /IM streamlit.exe >nul 2>&1
echo Done. Wait 5 seconds, then run BUILD_INDEX.bat
timeout /t 5 /nobreak
pause
