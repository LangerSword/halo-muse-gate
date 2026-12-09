#!/usr/bin/env bash
# One H200 job: train the adapter on our recovery data, then eval base vs adapter.
#
#   hf jobs run --detach --flavor h200 --name halo-eval \
#     public.ecr.aws/whitecircle/halo:hopper \
#     bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work &&
#               bash /work/jobs/eval_in_job.sh'
#
# Why one job: the SFT run's container is ephemeral, so an unsaved adapter is lost.
# Training here and evaluating in the same container costs one checkpoint download
# instead of two.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRATCH="${SCRATCH:-/scratch}"
HALO_DIR="${HALO_DIR:-}"
[ -d /workspace/halo/.git ] && [ -z "$HALO_DIR" ] && HALO_DIR=/workspace/halo
HALO_DIR="${HALO_DIR:-$SCRATCH/halo}"
MODEL="${MODEL:-meta-models/Muse-Glimmer-30B}"
CONFIG=muse-glimmer-sft-recovery.yaml

say() { printf '\n[eval] %s\n' "$*"; }

mkdir -p "$SCRATCH"/{hf,hf/datasets,tmp}
export HF_HOME="$SCRATCH/hf" HF_DATASETS_CACHE="$SCRATCH/hf/datasets" TMPDIR="$SCRATCH/tmp"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

[ -d "$HALO_DIR/.git" ] || git clone --depth 1 https://github.com/whitecircle/halo "$HALO_DIR"

mkdir -p "$HALO_DIR/gate"
cp -r "$HERE/configs" "$HERE/data" "$HALO_DIR/gate/"
CFG="$HALO_DIR/gate/configs/$CONFIG"
sed -i "s|\./gate/data/|$HALO_DIR/gate/data/|" "$CFG"

cd "$HALO_DIR"
say "training 20 steps on the recovery dataset"
halo launch sft "$CFG" 2>&1 | tail -6

# output_dir is relative, and the launcher resolves it against /workspace, so the
# adapter can be under either checkout. Search both.
# `|| true` matters: with set -e + pipefail a find on a missing dir kills the script.
ADAPTER=$( { for d in "$HALO_DIR" /workspace/halo; do
               find "$d/checkpoints/muse-glimmer-recovery" -name adapter_config.json -printf '%h\n' 2>/dev/null || true
             done; } | sort | tail -1)
[ -n "$ADAPTER" ] || {
  ADAPTER=$(find / -path '*muse-glimmer-recovery*' -name adapter_config.json -printf '%h\n' 2>/dev/null | sort | tail -1 || true)
}
[ -n "$ADAPTER" ] || { say "no adapter was saved - training did not produce a checkpoint"; exit 1; }
say "adapter: $ADAPTER"

say "evaluating base vs adapter on the held-out repo"
ADAPTER="$ADAPTER" MODEL="$MODEL" python "$HERE/jobs/run_eval.py" 2>&1 | grep -vE 'Warning|warn' | tail -40
