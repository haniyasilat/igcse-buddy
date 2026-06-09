@echo off
cd /d "%~dp0"
call .venv\Scripts\activate.bat
echo Starting IGCSE Buddy at http://localhost:8501
streamlit run app\streamlit_app.py
pause
