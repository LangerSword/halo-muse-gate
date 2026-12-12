#!/usr/bin/env bash
# Submit the expert-iteration run that also publishes the adapter if it is at least as
# good as the one on the Hub. The token comes from the local hf login and is passed as a
# job secret; it is never echoed.
set -euo pipefail
export HF_TOKEN="$(hf auth token)"
hf jobs run --detach --timeout 5400 --flavor h200 --name halo-self-publish --secrets HF_TOKEN \
  public.ecr.aws/whitecircle/halo:hopper \
  bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work && PUBLISH=1 N_TASKS=28 bash /work/jobs/self_improve_in_job.sh' \
  | grep -E 'Job started|id:'
