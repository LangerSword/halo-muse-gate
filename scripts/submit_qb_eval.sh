#!/usr/bin/env bash
# Submit the QuixBugs benchmark eval (base vs the published adapter, one H200 job).
set -euo pipefail
hf jobs run --detach --flavor h200 --name halo-qb \
  public.ecr.aws/whitecircle/halo:hopper \
  bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work && bash /work/jobs/qb_eval_in_job.sh' \
  | grep -E 'Job started|id:'
