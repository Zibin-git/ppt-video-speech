#!/usr/bin/env bash
set -euo pipefail
port="${PPTVS_PORT:-8768}"
if command -v lsof >/dev/null 2>&1; then
  pids="$(lsof -ti tcp:"$port" || true)"
elif command -v fuser >/dev/null 2>&1; then
  pids="$(fuser -n tcp "$port" 2>/dev/null || true)"
else
  echo "Install lsof or fuser to stop the service by port." >&2
  exit 1
fi
if [ -z "$pids" ]; then
  echo "No service is listening on port $port."
  exit 0
fi
echo "$pids" | xargs -r kill
echo "Stopped service on port $port."
