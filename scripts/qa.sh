#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export BASE_URL=http://127.0.0.1:8123
export DATA_DIR="$(mktemp -d)"
export ENGINE=cpu PUBLIC_HOST='' ACCESS_PASSWORD='' SECURE_COOKIE=0
python -m uvicorn backend.main:app --port 8123 --log-level warning &
server=$!
trap 'kill "$server" || true; wait "$server" || true; rm -rf "$DATA_DIR"' EXIT
sleep 2
kill -0 "$server"
python tests/browser_flow.py
