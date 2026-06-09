@echo off
title IGCSE Buddy - DEDUPE PDFs (preview)
color 0E
cd /d "%~dp0"

echo.
echo ============================================
echo   DEDUPE PDFs - PREVIEW (dry run)
echo ============================================
echo.
echo This scans data\pdfs\ for duplicate files.
echo Nothing is moved in this step.
echo.
echo To actually move duplicates, double-click:
echo   DEDUPE_PDFS_APPLY.bat
echo.
pause

if not exist .venv\Scripts\python.exe (
    echo Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 goto END
)

call .venv\Scripts\activate.bat
pip install -r requirements.txt -q

echo.
python scripts\dedupe_pdfs.py
if errorlevel 1 goto END

echo.
echo Preview done. To move duplicates, run DEDUPE_PDFS_APPLY.bat
echo.

:END
pause
