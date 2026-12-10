#!/usr/bin/env bash
# Second held-out repo: auth-svc is excluded from training and evaluated instead of
# search-svc, to check the result is not specific to one repository.
set -euo pipefail
hf jobs run --detach --flavor h200 --name halo-holdout-auth \
  public.ecr.aws/whitecircle/halo:hopper \
  bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work && TEST_REPOS=auth-svc SEEDS="1 2 3" bash /work/jobs/eval_in_job.sh' \
  | grep -E 'Job started|id:'
