#!/usr/bin/env bash
# 00 · A test machine (Linux, macOS or WSL) in five minutes: Python environment, store key, store, platform.
#   ./scripts/00-dev-setup.sh            then open http://localhost:8069
# The platform runs with EH_DEV=1: codes are written to var/outbox.log and shown with the [SIM] badge.
set -euo pipefail
cd "$(dirname "$0")/.."
command -v python3 >/dev/null || { echo "python3 (3.11+) is needed"; exit 1; }
if command -v uv >/dev/null; then uv venv -q .venv && uv pip install -q -p .venv -r requirements-dev.txt
else python3 -m venv .venv && .venv/bin/pip install -q -r requirements-dev.txt; fi
[ -f keys/store-signing.key ] || ./eh keygen
./eh check
./eh publish
./.venv/bin/python -m pytest -q
echo "Ready. Start the platform with: EH_DEV=1 ./eh serve   then open http://localhost:8069"
