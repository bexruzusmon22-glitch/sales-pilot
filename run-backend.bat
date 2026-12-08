@echo off
REM SalesPilot API (FastAPI). Birinchi marta: backend\.env yarating (.env.example dan nusxa).
cd /d "%~dp0backend"
if not exist .venv (python -m venv .venv)
call .venv\Scripts\activate
pip install -q -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
