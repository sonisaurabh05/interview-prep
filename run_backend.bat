@echo off
rem Sets up and starts the API on http://localhost:8000
cd /d "%~dp0backend"
if not exist venv python -m venv venv
call venv\Scripts\activate
pip install -q -r requirements.txt || exit /b 1
python create_env.py || exit /b 1
alembic upgrade head || exit /b 1
uvicorn app.main:app --reload --reload-dir app --port 8000
