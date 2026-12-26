#!/bin/bash
# Sets up and starts the API on http://localhost:8000
set -e
cd "$(dirname "$0")/backend"
[ -d venv ] || python3 -m venv venv
source venv/bin/activate
if [ ! -f venv/.installed ] || [ requirements.txt -nt venv/.installed ]; then
    echo "Installing backend dependencies..."
    pip install -q -r requirements.txt
    touch venv/.installed
fi
python create_env.py
alembic upgrade head
exec uvicorn app.main:app --reload --reload-dir app --port 8000
