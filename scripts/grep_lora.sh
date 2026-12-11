#!/usr/bin/env bash
# Did PEFT bind every LoRA target? Prints the LoRA-related lines of a job's log.
#   bash scripts/grep_lora.sh [job-id ...]
set -uo pipefail
JOBS=("$@")
[ ${#JOBS[@]} -gt 0 ] || JOBS=(6b1b526b7e960a4a6335d265)   # the job that uploaded the adapter
for J in "${JOBS[@]}"; do
  echo "== $J"
  hf jobs logs "$J" 2>&1 | grep -iE 'excluded|matches|trainable params|adapters applied|lora' | head -8
  echo
done
