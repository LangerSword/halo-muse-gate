#!/usr/bin/env bash
# Expert iteration in one H200 job:
#   1. sample rollouts with the published adapter and keep what the grader accepts
#   2. add those rows to the training set and retrain briefly
#   3. score the new adapter on QuixBugs against the base model
#
#   hf jobs run --detach --timeout 5400 --flavor h200 --name halo-self \
#     public.ecr.aws/whitecircle/halo:hopper \
#     bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work &&
#               bash /work/jobs/self_improve_in_job.sh'
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRATCH="${SCRATCH:-/scratch}"
HALO_DIR="${HALO_DIR:-}"
[ -d /workspace/halo/.git ] && [ -z "$HALO_DIR" ] && HALO_DIR=/workspace/halo
HALO_DIR="${HALO_DIR:-$SCRATCH/halo}"
MODEL="${MODEL:-meta-models/Muse-Glimmer-30B}"
ADAPTER_IN="${ADAPTER_IN:-LangerSword/muse-glimmer-recovery-adapter}"
ADAPTER_REPO="${ADAPTER_REPO:-LangerSword/muse-glimmer-recovery-adapter}"
CONFIG=muse-glimmer-sft-self.yaml

say() { printf '\n[self] %s\n' "$*"; }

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

if [ ! -d "$SCRATCH/QuixBugs-master" ]; then
  curl -sL -o "$SCRATCH/qb.tar.gz" https://github.com/jkoppel/QuixBugs/archive/refs/heads/master.tar.gz
  tar xzf "$SCRATCH/qb.tar.gz" -C "$SCRATCH"
fi

cd "$HALO_DIR"
say "phase 1: sampling rollouts from $ADAPTER_IN"
set +e
ADAPTER="$ADAPTER_IN" MODEL="$MODEL" OUT="$SCRATCH/self-rows.jsonl" \
  python "$HERE/jobs/run_self_rollouts.py" 2>&1 | grep -vE 'Warning|warn' | tail -12
RC=${PIPESTATUS[0]}
set -e
if [ "$RC" -ne 0 ] || [ ! -s "$SCRATCH/self-rows.jsonl" ]; then
  say "no accepted rollouts (rc=$RC) - nothing to learn from, stopping"
  exit 3
fi

say "phase 2: retraining on the original rows plus the self-generated ones"
cat "$HALO_DIR/gate/data/generated/train.jsonl" "$SCRATCH/self-rows.jsonl" \
  > "$HALO_DIR/gate/data/generated/train.self.jsonl"
wc -l "$HALO_DIR/gate/data/generated/train.self.jsonl"
halo launch sft "$CFG" 2>&1 | tail -3

ADAPTER=$( { for d in "$HALO_DIR" /workspace; do
               find "$d/checkpoints/muse-recovery-self" -name adapter_config.json -printf '%h\n' 2>/dev/null || true
             done; } | sort | tail -1)
[ -n "$ADAPTER" ] || { say "no adapter saved"; exit 1; }
say "phase 3: adapter $ADAPTER; scoring on QuixBugs"
TASK_SOURCE=quixbugs QUIXBUGS="$SCRATCH/QuixBugs-master" N_TASKS="${N_TASKS:-28}" MAX_TURNS=8 \
  NATIVE=0 ADAPTER="$ADAPTER" MODEL="$MODEL" SEED=1 \
  python "$HERE/jobs/run_real_eval.py" 2>&1 | grep -vE 'Warning|warn' | tee /tmp/self-eval.log | tail -40

# Publish only if the new adapter is at least as good as the one already on the Hub
# (v1 solved 10 of 28). A measured artifact is not replaced by a worse one.
if [ "${PUBLISH:-0}" = 1 ]; then
  SOLVED=$(grep -E '^FINAL' /tmp/self-eval.log | tail -1 | sed 's/^FINAL //' \
    | python3 -c 'import json,sys; d=json.load(sys.stdin); print(round(d["tuned"]["success_rate"]*d["tuned"]["episodes"]))')
  say "result: $SOLVED solved (v1: 10)"
  if [ "$SOLVED" -ge "${PUBLISH_MIN:-10}" ]; then
    cp "$HERE/model_card.new.md" "$ADAPTER/README.md"
    sed -i "s|<!-- QUIXBUGS -->|$SOLVED/28|" "$ADAPTER/README.md"
    say "uploading the better adapter to $ADAPTER_REPO"
    hf upload "$ADAPTER_REPO" "$ADAPTER" . --repo-type model 2>&1 | tail -2
    say "published: https://huggingface.co/$ADAPTER_REPO"
  else
    say "not publishing: $SOLVED is below the threshold"
  fi
fi
