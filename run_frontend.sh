#!/bin/bash
# Sets up and starts the web app on http://localhost:5173
set -e
cd "$(dirname "$0")/frontend"
if [ ! -d node_modules ] || [ package-lock.json -nt node_modules/.package-lock.json ]; then
    npm install
fi
exec npm run dev
