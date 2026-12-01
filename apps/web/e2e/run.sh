#!/bin/sh
# Starts the local server and headless Chrome, runs the UI check, cleans up.
# Usage: sh apps/web/e2e/run.sh <out-dir>   (run from the repo root)
set -e
OUT=${1:-/tmp/web-e2e}; PORT=8765; CPORT=9333
PYTHONPATH=packages/brain-core python -m brain_core.web --port $PORT >"$OUT.server.log" 2>&1 &
SP=$!
google-chrome --headless=new --no-sandbox --disable-gpu --remote-debugging-port=$CPORT --user-data-dir=$(mktemp -d) about:blank >"$OUT.chrome.log" 2>&1 &
CP=$!
trap 'kill $SP $CP 2>/dev/null' EXIT
sleep 2
node apps/web/e2e/drive.mjs http://127.0.0.1:$PORT $CPORT "$OUT"
