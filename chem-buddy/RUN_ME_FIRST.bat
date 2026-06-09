@echo off
title IGCSE Buddy - Full Setup
cd /d "%~dp0"

echo.
echo  ============================================
echo    IGCSE Buddy - CAIE Chemistry 0620
echo    Full setup (one-time + first run)
echo  ============================================
echo.

:: 1. Python venv
if not exist .venv\Scripts\python.exe (
    echo [1/5] Creating Python virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Python not found. Install from https://www.python.org/downloads/
        pause
        exit /b 1
    )
) else (
    echo [1/5] Virtual environment OK
)
call .venv\Scripts\activate.bat

:: 2. Dependencies
echo [2/5] Installing Python packages...
pip install --upgrade pip -q
pip install -r requirements.txt -q

:: 3. Ollama model
echo [3/5] Checking Ollama...
where ollama >nul 2>&1
if errorlevel 1 (
    echo WARNING: Ollama not installed. Get it from https://ollama.com
    echo Then run: ollama pull llama3.1:8b
) else (
    ollama pull llama3.1:8b
)

:: 4. Download PMT notes
echo [4/5] Downloading PMT revision PDFs (~60 files, may take 2-5 min)...
if not exist data\pdfs\pmt mkdir data\pdfs\pmt
python scripts\download_pmt_notes.py
if errorlevel 1 (
    echo.
    echo Python download failed. Trying PowerShell fallback...
    powershell -ExecutionPolicy Bypass -File scripts\download_pmt_powershell.ps1
)

:: 5. Build search index
echo [5/5] Building RAG index from PDFs...
python scripts\ingest_documents.py --reset
if errorlevel 1 (
    echo ERROR during ingest. Check data\pdfs\ has PDF files.
    pause
    exit /b 1
)

echo.
echo  ============================================
echo    SETUP COMPLETE!
echo    Run start.bat to open IGCSE Buddy
echo    Browser: http://localhost:8501
echo  ============================================
echo.
pause
