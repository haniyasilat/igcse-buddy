@echo off
title IGCSE Buddy - DEDUPE PDFs (apply)
color 0C
cd /d "%~dp0"

echo.
echo ============================================
echo   DEDUPE PDFs - APPLY (moves files)
echo ============================================
echo.
echo Duplicates will be MOVED to:
echo   data\pdfs\_duplicates_removed\
echo.
echo Run DEDUPE_PDFS.bat first to preview what will happen.
echo.
set /p CONFIRM=Type YES to continue: 
if /I not "%CONFIRM%"=="YES" (
    echo Cancelled.
    pause
    exit /b 0
)

if not exist .venv\Scripts\python.exe (
    echo Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 goto END
)

call .venv\Scripts\activate.bat
pip install -r requirements.txt -q

echo.
python scripts\dedupe_pdfs.py --apply
if errorlevel 1 goto END

echo.
echo Done. Re-run BUILD_INDEX.bat to refresh the search index.
echo.

:END
pause
