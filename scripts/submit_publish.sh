#!/usr/bin/env bash
# Submit the publish job (train one adapter, upload it to the Hub).
# The token is read from the local hf login and passed as a job secret; it is never echoed.
set -euo pipefail
export HF_TOKEN="$(hf auth token)"
hf jobs run --detach --flavor h200 --name halo-publish --secrets HF_TOKEN \
  public.ecr.aws/whitecircle/halo:hopper \
  bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work && bash /work/jobs/publish_in_job.sh' \
  | grep -E 'Job started|id:'
