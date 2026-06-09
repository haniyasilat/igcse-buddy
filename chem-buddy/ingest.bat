@echo off
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python scripts\ingest_documents.py %*
pause
