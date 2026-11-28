#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -x ".venv/bin/python" ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi
.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
echo "Starting PPT Video Speech (standalone) at http://127.0.0.1:${PPTVS_PORT:-8768}"
exec .venv/bin/python -m app.server
