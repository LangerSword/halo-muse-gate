#!/usr/bin/env bash
# Submit the multi-seed, forced-fault evaluation (three adapters, one H200 job).
set -euo pipefail
hf jobs run --detach --flavor h200 --name halo-seeds \
  public.ecr.aws/whitecircle/halo:hopper \
  bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work && SEEDS="1 2 3" bash /work/jobs/eval_in_job.sh' \
  | grep -E 'Job started|id:'
