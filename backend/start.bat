@echo off
cd /d "%~dp0"

if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
)

call venv\Scripts\activate.bat

echo Installing dependencies...
pip install -r requirements.txt -q

if not exist .env (
    copy .env.example .env
    echo Created .env from .env.example
)

echo Starting FastAPI backend on http://localhost:8000   
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
