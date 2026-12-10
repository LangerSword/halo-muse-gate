#!/usr/bin/env bash
# One H200 job: for each seed, train an adapter on a shuffled copy of the training
# split, then evaluate base vs adapter on the held-out repo with a fault forced on
# every episode.
#
# Why one job for all seeds: the 55.7 GB checkpoint download and the base-model load
# are the expensive parts, and the container is ephemeral, so everything has to run
# and be printed here.
#
# Results are printed as machine-readable lines:
#   RESULT {"seed": 1, "arm": "base", "task": "median-15", "success": true, ...}
# Collect them from `hf jobs logs` and feed them to stats.py.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRATCH="${SCRATCH:-/scratch}"
HALO_DIR="${HALO_DIR:-}"
[ -d /workspace/halo/.git ] && [ -z "$HALO_DIR" ] && HALO_DIR=/workspace/halo
HALO_DIR="${HALO_DIR:-$SCRATCH/halo}"
MODEL="${MODEL:-meta-models/Muse-Glimmer-30B}"
SEEDS="${SEEDS:-1 2 3}"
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

if [ "${BASE_ONLY:-0}" = 1 ]; then
  # The base arm is deterministic, so one run covers every seed. It is re-run here
  # because `hf jobs logs` truncates and dropped most of the base lines.
  say "base arm only, faults forced on every episode"
  ADAPTER="" SEED=0 MODEL="$MODEL" python "$HERE/jobs/run_eval.py" 2>&1 | grep -vE 'Warning|warn' | tail -20
  exit 0
fi

for SEED in $SEEDS; do
  say "seed $SEED: training 60 steps on train.seed$SEED.jsonl"
  sed -i "s|train\(\.seed[0-9]*\)\?\.jsonl|train.seed$SEED.jsonl|" "$CFG"
  sed -i "s|^output_dir:.*|output_dir: checkpoints/muse-recovery-seed$SEED|" "$CFG"
  grep -E 'dataset|train.seed|output_dir' "$CFG" | head -3
  halo launch sft "$CFG" 2>&1 | tail -3

  # output_dir is relative and the launcher resolves it against /workspace.
  ADAPTER=$( { for d in "$HALO_DIR" /workspace; do
                 find "$d/checkpoints/muse-recovery-seed$SEED" -name adapter_config.json -printf '%h\n' 2>/dev/null || true
               done; } | sort | tail -1)
  [ -n "$ADAPTER" ] || { say "seed $SEED: no adapter saved"; exit 1; }
  say "seed $SEED: adapter $ADAPTER; evaluating with a fault forced on every episode"
  ADAPTER="$ADAPTER" SEED="$SEED" MODEL="$MODEL" python "$HERE/jobs/run_eval.py" 2>&1 \
    | grep -vE 'Warning|warn' | tail -40
done

say "all seeds done"
