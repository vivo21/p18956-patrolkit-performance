#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ -x ".venv/bin/python" ]; then
  PYTHON=".venv/bin/python"
elif [ -x ".venv/Scripts/python.exe" ]; then
  PYTHON=".venv/Scripts/python.exe"
else
  PY="${PATROLKIT_PYTHON:-python3.13}"
  if [ ! -x "$PY" ] && ! command -v "$PY" >/dev/null 2>&1; then
    PY="python3"
  fi
  "$PY" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 13) else 1)' \
    || { echo "Python 3.13 is required. Set PATROLKIT_PYTHON to a CPython 3.13 executable." >&2; exit 1; }
  "$PY" -m venv .venv
  if [ -x ".venv/bin/python" ]; then
    PYTHON=".venv/bin/python"
  else
    PYTHON=".venv/Scripts/python.exe"
  fi
fi

"$PYTHON" -m pip install --disable-pip-version-check --no-index --find-links wheelhouse -r requirements.txt
exec "$PYTHON" verifier/run.py
