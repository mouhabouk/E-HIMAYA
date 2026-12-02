#!/usr/bin/env bash
# 02 · Development team: check, test and publish the store (on the publishing machine, which holds the key).
#   ./scripts/02-store-publish.sh [stable|test]
# Then copy store/ to the store server (HTTPS) or to a USB disk (offline mirror): scripts/03-store-mirror.sh
set -euo pipefail
cd "$(dirname "$0")/.."
./eh check
./.venv/bin/python -m pytest -q
./eh publish --channel "${1:-stable}"
./.venv/bin/python tools/db_report.py
