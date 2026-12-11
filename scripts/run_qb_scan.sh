#!/usr/bin/env bash
# Start the QuixBugs scan in the background; results stream to /tmp/qb-scan.log.
set -uo pipefail
cd "$(dirname "$0")/.."
PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=. nohup python3 scripts/scan_quixbugs.py > /tmp/qb-scan.out 2>&1 &
echo "started, writing /tmp/qb-scan.log"
