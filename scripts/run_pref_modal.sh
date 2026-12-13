#!/usr/bin/env bash
# Run the preference-tuning pipeline on Modal (pairs -> SMPO -> QuixBugs score).
set -euo pipefail
cd "$(dirname "$0")/.."
modal run modal_gate.py --cmd "bash jobs/preference_in_job.sh"
