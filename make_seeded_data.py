#!/usr/bin/env python3
"""Write seeded shuffles of the training split, for a multi-seed evaluation.

    python3 make_seeded_data.py [--seeds 1 2 3]

Each file is the same rows in a different order, so a run differs only in the order
the optimiser sees them. That is the cheapest honest source of run-to-run variation
when the decoder is greedy.
"""
import argparse
import json
import random


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data/generated/train.jsonl")
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    args = ap.parse_args()

    rows = [line for line in open(args.src, encoding="utf-8") if line.strip()]
    for seed in args.seeds:
        shuffled = list(rows)
        random.Random(seed).shuffle(shuffled)
        out = args.src.replace("train.jsonl", f"train.seed{seed}.jsonl")
        with open(out, "w", encoding="utf-8") as fh:
            fh.writelines(shuffled)
        print(f"seed {seed}: {len(shuffled)} rows -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
