@echo off
rem Sets up and starts the web app on http://localhost:5173
cd /d "%~dp0frontend"
call npm install || exit /b 1
call npm run dev
