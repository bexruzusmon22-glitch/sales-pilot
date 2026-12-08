@echo off
REM Mini App va Admin (dev server): http://localhost:5173  |  Admin: http://localhost:5173/#admin
cd /d "%~dp0frontend"
if not exist node_modules (call npm install)
if not exist .env (copy .env.example .env)
call npm run dev
