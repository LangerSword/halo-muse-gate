#!/usr/bin/env bash
# The ONE command that reproduces the submission's result:
#
#   bash muse-recovery/scripts/run_submission.sh
#
# It runs inside the public Halo image (no network beyond the Hugging Face Hub, no
# tokens, nothing installed): it trains one LoRA adapter on the committed dataset with
# Halo, then scores the base model and the adapter on the held-out repository with a
# fault forced in every episode.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRATCH="${SCRATCH:-/tmp/halo-run}"
HALO_DIR="${HALO_DIR:-}"
[ -d /workspace/halo/.git ] && [ -z "$HALO_DIR" ] && HALO_DIR=/workspace/halo
HALO_DIR="${HALO_DIR:-$SCRATCH/halo}"
MODEL="${MODEL:-meta-models/Muse-Glimmer-30B}"
TEST_REPOS="${TEST_REPOS:-search-svc}"

say() { printf '\n[run] %s\n' "$*"; }

mkdir -p "$SCRATCH"/{hf,tmp}
export HF_HOME="$SCRATCH/hf" TMPDIR="$SCRATCH/tmp"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader || {
  say "no GPU: the training part cannot run here"; exit 1; }

[ -d "$HALO_DIR/.git" ] || git clone --depth 1 https://github.com/whitecircle/halo "$HALO_DIR"

mkdir -p "$HALO_DIR/gate"
cp -r "$HERE/configs" "$HERE/data" "$HALO_DIR/gate/"
CFG="$HALO_DIR/gate/configs/muse-glimmer-sft-recovery.yaml"
sed -i "s|\./gate/data/|$HALO_DIR/gate/data/|" "$CFG"
sed -i "s|train\(\.seed[0-9]*\)\?\.jsonl|train.seed1.jsonl|" "$CFG"
sed -i "s|^output_dir:.*|output_dir: checkpoints/submission-run|" "$CFG"

cd "$HALO_DIR"
say "training one adapter (60 steps) on the committed dataset"
halo launch sft "$CFG" 2>&1 | tail -3

ADAPTER=$( { for d in "$HALO_DIR" /workspace; do
               find "$d/checkpoints/submission-run" -name adapter_config.json -printf '%h\n' 2>/dev/null || true
             done; } | sort | tail -1)
[ -n "$ADAPTER" ] || { say "no adapter saved"; exit 1; }
say "adapter: $ADAPTER"

say "scoring base vs adapter on $TEST_REPOS (a fault forced in every episode)"
ADAPTER="$ADAPTER" MODEL="$MODEL" TEST_REPOS="$TEST_REPOS" SEED=1 \
  python "$HERE/jobs/run_eval.py" 2>&1 | grep -vE 'Warning|warn' | tail -20
