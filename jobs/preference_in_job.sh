#!/usr/bin/env bash
# Preference tuning in one box:
#   1. sample rollouts with the published adapter and build grader-labelled pairs
#   2. train SMPO on them
#   3. score the new adapter on QuixBugs against the base model
#
# Runs inside the Halo image (no docker). Designed to be launched on Modal by
# modal_gate.py, or on HF Jobs.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRATCH="${SCRATCH:-/scratch}"
HALO_DIR="${HALO_DIR:-}"
[ -d /workspace/halo/.git ] && [ -z "$HALO_DIR" ] && HALO_DIR=/workspace/halo
HALO_DIR="${HALO_DIR:-$SCRATCH/halo}"
MODEL="${MODEL:-meta-models/Muse-Glimmer-30B}"
ADAPTER_IN="${ADAPTER_IN:-LangerSword/muse-glimmer-recovery-adapter}"
CONFIG=muse-glimmer-smpo.yaml
N_TASKS="${N_TASKS:-24}"
K="${K:-3}"

say() { printf '\n[pref] %s\n' "$*"; }

mkdir -p "$SCRATCH"/{hf,tmp,pref}
export HF_HOME="$SCRATCH/hf" TMPDIR="$SCRATCH/tmp"
# The dataset-map Manager cannot start in this container, so keep mapping in-process.
export HALO_DATASET_NUM_PROC=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
[ -d "$HALO_DIR/.git" ] || git clone --depth 1 https://github.com/whitecircle/halo "$HALO_DIR"
pip install -q pytest 2>&1 | tail -1 || true

if [ ! -d "$SCRATCH/QuixBugs-master" ]; then
  curl -sL -o "$SCRATCH/qb.tar.gz" https://github.com/jkoppel/QuixBugs/archive/refs/heads/master.tar.gz
  tar xzf "$SCRATCH/qb.tar.gz" -C "$SCRATCH"
fi

say "phase 1: pairs from $ADAPTER_IN"
set +e
ADAPTER="$ADAPTER_IN" MODEL="$MODEL" N_TASKS="$N_TASKS" K="$K" OUT="$SCRATCH/pref/train.jsonl" \
  python "$HERE/jobs/run_preference_rollouts.py" 2>&1 | grep -vE 'Warning|warn' | tail -12
RC=${PIPESTATUS[0]}
set -e
[ "$RC" -eq 0 ] || { say "no pairs (rc=$RC); nothing to train on"; exit 3; }

say "phase 2: SMPO"
mkdir -p "$HALO_DIR/gate"
cp -r "$HERE/configs" "$HERE/data" "$HALO_DIR/gate/"
mkdir -p "$HALO_DIR/gate/data/pref"
cp "$SCRATCH/pref/train.jsonl" "$HALO_DIR/gate/data/pref/train.jsonl"
CFG="$HALO_DIR/gate/configs/$CONFIG"
sed -i "s|\./gate/data/|$HALO_DIR/gate/data/|" "$CFG"
cd "$HALO_DIR"
halo launch smpo "$CFG" 2>&1 | tail -6

ADAPTER=$( { for d in "$HALO_DIR" /workspace; do
               find "$d/checkpoints/muse-smpo" -name adapter_config.json -printf '%h\n' 2>/dev/null || true
             done; } | sort | tail -1)
[ -n "$ADAPTER" ] || { say "no adapter saved"; exit 1; }
say "phase 3: adapter $ADAPTER; scoring on QuixBugs"
TASK_SOURCE=quixbugs QUIXBUGS="$SCRATCH/QuixBugs-master" N_TASKS="${EVAL_TASKS:-28}" MAX_TURNS=8 \
  NATIVE=0 ADAPTER="$ADAPTER" MODEL="$MODEL" SEED=1 \
  python "$HERE/jobs/run_real_eval.py" 2>&1 | grep -vE 'Warning|warn' | tail -40
