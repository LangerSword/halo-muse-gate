#!/usr/bin/env python3
"""Rewrite generated SFT rows into Muse Glimmer's native ATEM text format.

    python3 make_native_data.py --src data/generated/train.jsonl --out data/generated/train.native.jsonl

Each structured row has assistant tool calls and tool results. The chat template
renders those as ATEM blocks and <tool_output> turns, so training on the rewritten
rows teaches the format the model was pretrained on.
"""
import argparse
import json
import os

from agentenv.native import to_native_messages


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data/generated/train.jsonl")
    ap.add_argument("--out", default="data/generated/train.native.jsonl")
    args = ap.parse_args()

    kept = 0
    with open(args.src, encoding="utf-8") as fh, open(args.out, "w", encoding="utf-8") as out:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            msgs = to_native_messages(row["messages"])
            if msgs[-1]["role"] != "assistant":
                continue
            row["prompt"] = msgs
            row["native"] = True
            out.write(json.dumps(row) + "\n")
            kept += 1
    print(f"wrote {kept} native rows -> {args.out} ({os.path.getsize(args.out) // 1024} KiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
