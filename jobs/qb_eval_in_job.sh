#!/usr/bin/env bash
# One H200 job: evaluate the PUBLISHED adapter on QuixBugs, an external benchmark.
#
# No training here: the adapter comes from the Hub, so the job is a download plus
# inference (roughly 15-20 minutes, about $1.5-2).
#
#   hf jobs run --detach --flavor h200 --name halo-qb \
#     public.ecr.aws/whitecircle/halo:hopper \
#     bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work &&
#               bash /work/jobs/qb_eval_in_job.sh'
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRATCH="${SCRATCH:-/scratch}"
MODEL="${MODEL:-meta-models/Muse-Glimmer-30B}"
ADAPTER="${ADAPTER:-LangerSword/muse-glimmer-recovery-adapter}"
QB_NAMES="${QB_NAMES:-bucketsort find_in_sorted flatten gcd get_factors hanoi is_valid_parenthesization kheapsort knapsack kth lcs_length levenshtein lis longest_common_subsequence max_sublist_sum mergesort next_palindrome next_permutation pascal possible_change powerset quicksort rpn_eval shunting_yard sieve subsequences to_base wrap}"
N_TASKS="${N_TASKS:-28}"

say() { printf '\n[qb] %s\n' "$*"; }

mkdir -p "$SCRATCH"/{hf,tmp}
export HF_HOME="$SCRATCH/hf" TMPDIR="$SCRATCH/tmp"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

say "installing pytest (the QuixBugs tests use it)"
pip install -q pytest 2>&1 | tail -1 || true

if [ ! -d "$SCRATCH/QuixBugs-master" ]; then
  say "fetching QuixBugs"
  curl -sL -o "$SCRATCH/qb.tar.gz" https://github.com/jkoppel/QuixBugs/archive/refs/heads/master.tar.gz
  tar xzf "$SCRATCH/qb.tar.gz" -C "$SCRATCH"
fi

say "evaluating base vs the published adapter on QuixBugs"
TASK_SOURCE=quixbugs QUIXBUGS="$SCRATCH/QuixBugs-master" QB_NAMES="$QB_NAMES" N_TASKS="$N_TASKS" \
  ADAPTER="$ADAPTER" MODEL="$MODEL" \
  python "$HERE/jobs/run_real_eval.py" 2>&1 | grep -vE 'Warning|warn' | tail -60
