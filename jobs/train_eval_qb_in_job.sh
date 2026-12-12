#!/usr/bin/env bash
# One H200 job: train a 200-step adapter, then score it on the 28 QuixBugs programs
# against the base model, so the number is directly comparable to the 10/28 the
# 60-step adapter got.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRATCH="${SCRATCH:-/scratch}"
HALO_DIR="${HALO_DIR:-}"
[ -d /workspace/halo/.git ] && [ -z "$HALO_DIR" ] && HALO_DIR=/workspace/halo
HALO_DIR="${HALO_DIR:-$SCRATCH/halo}"
MODEL="${MODEL:-meta-models/Muse-Glimmer-30B}"
CONFIG="${CONFIG:-muse-glimmer-sft-recovery-long.yaml}"
QB_NAMES="${QB_NAMES:-bucketsort find_in_sorted flatten gcd get_factors hanoi is_valid_parenthesization kheapsort knapsack kth lcs_length levenshtein lis longest_common_subsequence max_sublist_sum mergesort next_palindrome next_permutation pascal possible_change powerset quicksort rpn_eval shunting_yard sieve subsequences to_base wrap}"

say() { printf '\n[long] %s\n' "$*"; }

mkdir -p "$SCRATCH"/{hf,tmp}
export HF_HOME="$SCRATCH/hf" TMPDIR="$SCRATCH/tmp"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
[ -d "$HALO_DIR/.git" ] || git clone --depth 1 https://github.com/whitecircle/halo "$HALO_DIR"
pip install -q pytest 2>&1 | tail -1 || true

mkdir -p "$HALO_DIR/gate"
cp -r "$HERE/configs" "$HERE/data" "$HALO_DIR/gate/"
CFG="$HALO_DIR/gate/configs/$CONFIG"
sed -i "s|\./gate/data/|$HALO_DIR/gate/data/|" "$CFG"
# MIXED=1 trains on the external rows plus ours (the held-out benchmark stays out).
if [ "${MIXED:-0}" = 1 ]; then
  sed -i "s|train\(\.seed[0-9]*\)\?\.jsonl|mixed.jsonl|" "$CFG"
fi

if [ ! -d "$SCRATCH/QuixBugs-master" ]; then
  say "fetching QuixBugs"
  curl -sL -o "$SCRATCH/qb.tar.gz" https://github.com/jkoppel/QuixBugs/archive/refs/heads/master.tar.gz
  tar xzf "$SCRATCH/qb.tar.gz" -C "$SCRATCH"
fi

cd "$HALO_DIR"
say "training 200 steps"
halo launch sft "$CFG" 2>&1 | tail -4

ADAPTER=$( { for d in "$HALO_DIR" /workspace; do
               find "$d/$(awk '/^output_dir:/{print $2}' "$CFG")" -name adapter_config.json -printf '%h\n' 2>/dev/null || true
             done; } | sort | tail -1)
# Fallback: search the whole filesystem for this run's checkpoint name.
[ -n "$ADAPTER" ] || {
  ADAPTER=$(find / -path "*$(basename "$(awk '/^output_dir:/{print $2}' "$CFG")")*" -name adapter_config.json -printf '%h\n' 2>/dev/null | sort | tail -1 || true)
}
[ -n "$ADAPTER" ] || { say "no adapter saved"; exit 1; }
say "adapter: $ADAPTER"

say "scoring on QuixBugs (base and the 200-step adapter)"
TASK_SOURCE=quixbugs QUIXBUGS="$SCRATCH/QuixBugs-master" QB_NAMES="$QB_NAMES" N_TASKS="${N_TASKS:-28}" \
  MAX_TURNS="${MAX_TURNS:-16}" NATIVE="${NATIVE:-0}" ADAPTER="$ADAPTER" MODEL="$MODEL" \
  python "$HERE/jobs/run_real_eval.py" 2>&1 | grep -vE 'Warning|warn' | tail -40
