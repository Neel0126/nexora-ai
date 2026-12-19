#!/usr/bin/env bash
# Starts Nexora (backend + frontend) and opens it in your browser.  Usage: bash run.sh
set -e
cd "$(dirname "$0")"
ROOT="$PWD"

PY=""
for c in python3.13 python3.12 python3; do
  if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)'; then PY="$c"; break; fi
done
[ -n "$PY" ] || { echo "Need Python 3.12 or newer. On a Mac: brew install python@3.12"; exit 1; }
command -v node >/dev/null || { echo "Need Node 22 or newer: https://nodejs.org"; exit 1; }

if [ ! -x backend/.venv/bin/python ]; then
  echo "Setting up backend..."; (cd backend && "$PY" -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt)
fi
if [ ! -d frontend/node_modules ]; then
  echo "Setting up frontend..."; (cd frontend && npm ci)
fi

for port in 8000 5173; do
  if lsof -ti tcp:$port -sTCP:LISTEN >/dev/null 2>&1; then echo "Port $port is already in use. Stop that program first."; exit 1; fi
done

# Optional local settings (git-ignored). See backend/.env.local
if [ -f backend/.env.local ]; then set -a; . backend/.env.local; set +a; echo "Loaded backend/.env.local (AUTH_MODE=${AUTH_MODE:-default})"; fi

cleanup() { kill $API $WEB 2>/dev/null || true; }
trap cleanup EXIT INT TERM

(cd backend && AUTH_MODE="${AUTH_MODE:-dev}" .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log) &
API=$!
(cd frontend && npm run dev -- --host 127.0.0.1) &
WEB=$!

for i in $(seq 1 40); do
  curl -s -o /dev/null http://127.0.0.1:5173/ && curl -s -o /dev/null http://127.0.0.1:8000/health && break
  sleep 1
done
echo; echo "Nexora is running at http://127.0.0.1:5173  (press Ctrl+C here to stop)"
open http://127.0.0.1:5173 2>/dev/null || true
wait
