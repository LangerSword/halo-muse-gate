#!/usr/bin/env bash
# A native-protocol run that fits the 90-minute job limit: 14 programs, 8 turns.
# The first native run trained fine but timed out during evaluation (16 turns x 28
# programs x 2 arms), so this one is sized to finish.
set -euo pipefail
hf jobs run --detach --timeout 5400 --flavor h200 --name halo-native-small \
  public.ecr.aws/whitecircle/halo:hopper \
  bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work && CONFIG=muse-glimmer-sft-native.yaml NATIVE=1 SEEDS=1 MAX_TURNS=8 N_TASKS=14 bash /work/jobs/train_eval_qb_in_job.sh' \
  | grep -E 'Job started|id:'
