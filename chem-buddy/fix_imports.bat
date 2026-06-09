@echo off
title Fix ChatOllama import
cd /d "%~dp0"

echo Fixing chain.py import...
powershell -NoProfile -Command ^
  "$p='src\chain.py'; $c=Get-Content $p -Raw; $c=$c -replace 'from langchain_community\.chat_models import ChatOllama','from langchain_ollama import ChatOllama'; Set-Content $p $c -NoNewline"

echo Installing langchain-ollama...
call .venv\Scripts\activate.bat
pip install langchain-ollama -q

echo Clearing Python cache...
if exist src\__pycache__ rmdir /s /q src\__pycache__
if exist app\__pycache__ rmdir /s /q app\__pycache__

echo.
echo Done. Line 8 of src\chain.py should now say:
findstr /n "ChatOllama" src\chain.py
echo.
echo Now run: start.bat
pause
