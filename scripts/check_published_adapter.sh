#!/usr/bin/env bash
# What is actually in the published adapter repo? Weights or just metadata?
set -uo pipefail
D=$(ls -d ~/.cache/huggingface/hub/models--LangerSword--muse-glimmer-recovery-adapter/snapshots/*/ 2>/dev/null | tail -1)
echo "snapshot: $D"
ls -la "$D" 2>/dev/null | tail -n +2
echo
echo "adapter_config target_modules:"
grep -A12 target_modules "$D/adapter_config.json" 2>/dev/null | head -14 || echo "  (no adapter_config.json)"
