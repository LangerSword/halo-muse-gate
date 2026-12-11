#!/usr/bin/env python3
"""How long are the training rows really? Silent truncation at max_length?

    .venv/bin/python scripts/check_row_lengths.py

Halo trains with max_length (2048 in our config). A row longer than that is cut, and the
model learns from a truncated transcript, usually one that ends mid-observation. This
counts the rows that would be cut, using the same chat template the trainer uses.
"""
import glob
import json

from transformers import AutoTokenizer

MAX_LEN = 2048
tok = AutoTokenizer.from_pretrained("meta-models/Muse-Glimmer-30B")

rows = []
for path in sorted(glob.glob("data/generated/train.seed*.jsonl"))[:1] or ["data/generated/train.jsonl"]:
    rows += [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]

lengths = []
for r in rows:
    text = tok.apply_chat_template(r["prompt"], tokenize=False)
    lengths.append(len(tok(text, add_special_tokens=False)["input_ids"]))

lengths.sort()
n = len(lengths)
over = sum(1 for x in lengths if x > MAX_LEN)
print(f"{n} rows from {path}")
print(f"  min {lengths[0]}  p50 {lengths[n // 2]}  p90 {lengths[int(n * .9)]}  "
      f"p99 {lengths[int(n * .99)]}  max {lengths[-1]}")
print(f"  over max_length {MAX_LEN}: {over} rows ({100 * over / n:.0f}%)")
if over:
    print("  => those rows are truncated in training; raise max_length or shorten observations")
