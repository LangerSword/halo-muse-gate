#!/usr/bin/env bash
# Wait for a job's eval summary, then print the interesting lines.
#   bash monitor.sh [job-id]
JOB=${1:-6b1a6f11521aa6716e06fb76}
for _ in $(seq 1 45); do
  if hf jobs logs "$JOB" 2>/dev/null | grep -qE 'summary|OUTCOME|unknown failure'; then break; fi
  sleep 20
done
hf jobs logs "$JOB" 2>&1 | grep -vE '^Hint' \
  | grep -E 'adapter:|arm:|success=|summary|recovery|OUTCOME|exit=|Error|Traceback|train_loss' \
  | tail -20
