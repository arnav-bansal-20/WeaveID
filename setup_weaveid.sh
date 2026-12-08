#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

echo "=================================================="
echo "  WeaveID - Safe First-Time Setup (macOS)"
echo "=================================================="

command -v python3 >/dev/null 2>&1 || { echo "[ERROR] python3 is not installed."; exit 1; }
command -v node >/dev/null 2>&1 || { echo "[ERROR] node is not installed."; exit 1; }

if [ ! -x ".venv/bin/python" ]; then
  echo "[STEP 0/4] Creating Python virtual environment at .venv ..."
  python3 -m venv .venv
  echo "[STEP 0b/4] Installing backend Python dependencies from backend/requirements.txt ..."
  .venv/bin/pip install -r backend/requirements.txt
fi

.venv/bin/python -m backend.scripts.manage_servers setup "$@"
