@echo off
title IGCSE Buddy - BUILD INDEX
color 0B
cd /d "%~dp0"

set HF_HUB_DISABLE_SYMLINKS_WARNING=1
set ANONYMIZED_TELEMETRY=False

echo.
echo ============================================
echo   BUILD INDEX
echo ============================================
echo.
echo 1. CLOSE the website first (Ctrl+C in START_WEB window)
echo 2. "skip" for PDFs = GOOD (already downloaded)
echo 3. Optional first: DEDUPE_PDFS.bat then DOWNLOAD_PAST_PAPERS.bat
echo 4. Step 2 takes 5-20 minutes - DO NOT CLOSE this window
echo.
echo Press any key when website is CLOSED...
pause >nul

echo.
echo Stopping any running IGCSE Buddy on port 8080...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R /C:":8080 .*LISTENING"') do (
    taskkill /PID %%a /F >nul 2>&1
)
timeout /t 2 /nobreak >nul

if not exist .venv\Scripts\python.exe (
    echo.
    echo Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Could not create .venv - install Python from python.org
        goto END
    )
)

call .venv\Scripts\activate.bat

echo.
echo === Installing required packages (may take a few minutes) ===
pip install -r requirements.txt
pip install cryptography>=3.1 -q
if errorlevel 1 (
    echo ERROR: pip install failed - check internet connection
    goto END
)

echo.
echo === STEP 0 (optional): Remove duplicate PDFs ===
echo     Skipping auto-dedupe. Run DEDUPE_PDFS.bat manually if needed.
echo.

echo.
echo === STEP 1: Download PDFs ===
python scripts\ensure_pdfs.py
if errorlevel 1 goto END

echo.
echo === STEP 1b: Quick check (optional) ===
python scripts\diagnose_build.py
if errorlevel 1 (
    echo.
    echo WARNING: diagnose reported a problem — trying index build anyway...
)

echo.
echo === STEP 2: Build search index (5-20 min - wait!) ===
python scripts\ingest_documents.py --reset
if errorlevel 1 (
    echo.
    echo INDEX BUILD FAILED.
    echo Open build_index.log in Notepad and read the error at the bottom.
    goto END
)

echo.
echo === STEP 3: Verify ===
python scripts\check_status.py
if errorlevel 1 goto END

echo.
echo ============================================
echo   SUCCESS! Now double-click START_WEB.bat
echo ============================================

:END
echo.
pause
