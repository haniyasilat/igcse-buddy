@echo off
title IGCSE Buddy - FULL EVAL
color 0E
cd /d "%~dp0"

set HF_HUB_DISABLE_SYMLINKS_WARNING=1
set LOG=eval\reports\last_eval_run.log

if not exist eval\reports mkdir eval\reports

echo.
echo ============================================
echo   FULL EVAL PIPELINE
echo ============================================
echo.
echo Logs to: %LOG%
echo.
echo REQUIREMENTS:
echo   1. BUILD_INDEX.bat completed (SUCCESS)
echo   2. Ollama running with llama3.1:8b
echo   3. Close Streamlit app first
echo.
echo Press any key to start...
pause >nul

if not exist .venv\Scripts\python.exe (
    echo ERROR: Run BUILD_INDEX.bat first.
    goto END
)

call .venv\Scripts\activate.bat

echo === IGCSE Buddy eval run %DATE% %TIME% === > "%LOG%"
echo. >> "%LOG%"

echo [1/4] Unit tests (scorers)...
echo [1/4] Unit tests >> "%LOG%"
python -m unittest tests.test_scorers -v >> "%LOG%" 2>&1
type "%LOG%" | findstr /i "OK FAILED ERROR"
if errorlevel 1 (
    echo Check %LOG% for details.
)

echo.
echo [2/4] Index status...
echo [2/4] check_status >> "%LOG%"
python scripts\check_status.py >> "%LOG%" 2>&1
if errorlevel 1 (
    echo Index NOT READY - run BUILD_INDEX.bat first. See %LOG%
    goto END
)

echo.
echo [3/4] Simple eval (10 questions)...
echo [3/4] run_eval >> "%LOG%"
python scripts\run_eval.py >> "%LOG%" 2>&1

echo.
echo [4/4] Mock exam simulation (quick, ~5-15 min)...
echo [4/4] run_mock_eval --quick >> "%LOG%"
python scripts\run_mock_eval.py --quick >> "%LOG%" 2>&1

echo.
echo Done. Open eval\reports\ for .md report
echo Full log: %LOG%

:END
echo.
pause
