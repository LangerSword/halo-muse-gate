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
TEST_REPOS="${TEST_REPOS:-search-svc}"
CONFIG=muse-glimmer-sft-recovery.yaml

say() { printf '\n[eval] %s\n' "$*"; }

mkdir -p "$SCRATCH"/{hf,hf/datasets,tmp}
export HF_HOME="$SCRATCH/hf" HF_DATASETS_CACHE="$SCRATCH/hf/datasets" TMPDIR="$SCRATCH/tmp"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

[ -d "$HALO_DIR/.git" ] || git clone --depth 1 https://github.com/whitecircle/halo "$HALO_DIR"

mkdir -p "$HALO_DIR/gate"
cp -r "$HERE/configs" "$HERE/data" "$HALO_DIR/gate/"

# A held-out repo must never appear in training. The committed dataset holds out
# search-svc, so checking a different repo means regenerating the split here, with
# that repo excluded, before anything is trained.
if [ "$TEST_REPOS" != "search-svc" ]; then
  say "regenerating the split with $TEST_REPOS held out (the committed data holds out search-svc)"
  rm -rf "$HALO_DIR/gate/data/generated"
  mkdir -p "$HALO_DIR/gate/data/generated"
  ( cd "$HERE" && python3 make_data.py --test-repo "$TEST_REPOS" --out "$HALO_DIR/gate/data/generated" )
  ( cd "$HERE" && python3 make_seeded_data.py --src "$HALO_DIR/gate/data/generated/train.jsonl" )
fi

CFG="$HALO_DIR/gate/configs/$CONFIG"
sed -i "s|\./gate/data/|$HALO_DIR/gate/data/|" "$CFG"

cd "$HALO_DIR"

if [ "${BASE_ONLY:-0}" = 1 ]; then
  # The base arm is deterministic, so one run covers every seed. It is re-run here
  # because `hf jobs logs` truncates and dropped most of the base lines.
  say "base arm only, faults forced on every episode"
  ADAPTER="" SEED=0 MODEL="$MODEL" TEST_REPOS="$TEST_REPOS" python "$HERE/jobs/run_eval.py" 2>&1 | grep -vE 'Warning|warn' | tail -20
  exit 0
fi

SKIP_BASE=0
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
  SKIP_BASE="$SKIP_BASE" ADAPTER="$ADAPTER" SEED="$SEED" MODEL="$MODEL" TEST_REPOS="$TEST_REPOS" \
    python "$HERE/jobs/run_eval.py" 2>&1 | grep -vE 'Warning|warn' | tail -40
  SKIP_BASE=1     # only the first seed evaluates the base arm
done

# Everything, in one place at the end, so log truncation cannot hide it.
say "all seeds done; FINAL_RESULTS"
cat "${SCRATCH}/eval-results.jsonl" 2>/dev/null || say "no results file"
