#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
if [ "${1:-}" = "--gpu" ]; then
  docker compose -f compose.yaml -f compose.gpu.yaml up --build -d
else
  docker compose up --build -d
fi
printf '%s\n' 'MinerU Archival GUI is starting at http://localhost:8090'
