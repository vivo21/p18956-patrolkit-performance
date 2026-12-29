#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PY="${PATROLKIT_PYTHON:-python3}"
if [ ! -x ".venv/bin/python" ]; then
  "$PY" -m venv .venv
fi
".venv/bin/python" -m pip install -q -r requirements.txt
exec ".venv/bin/python" verifier/run.py
