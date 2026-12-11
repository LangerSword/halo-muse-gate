#!/usr/bin/env python3
"""Convert public tool-use datasets into Halo SFT rows, decontaminated against an eval.

    python3 make_external_data.py --src apigen --out data/generated/external.jsonl

Unlike make_data.py, these rows are NOT replayed in our environment, because the tools
in them are not ours. They teach general tool-call shape, so they are kept in a separate
labelled file and only mixed into the training split. Each row records its source.

Contamination check: an 8-word shingle that appears in any QuixBugs program (or its
test) disqualifies the row. The competition terms require train and eval not to overlap.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
from pathlib import Path

QB_ROOT = Path.home() / ".hermes/cache/scratch/quixbugs/QuixBugs-master"
PROTOCOL = (
    "You are an assistant that can call tools. Tools take JSON arguments and return an "
    "observation. Call a tool by replying with exactly one JSON object: "
    '{"tool": name, "args": {...}}. When the task is complete, reply {"finish": true}.'
)
MAX_CHARS = 12000
SHINGLE = 8


def shingles(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9_]+", text.lower())
    return {" ".join(words[i:i + SHINGLE]) for i in range(len(words) - SHINGLE + 1)}


def eval_shingles() -> set[str]:
    bad: set[str] = set()
    if not QB_ROOT.is_dir():
        return bad
    for p in list(QB_ROOT.glob("python_programs/*.py")) + list(QB_ROOT.glob("correct_python_programs/*.py")):
        bad |= shingles(p.read_text(encoding="utf-8", errors="ignore"))
    return bad


def apigen_rows(path: Path, drop_text: bool = False):
    """ShareGPT-style turns: human, gpt, function_call, observation."""
    for conv in json.load(open(path, encoding="utf-8")):
        msgs = [{"role": "system", "content": PROTOCOL}]
        last_tool = ""
        ok = True
        calls = 0
        for turn in conv.get("conversations", []):
            who, val = turn.get("from"), (turn.get("value") or "")
            if who == "human":
                msgs.append({"role": "user", "content": val})
            elif who == "gpt":
                if drop_text:
                    continue        # prose commentary between calls; keep the skeleton
                msgs.append({"role": "assistant", "content": val})
            elif who == "function_call":
                try:
                    d = json.loads(val)
                except json.JSONDecodeError:
                    d = {"name": val.strip(), "arguments": {}}
                last_tool = d.get("name", "")
                calls += 1
                msgs.append({"role": "assistant",
                             "content": json.dumps({"tool": last_tool, "args": d.get("arguments", {})},
                                                   sort_keys=True)})
            elif who == "observation":
                msgs.append({"role": "user", "content": f"TOOL {last_tool} -> {val}"})
            else:
                ok = False
        if ok and calls:
            yield msgs


def clean_for_halo(msgs: list[dict], strict: bool = False) -> list[dict] | None:
    """Role-alternation that Halo's chat template accepts: system, then user/assistant."""
    out = [msgs[0]]
    for m in msgs[1:]:
        if out[-1]["role"] == m["role"] == "user":
            out[-1] = {"role": "user", "content": out[-1]["content"] + "\n" + m["content"]}
        else:
            out.append(m)
    if strict:
        # End on an assistant turn: many APIGen conversations finish on an observation,
        # which is not a training target.
        while len(out) > 1 and out[-1]["role"] == "user":
            out.pop()
    if out[-1]["role"] != "assistant":
        return None
    if strict:
        # Keep only rows whose assistant turns are one JSON tool call, like our protocol.
        for m in out:
            if m["role"] != "assistant":
                continue
            try:
                d = json.loads(m["content"])
            except json.JSONDecodeError:
                return None
            if not isinstance(d, dict) or "tool" not in d:
                return None
    if sum(len(m["content"]) for m in out) > MAX_CHARS:
        return None
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="apigen")
    ap.add_argument("--out", default="data/generated/external.jsonl")
    ap.add_argument("--limit", type=int, default=4000)
    ap.add_argument("--strict", action="store_true",
                    help="keep only rows whose assistant turns are one JSON tool call")
    args = ap.parse_args()

    if args.src == "apigen":
        hits = glob.glob(os.path.expanduser(
            "~/.cache/huggingface/hub/datasets--Salesforce--APIGen-MT-5k/snapshots/*/apigen-mt_5k.json"))
        if not hits:
            raise SystemExit("APIGen-MT not in the cache; run: hf download Salesforce/APIGen-MT-5k --repo-type dataset")
        rows = apigen_rows(Path(hits[0]), drop_text=args.strict)
    else:
        raise SystemExit(f"unknown source {args.src}")

    bad = eval_shingles()
    print(f"eval shingles: {len(bad)}")

    seen: set[str] = set()
    kept = dropped_len = dropped_dup = dropped_contam = 0
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        for msgs in rows:
            cleaned = clean_for_halo(msgs, strict=args.strict)
            if cleaned is None:
                dropped_len += 1
                continue
            text = "\n".join(m["content"] for m in cleaned)
            h = hashlib.sha256(text.encode()).hexdigest()[:16]
            if h in seen:
                dropped_dup += 1
                continue
            if bad & shingles(text):
                dropped_contam += 1
                continue
            seen.add(h)
            fh.write(json.dumps({"prompt": cleaned, "messages": cleaned, "source": args.src}) + "\n")
            kept += 1
            if kept >= args.limit:
                break
    print(f"kept {kept} -> {args.out}")
    print(f"  dropped: {dropped_len} unusable, {dropped_dup} duplicates, {dropped_contam} contaminated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
