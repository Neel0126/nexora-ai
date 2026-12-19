#!/usr/bin/env bash
# Runs every automated check: backend tests, frontend tests, type check and production build.
# Usage: bash check.sh   (MongoDB tests are skipped automatically when MongoDB is not running.)
set -e
cd "$(dirname "$0")"
echo "== backend tests"; (cd backend && .venv/bin/python -W ignore -m unittest 2>&1 | tail -4)
echo "== frontend tests"; (cd frontend && npm test 2>&1 | grep -E '^ℹ (tests|pass|fail)')
echo "== type check"; (cd frontend && npx tsc --noEmit -p . && echo ok)
echo "== build"; (cd frontend && npm run build 2>&1 | tail -1)
echo "== secrets in git"; if git ls-files | grep -qE '(^|/)\.env($|\.local)'; then echo "FOUND an env file in git"; exit 1; else echo "none tracked"; fi
