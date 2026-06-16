@echo off
title IGCSE Buddy - DOWNLOAD PMT PAPERS
color 0B
cd /d "%~dp0"

echo.
echo ============================================
echo   PMT PAST PAPERS + TOPICAL QUESTIONS
echo ============================================
echo.
echo Downloads from Physics ^& Maths Tutor:
echo   - International 0620 past papers (2018+)
echo   - Topical exam questions (Sets A ^& B) per topic
echo.
echo Saves to:
echo   data\pdfs\past-papers\pmt\
echo   data\pdfs\pmt\topical\
echo.
echo Full download may take 30-90 minutes.
echo For a faster run, edit this file and add --quick
echo.
pause

if not exist .venv\Scripts\python.exe (
    echo Run BUILD_INDEX.bat or RUN_ME_FIRST.bat first.
    goto END
)

call .venv\Scripts\activate.bat
pip install -r requirements.txt -q

echo.
python scripts\download_pmt_past_papers.py --year-min 2018
if errorlevel 1 (
    echo Some downloads failed - check output above.
)

echo.
echo Next: close the app and run BUILD_INDEX.bat

:END
echo.
pause
