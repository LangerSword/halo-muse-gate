#!/usr/bin/env bash
# Does SMPO work at all with our config shape, or does it only fail on the 30B?
# Runs 2 steps on a 0.5B model with the same dataset and the same keys.
# A pass means the 30B failure is memory; a failure prints the real config error.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRATCH="${SCRATCH:-/scratch}"
HALO_DIR="${HALO_DIR:-}"
[ -d /workspace/halo/.git ] && [ -z "$HALO_DIR" ] && HALO_DIR=/workspace/halo
HALO_DIR="${HALO_DIR:-$SCRATCH/halo}"

say() { printf '\n[smoke] %s\n' "$*"; }
export HF_HOME="$SCRATCH/hf" TMPDIR="$SCRATCH/tmp"
export HALO_DATASET_NUM_PROC=1      # the dataset-map Manager dies in this container
mkdir -p "$SCRATCH"/{hf,tmp}

[ -d "$HALO_DIR/.git" ] || git clone --depth 1 https://github.com/whitecircle/halo "$HALO_DIR"
mkdir -p "$HALO_DIR/gate/data/pref"
cp "$SCRATCH/pref/train.jsonl" "$HALO_DIR/gate/data/pref/train.jsonl"

cat > "$HALO_DIR/gate/configs/smpo-tiny.yaml" <<YAML
model_name_or_path: Qwen/Qwen2.5-0.5B-Instruct
attn_implementation: sdpa
dataset:
- $HALO_DIR/gate/data/pref/train.jsonl
test_size: 0.2
beta: 0.1
target_margin: 0.4
initial_margin: 0.2
chosen_sft_ratio: 0.75
loss_type: smooth_lower_bound
per_device_train_batch_size: 1
gradient_accumulation_steps: 1
max_steps: 2
learning_rate: 5.0e-06
lr_scheduler_type: cosine
warmup_steps: 1
max_length: 512
max_prompt_length: 384
output_dir: checkpoints/smpo-tiny
save_strategy: "no"
eval_strategy: "no"
logging_steps: 1
report_to: none
dataloader_num_workers: 0
preprocessing_num_workers: 1
use_peft: false
YAML

cd "$HALO_DIR"
say "2 SMPO steps on a 0.5B model with the same data and keys"
set +e
halo launch smpo gate/configs/smpo-tiny.yaml 2>&1 | tail -25
RC=${PIPESTATUS[0]}
set -e
say "exit=$RC"
