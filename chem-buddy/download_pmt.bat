@echo off
echo ========================================
echo   Download PMT CAIE IGCSE Chemistry notes
echo ========================================
cd /d "%~dp0"

if exist .venv\Scripts\activate.bat (
    call .venv\Scripts\activate.bat
) else (
    echo Run setup.bat first, or: pip install beautifulsoup4 requests
)

pip install beautifulsoup4 requests -q
python scripts\download_pmt_notes.py

echo.
echo Next: ingest.bat
pause
