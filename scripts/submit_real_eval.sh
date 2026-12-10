#!/usr/bin/env bash
# Submit the real-repo evaluation (one H200 job, roughly $4-5).
set -euo pipefail
hf jobs run --detach --flavor h200 --name halo-real-eval \
  public.ecr.aws/whitecircle/halo:hopper \
  bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work && bash /work/jobs/real_eval_in_job.sh' \
  | grep -E 'Job started|id:'
