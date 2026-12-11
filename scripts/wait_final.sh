#!/usr/bin/env bash
# Wait for the job in /tmp/jobid.txt to print its FINAL line, then show it.
#   bash scripts/wait_final.sh
set -uo pipefail
J=$(head -1 /tmp/jobid.txt)
for _ in $(seq 1 60); do
  if hf jobs logs "$J" 2>/dev/null | grep -q '^FINAL'; then break; fi
  sleep 20
done
hf jobs logs "$J" 2>&1 | grep -E '^FINAL|^SUMMARY' | tail -3
