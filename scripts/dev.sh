#!/usr/bin/env bash
# Starts the watcher + API (port 8000) and the web app (port 3000) together.
# Uses watcher/.venv if it exists, otherwise $PYTHON or python3.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

PY="${PYTHON:-python3}"
if [ -x "$ROOT/watcher/.venv/bin/python" ]; then PY="$ROOT/watcher/.venv/bin/python"; fi

(cd "$ROOT/watcher" && exec "$PY" -m worldwatch serve --port 8000) &
WATCHER=$!
trap 'kill $WATCHER 2>/dev/null || true' EXIT

cd "$ROOT/web" && npm run dev -- -p 3000
