#!/usr/bin/env bash
# Submit the train+eval job (the pipeline that produced the negative result).
set -euo pipefail
hf jobs run --detach --flavor h200 --name halo-eval-v3 \
  public.ecr.aws/whitecircle/halo:hopper \
  bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work && bash /work/jobs/eval_in_job.sh' \
  | grep -E 'Job started|id:'
