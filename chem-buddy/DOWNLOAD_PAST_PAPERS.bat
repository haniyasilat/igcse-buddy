@echo off
title IGCSE Buddy - DOWNLOAD PAST PAPERS
color 0B
cd /d "%~dp0"

echo.
echo ============================================
echo   DOWNLOAD PAST PAPERS (0620 Chemistry)
echo ============================================
echo.
echo Downloads official Cambridge papers (recent series)
echo into data\pdfs\past-papers\
echo.
echo For 2018+ archive + mark schemes, also run:
echo   DOWNLOAD_PMT_PAPERS.bat
echo.
echo Requires internet. May take several minutes.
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
python scripts\download_past_papers.py
if errorlevel 1 (
    echo.
    echo Some downloads failed - check output above.
    echo Papers already on disk are kept.
)

echo.
echo Next: double-click BUILD_INDEX.bat to include papers in search.
echo.

:END
pause
