#!/usr/bin/env bash
# Local QuixBugs check: starts unsolved, gold solves, planner solves.
# PATH puts the project venv first so `python3` has pytest.
set -uo pipefail
cd "$(dirname "$0")/.."
PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=. python3 scripts/check_quixbugs.py "$@" 2>&1 | tail -12
