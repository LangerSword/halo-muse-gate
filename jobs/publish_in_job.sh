#!/usr/bin/env bash
# Train one adapter and publish it to the Hub.
#
#   hf jobs run --detach --flavor h200 --name halo-publish --secrets HF_TOKEN \
#     public.ecr.aws/whitecircle/halo:hopper \
#     bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work &&
#               bash /work/jobs/publish_in_job.sh'
#
# The container is ephemeral, so the upload happens in the same job as the training.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRATCH="${SCRATCH:-/scratch}"
HALO_DIR="${HALO_DIR:-}"
[ -d /workspace/halo/.git ] && [ -z "$HALO_DIR" ] && HALO_DIR=/workspace/halo
HALO_DIR="${HALO_DIR:-$SCRATCH/halo}"
MODEL="${MODEL:-meta-models/Muse-Glimmer-30B}"
ADAPTER_REPO="${ADAPTER_REPO:-LangerSword/muse-glimmer-recovery-adapter}"

say() { printf '\n[publish] %s\n' "$*"; }

# Fail before training, not after: the upload needs the repo to exist and the token
# to be able to write to it.
hf_api_check=$(curl -sfL -o /dev/null -w '%{http_code}' "https://huggingface.co/api/models/$ADAPTER_REPO" || true)
[ "$hf_api_check" = 200 ] \
  || { say "cannot reach $ADAPTER_REPO (HTTP ${hf_api_check:-none}). Create it first"
         say "(huggingface.co/new, Model, owner LangerSword). Stopping before training."; exit 2; }

mkdir -p "$SCRATCH"/{hf,hf/datasets,tmp}
export HF_HOME="$SCRATCH/hf" TMPDIR="$SCRATCH/tmp"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
[ -n "${HF_TOKEN:-}" ] || { say "HF_TOKEN is not set; pass --secrets HF_TOKEN"; exit 1; }

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
[ -d "$HALO_DIR/.git" ] || git clone --depth 1 https://github.com/whitecircle/halo "$HALO_DIR"

mkdir -p "$HALO_DIR/gate"
cp -r "$HERE/configs" "$HERE/data" "$HALO_DIR/gate/"
CFG="$HALO_DIR/gate/configs/muse-glimmer-sft-recovery.yaml"
sed -i "s|\./gate/data/|$HALO_DIR/gate/data/|" "$CFG"
sed -i "s|train\(\.seed[0-9]*\)\?\.jsonl|train.seed1.jsonl|" "$CFG"
sed -i "s|^output_dir:.*|output_dir: checkpoints/muse-publish|" "$CFG"

cd "$HALO_DIR"
say "training the adapter to publish"
halo launch sft "$CFG" 2>&1 | tail -3

ADAPTER=$( { for d in "$HALO_DIR" /workspace; do
               find "$d/checkpoints/muse-publish" -name adapter_config.json -printf '%h\n' 2>/dev/null || true
             done; } | sort | tail -1)
[ -n "$ADAPTER" ] || { say "no adapter saved"; exit 1; }
say "adapter: $ADAPTER"

cp "$HERE/model_card.md" "$ADAPTER/README.md"
say "uploading to $ADAPTER_REPO"
hf upload "$ADAPTER_REPO" "$ADAPTER" . --repo-type model 2>&1 | tail -3
say "published: https://huggingface.co/$ADAPTER_REPO"
