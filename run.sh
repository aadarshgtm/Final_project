#!/usr/bin/env bash
# Run the VibeTunes Flask application with the local virtual environment.
set -e
cd "$(dirname "$0")"

if [ -f "venv/bin/activate" ]; then
  source "venv/bin/activate"
else
  echo "Warning: virtual environment not found at venv/bin/activate."
  echo "If you have a different venv, activate it first and then rerun this script."
fi

export FLASK_APP=app.py
export FLASK_ENV=development

find_free_port() {
  local port=$1
  python - <<PY >/dev/null 2>&1
import socket
s = socket.socket()
try:
  s.bind(("127.0.0.1", $port))
  s.close()
except OSError:
  raise SystemExit(1)
PY
}

PORTS=(5002 5003 5004 5005 5006 5007)
if [ -n "$PORT" ]; then
  PORTS=("$PORT" 5002 5003 5004 5005 5006 5007)
fi

SELECTED_PORT=""
for candidate in "${PORTS[@]}"; do
  if find_free_port "$candidate"; then
    SELECTED_PORT="$candidate"
    break
  fi
done

if [ -z "$SELECTED_PORT" ]; then
  echo "No free port found in the list: ${PORTS[*]}"
  echo "Please free one of these ports or set PORT to an available port."
  exit 1
fi

export PORT="$SELECTED_PORT"
echo "Starting VibeTunes on http://127.0.0.1:$PORT"
(sleep 1.5 && open "http://127.0.0.1:$PORT") &
python app.py
