@echo off
title IGCSE Buddy - Fix and Start
color 0A

:: Always run from this script's folder
cd /d "%~dp0"
if errorlevel 1 (
    echo ERROR: Could not open project folder.
    echo Path: %~dp0
    goto END
)

echo.
echo ============================================
echo   IGCSE Buddy - Auto fix + start
echo ============================================
echo.
echo Folder: %CD%
echo.

:: Fix line 8 in chain.py (safe even if already fixed)
echo [1/4] Fixing chain.py import...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "try { $p='src\chain.py'; if (-not (Test-Path $p)) { throw 'chain.py not found' }; $c=Get-Content $p -Raw; $c=$c.Replace('from langchain_community.chat_models import ChatOllama','from langchain_ollama import ChatOllama'); if ($c -notmatch 'langchain_ollama') { throw 'Could not patch chain.py' }; Set-Content $p $c -Encoding UTF8; Write-Host 'OK: chain.py updated' } catch { Write-Host 'ERROR:' $_.Exception.Message; exit 1 }"
if errorlevel 1 goto END

:: Show what line 8 looks like now
echo.
echo Current import line:
findstr "ChatOllama" src\chain.py
echo.

:: Install package
echo [2/4] Installing langchain-ollama...
if not exist ".venv\Scripts\pip.exe" (
    echo Creating virtual environment first...
    python -m venv .venv
)
call .venv\Scripts\activate.bat
echo Installing all required packages...
pip install -r requirements.txt -q
if errorlevel 1 (
    echo ERROR: pip install failed - run BUILD_INDEX.bat first
    goto END
)
echo OK: packages installed
echo.

:: Clear cache
echo [3/4] Clearing cache...
if exist src\__pycache__ rmdir /s /q src\__pycache__
if exist app\__pycache__ rmdir /s /q app\__pycache__
echo OK
echo.

:: Start app
echo [4/4] Starting IGCSE Buddy...
echo.
echo KEEP THIS WINDOW OPEN while you use the app.
echo Browser: http://localhost:8501
echo.
streamlit run app\streamlit_app.py
if errorlevel 1 (
    echo.
    echo ERROR: Streamlit failed to start. Read the red text above.
)

:END
echo.
echo ============================================
echo   Window stays open - read any errors above
echo ============================================
pause
