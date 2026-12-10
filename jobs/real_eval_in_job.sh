#!/usr/bin/env bash
# One H200 job: train one adapter on our data, then evaluate it on REAL tasks cut
# from gitone's history.
#
# The Halo image is a Python ML container with no Node, so this installs a pinned
# Node, clones gitone and installs its dependencies, and only then runs the eval.
#
#   hf jobs run --detach --flavor h200 --name halo-real \
#     public.ecr.aws/whitecircle/halo:hopper \
#     bash -c 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work &&
#               bash /work/jobs/real_eval_in_job.sh'
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRATCH="${SCRATCH:-/scratch}"
HALO_DIR="${HALO_DIR:-}"
[ -d /workspace/halo/.git ] && [ -z "$HALO_DIR" ] && HALO_DIR=/workspace/halo
HALO_DIR="${HALO_DIR:-$SCRATCH/halo}"
MODEL="${MODEL:-meta-models/Muse-Glimmer-30B}"
NODE_VER="${NODE_VER:-v22.14.0}"
GITONE_REPO="${GITONE_REPO:-https://github.com/LangerSword/gitone}"
N_TASKS="${N_TASKS:-4}"

say() { printf '\n[real] %s\n' "$*"; }

mkdir -p "$SCRATCH"/{hf,hf/datasets,tmp}
export HF_HOME="$SCRATCH/hf" HF_DATASETS_CACHE="$SCRATCH/hf/datasets" TMPDIR="$SCRATCH/tmp"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

# --- Node, only if the image has none ---------------------------------------
if ! command -v node >/dev/null; then
  say "installing Node $NODE_VER (the Halo image has no Node)"
  curl -fsSL "https://nodejs.org/dist/$NODE_VER/node-$NODE_VER-linux-x64.tar.xz" -o /tmp/node.tar.xz
  mkdir -p /opt && tar -xJf /tmp/node.tar.xz -C /opt
  export PATH="/opt/node-$NODE_VER-linux-x64/bin:$PATH"
fi
node --version && npm --version

# --- gitone and its dependencies ------------------------------------------
GITONE="$SCRATCH/gitone"
if [ ! -d "$GITONE/.git" ]; then
  say "cloning gitone"
  git clone --depth 50 "$GITONE_REPO" "$GITONE"
fi
cd "$GITONE"
[ -d node_modules ] || { say "npm ci (several minutes)"; npm ci --no-audit --no-fund; }

# --- Halo checkout --------------------------------------------------------
[ -d "$HALO_DIR/.git" ] || git clone --depth 1 https://github.com/whitecircle/halo "$HALO_DIR"

mkdir -p "$HALO_DIR/gate"
cp -r "$HERE/configs" "$HERE/data" "$HALO_DIR/gate/"
CFG="$HALO_DIR/gate/configs/muse-glimmer-sft-recovery.yaml"
sed -i "s|\./gate/data/|$HALO_DIR/gate/data/|" "$CFG"
sed -i "s|train\(\.seed[0-9]*\)\?\.jsonl|train.seed1.jsonl|" "$CFG"
sed -i "s|^output_dir:.*|output_dir: checkpoints/muse-real-seed1|" "$CFG"

cd "$HALO_DIR"
say "training one adapter (60 steps) for the real-task eval"
halo launch sft "$CFG" 2>&1 | tail -3

ADAPTER=$( { for d in "$HALO_DIR" /workspace; do
               find "$d/checkpoints/muse-real-seed1" -name adapter_config.json -printf '%h\n' 2>/dev/null || true
             done; } | sort | tail -1)
[ -n "$ADAPTER" ] || { say "no adapter saved"; exit 1; }
say "adapter: $ADAPTER"

say "evaluating on real gitone tasks (faults forced)"
ADAPTER="$ADAPTER" MODEL="$MODEL" GITONE="$GITONE" N_TASKS="$N_TASKS" \
  python "$HERE/jobs/run_real_eval.py" 2>&1 | grep -vE 'Warning|warn' | tail -60
