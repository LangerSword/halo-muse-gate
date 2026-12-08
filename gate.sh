#!/usr/bin/env bash
# Gate: can Halo post-train Meta Muse Glimmer 30B?
#
#   bash gate.sh probe    # arch/config probe, no weights, ~5 min
#   bash gate.sh train    # 6 LoRA steps, downloads 55.7 GB, ~90 min
#
# Run on a GPU host. The laptop cannot do this (8 GB VRAM, 14 GB RAM).
set -euo pipefail

MODE="${1:-probe}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

HALO_DIR="${HALO_DIR:-$HOME/halo}"
SCRATCH="${SCRATCH:-$HOME/halo-scratch}"
IMAGE="${IMAGE:-halo:hopper}"          # halo:blackwell on B200/B300
SRC_IMAGE="public.ecr.aws/whitecircle/${IMAGE#halo:}"
TAG="${TAG:-1.3.0}"                    # pin repo + image to one release
MODEL="${MODEL:-meta-models/Muse-Glimmer-30B}"

say() { printf '\n[gate] %s\n' "$*"; }
die() { printf '\n[gate] FAIL: %s\n' "$*" >&2; exit 1; }

# --- preflight -------------------------------------------------------------
command -v docker >/dev/null || die "docker not installed"
docker info >/dev/null 2>&1 || die "docker daemon unreachable (needs root or docker group)"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null \
  || die "no NVIDIA driver visible"
if ! docker info --format '{{json .Runtimes}}' 2>/dev/null | grep -q nvidia; then
  say "WARNING: docker has no 'nvidia' runtime. Install nvidia-container-toolkit,"
  say "         or every run below fails at --gpus all."
fi

mkdir -p "$SCRATCH"/{hf,hf/datasets,tmp}

# --- repo at the pinned release -------------------------------------------
if [ ! -d "$HALO_DIR/.git" ]; then
  say "cloning halo @ $TAG -> $HALO_DIR"
  git clone --depth 1 --branch "v$TAG" https://github.com/whitecircle/halo "$HALO_DIR" \
    || git clone --depth 1 https://github.com/whitecircle/halo "$HALO_DIR"
fi

# Configs and data must live inside the repo checkout: Halo runs from the repo
# root, and `dataset` can only be set in the YAML, not overridden on the CLI.
mkdir -p "$HALO_DIR/gate"
cp -r "$HERE/configs" "$HERE/data" "$HALO_DIR/gate/"

# --- image ----------------------------------------------------------------
if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  say "pulling $SRC_IMAGE:$TAG (large, one time)"
  docker pull "$SRC_IMAGE:$TAG"
  docker tag "$SRC_IMAGE:$TAG" "$IMAGE"
fi

# --- .env -----------------------------------------------------------------
[ -f "$HALO_DIR/.env" ] || : > "$HALO_DIR/.env"
# Halo never reads .env itself; --env-file does. Add HF_TOKEN there if the
# checkpoint ever becomes gated (it is not, as of today).

DOCKER_ARGS=(
  --rm
  --gpus all
  --ipc=host
  --shm-size=32g
  --ulimit memlock=-1
  --ulimit stack=67108864
  --cap-add=SYS_PTRACE
  --env-file "$HALO_DIR/.env"
  -e "HF_HOME=$SCRATCH/hf"
  -e "HF_DATASETS_CACHE=$SCRATCH/hf/datasets"
  -e "TMPDIR=$SCRATCH/tmp"
  -e "HALO_DATA_ROOT=$SCRATCH"
  -e "PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True"
  -v "$HALO_DIR:/workspace"
  -v "$SCRATCH:$SCRATCH"
  -v "$HERE:$HERE:ro"
  -w /workspace
)

# --- probe ----------------------------------------------------------------
if [ "$MODE" = probe ]; then
  say "probing $MODEL (no weights downloaded)"
  docker run "${DOCKER_ARGS[@]}" "$IMAGE" \
    python "$HERE/probe.py" --model "$MODEL"
  exit 0
fi

# --- train ----------------------------------------------------------------
[ "$MODE" = train ] || die "usage: bash gate.sh [probe|train]"

say "6-step LoRA on $MODEL — ~55.7 GB download on first run"
set +e
docker run "${DOCKER_ARGS[@]}" "$IMAGE" bash -lc "
  set -o pipefail
  halo launch sft gate/configs/muse-glimmer-lora-smoke.yaml 2>&1 | tee /tmp/gate-train.log
  exit \${PIPESTATUS[0]}
"
RC=$?
set -e

LOG="$HALO_DIR/checkpoints/muse-glimmer-lora-smoke/log/run.log"
say "exit=$RC"
[ -f "$LOG" ] && { say "last 25 log lines"; tail -25 "$LOG"; }

if [ "$RC" -eq 0 ]; then
  say "OUTCOME 1 — trains. Generic path accepts muse_glimmer."
  say "next: scale to a real run, then the eval harness"
elif grep -qiE 'not a valid model|Unrecognized|does not support|unsupported model|requires trust_remote_code' /tmp/gate-train.log "$LOG" 2>/dev/null; then
  say "OUTCOME 2 — architecture refused. THAT IS THE SUBMISSION."
  say "next: write halo/model_loading/<family> wrapper, register, rerun probe"
elif grep -qi 'out of memory' /tmp/gate-train.log "$LOG" 2>/dev/null; then
  say "OUTCOME 3 — OOM at 30B bf16."
  say "next: --use_peft qlora / smaller max_length / 8×H100 FSDP"
else
  say "unknown failure — read /tmp/gate-train.log inside the container, or $LOG"
  exit 1
fi