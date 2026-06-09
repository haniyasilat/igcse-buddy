@echo off
echo ========================================
echo   IGCSE Buddy - First-time setup
echo ========================================
cd /d "%~dp0"

python --version
if errorlevel 1 (
    echo Python not found. Install Python 3.10+ from python.org
    pause
    exit /b 1
)

python -m venv .venv
call .venv\Scripts\activate.bat
pip install --upgrade pip
pip install -r requirements.txt

echo.
echo Checking Ollama...
ollama list
if errorlevel 1 (
    echo Ollama not found. Install from https://ollama.com
    echo Then run: ollama pull llama3.1:8b
) else (
    echo Pulling model if missing...
    ollama pull llama3.1:8b
)

echo.
echo Downloading PMT revision notes (free, CAIE IGCSE Chemistry)...
pip install beautifulsoup4 requests -q
python scripts\download_pmt_notes.py

echo.
echo Setup complete!
echo Next steps:
echo   1. Copy any extra Chemistry PDFs to data\pdfs\
echo   2. Run: ingest.bat
echo   3. Run: start.bat
pause
