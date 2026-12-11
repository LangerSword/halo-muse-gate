#!/usr/bin/env python3
"""Which modules actually got LoRA weights in the published adapter?

Reads the adapter_model.safetensors from the local HF cache and groups its tensor
names. A configured target that never bound simply has no tensors here.
"""
import collections
import glob
import re

from safetensors import safe_open

paths = glob.glob(
    "/home/lakshaya/.cache/huggingface/hub/models--*angerSword--muse-glimmer-recovery-adapter/"
    "snapshots/*/adapter_model.safetensors")
if not paths:
    raise SystemExit("adapter not in the local cache; run: hf download LangerSword/muse-glimmer-recovery-adapter")

with safe_open(paths[0], framework="pt") as f:
    keys = list(f.keys())

mods = collections.Counter()
layers = set()
for k in keys:
    m = re.search(r"\.(\w+_proj)\.lora_[AB]\.weight$", k)
    if m:
        mods[m.group(1)] += 1
    lm = re.search(r"layers\.(\d+)\.", k)
    if lm:
        layers.add(int(lm.group(1)))

print(f"{len(keys)} tensors in {paths[0].split('/')[-3]}")
for name, count in sorted(mods.items()):
    print(f"  {name:10} {count:3} tensors")
print(f"layers touched: {len(layers)} ({min(layers)}..{max(layers)})" if layers else "no layers parsed")
