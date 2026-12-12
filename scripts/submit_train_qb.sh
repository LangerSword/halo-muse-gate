#!/usr/bin/env bash
# Submit the 200-step training plus QuixBugs scoring (one H200 job, ~$4).
set -euo pipefail
hf jobs run --detach --timeout 5400 --flavor h200 --name halo-long-train \
  public.ecr.aws/whitecircle/halo:hopper \
  bash -c "git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work && CONFIG=${CONFIG:-muse-glimmer-sft-recovery-long.yaml} MIXED=${MIXED:-0} NATIVE=${NATIVE:-0} SEEDS=${SEEDS:-1 2 3} bash /work/jobs/train_eval_qb_in_job.sh" \
  | grep -E 'Job started|id:'
