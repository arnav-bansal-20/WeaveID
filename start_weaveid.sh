#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

echo "=================================================="
echo "  WeaveID - Starting Unified Marketplace Server"
echo "=================================================="

if [ ! -x ".venv/bin/python" ]; then
  echo "[ERROR] Python virtualenv not found at .venv/bin/python"
  exit 1
fi

.venv/bin/python -m backend.scripts.manage_servers start "$@"
