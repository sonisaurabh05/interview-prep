#!/bin/bash
# Starts the API and the web app together. Press Ctrl+C to stop both.
cd "$(dirname "$0")"
trap 'trap - EXIT INT TERM; kill 0' EXIT INT TERM
bash run_backend.sh &
bash run_frontend.sh &
wait
