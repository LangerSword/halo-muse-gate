#!/usr/bin/env bash
# The gate, run INSIDE an HF Jobs container (no docker: the job container is the box).
#
#   bash jobs/gate_in_job.sh probe
#   bash jobs/gate_in_job.sh train
#
# Launched from the laptop with (see README, "Run the gate on HF Jobs"):
#   hf jobs run --flavor h200 --secrets HF_TOKEN \
#     public.ecr.aws/whitecircle/halo:hopper \
#     bash -lc 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work &&
#               bash /work/jobs/gate_in_job.sh probe'
#
# Differences from gate.sh: no docker, no --gpus, and the repo comes from GitHub
# (the published version) instead of a local checkout.
set -euo pipefail

MODE="${1:-probe}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

HALO_DIR="${HALO_DIR:-}"
SCRATCH="${SCRATCH:-/scratch}"
HALO_DIR="${HALO_DIR:-$SCRATCH/halo}"   # not /workspace: the job container already has one
TAG="${TAG:-1.3.0}"
MODEL="${MODEL:-meta-models/Muse-Glimmer-30B}"

say() { printf '\n[gate] %s\n' "$*"; }
die() { printf '\n[gate] FAIL: %s\n' "$*" >&2; exit 1; }

mkdir -p "$SCRATCH"/{hf,hf/datasets,tmp}
export HF_HOME="$SCRATCH/hf" HF_DATASETS_CACHE="$SCRATCH/hf/datasets" TMPDIR="$SCRATCH/tmp"
export HALO_DATA_ROOT="$SCRATCH"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader || die "no GPU in this job"

if [ ! -d "$HALO_DIR/.git" ]; then
  say "cloning halo @ v$TAG -> $HALO_DIR"
  git clone --depth 1 --branch "v$TAG" https://github.com/whitecircle/halo "$HALO_DIR" \
    || git clone --depth 1 https://github.com/whitecircle/halo "$HALO_DIR"
fi

# Halo runs from the repo root, and `dataset` can only be set in the YAML.
mkdir -p "$HALO_DIR/gate"
cp -r "$HERE/configs" "$HERE/data" "$HALO_DIR/gate/"

cd "$HALO_DIR"

if [ "$MODE" = probe ]; then
  say "probing $MODEL (config only, no weights)"
  python "$HERE/probe.py" --model "$MODEL"
  exit $?
fi

[ "$MODE" = train ] || die "usage: gate_in_job.sh [probe|train]"

say "6-step LoRA on $MODEL (~55.7 GB download on first run)"
set +e
halo launch sft gate/configs/muse-glimmer-lora-smoke.yaml 2>&1 | tee /tmp/gate-train.log
RC=${PIPESTATUS[0]}
set -e

LOG="$HALO_DIR/checkpoints/muse-glimmer-lora-smoke/log/run.log"
say "exit=$RC"
[ -f "$LOG" ] && { say "last 25 log lines"; tail -25 "$LOG"; }

if [ "$RC" -eq 0 ]; then
  say "OUTCOME 1 - trains. Generic path accepts muse_glimmer."
elif grep -qiE 'not a valid model|Unrecognized|does not support|unsupported model|requires trust_remote_code' /tmp/gate-train.log "$LOG" 2>/dev/null; then
  say "OUTCOME 2 - architecture refused. THAT IS THE SUBMISSION."
elif grep -qi 'out of memory' /tmp/gate-train.log "$LOG" 2>/dev/null; then
  say "OUTCOME 3 - OOM at 30B bf16."
else
  say "unknown failure - read /tmp/gate-train.log or $LOG"
  exit 1
fi
