#!/usr/bin/env bash
# Submit the expert-iteration run (sample -> keep accepted -> retrain -> score).
set -euo pipefail
hf jobs run --detach --timeout 5400 --flavor h200 --name halo-self-improve \
  public.ecr.aws/whitecircle/halo:hopper \
  bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work && bash /work/jobs/self_improve_in_job.sh' \
  | grep -E 'Job started|id:'
