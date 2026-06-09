@echo off
title IGCSE Buddy - MOCK EXAM EVAL
color 0E
cd /d "%~dp0"

set HF_HUB_DISABLE_SYMLINKS_WARNING=1

echo.
echo ============================================
echo   MOCK EXAM SIMULATION EVAL
echo ============================================
echo.
echo Simulates a student revising for mocks:
echo   - Topic sessions (electrochemistry, organic, etc.)
echo   - 1-mark / 3-mark / 6-mark questions
echo   - Follow-up questions using chat history
echo   - Mixed mock blitz at the end
echo.
echo REQUIREMENTS:
echo   1. BUILD_INDEX.bat completed (SUCCESS)
echo   2. Ollama running with llama3.1:8b
echo   3. Close Streamlit app first (faster, no file locks)
echo.
echo Press any key to start (or Ctrl+C to cancel)...
pause >nul

if not exist .venv\Scripts\python.exe (
    echo ERROR: Run FIX_AND_START.bat or BUILD_INDEX.bat first.
    goto END
)

call .venv\Scripts\activate.bat

echo.
echo Checking index...
python scripts\check_status.py
if errorlevel 1 (
    echo.
    echo Index not ready. Run BUILD_INDEX.bat first.
    goto END
)

echo.
echo === Quick eval (first session only, ~3-8 min) ===
echo For FULL eval remove --quick from this bat file.
echo.
python scripts\run_mock_eval.py --quick
set EXITCODE=%ERRORLEVEL%

echo.
if %EXITCODE%==0 (
    echo Eval finished. Open the .md report in eval\reports\
) else (
    echo Eval completed with failures - check eval\reports\ for details.
)

:END
echo.
pause
