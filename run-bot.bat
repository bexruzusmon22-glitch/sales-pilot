@echo off
REM Telegram bot (/start va Mini App tugmasi). Alohida oynada ishga tushiring.
cd /d "%~dp0backend"
call .venv\Scripts\activate
python -m app.bot
