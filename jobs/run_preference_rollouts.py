#!/usr/bin/env python3
"""Generate SMPO/DPO preference pairs from the adapter's own rollouts.

    ADAPTER=LangerSword/muse-glimmer-recovery-adapter K=3 N_TASKS=24 \
        python jobs/run_preference_rollouts.py

Sampling is temperature-based so the rollouts differ; the grader decides which one is
`chosen`. Pairs come from the first divergence of a successful and a failed rollout of
the same task, so the prompt is shared context and the two completions are competing
decisions on it. Held-out repositories are never sampled from.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import replace
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForImageTextToText, AutoTokenizer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agentenv import run_episode                                       # noqa: E402
from agentenv.faults import Fault                                      # noqa: E402
from agentenv.model_policy import ModelPolicy                         # noqa: E402
from agentenv.preferences import pairs_from_results                   # noqa: E402
from agentenv.task_library import EVERY_TASK                          # noqa: E402
from agentenv.task_library_extra import EXTRA_TASKS                    # noqa: E402

BASE = os.environ.get("MODEL", "meta-models/Muse-Glimmer-30B")
ADAPTER = os.environ.get("ADAPTER", "")
TEST_REPOS = tuple(os.environ.get("TEST_REPOS", "search-svc").split(","))
N_TASKS = int(os.environ.get("N_TASKS", "24"))
K = int(os.environ.get("K", "3"))
MAX_TURNS = int(os.environ.get("MAX_TURNS", "10"))
MAX_NEW = int(os.environ.get("MAX_NEW", "512"))
OUT = os.environ.get("OUT", "/scratch/pref/train.jsonl")
# The adapter rarely fails on the tasks it trained on, and a pair needs one success and
# one failure. Forcing two faults per episode creates the failures honestly (they are
# real infrastructure faults, and the grader still decides who wins).
FORCE_FAULTS = os.environ.get("FORCE_FAULTS", "1") == "1"
FORCED = (Fault("write_file", 1, "permission_denied"), Fault("run_tests", 1, "timeout"))


class SamplingClient:
    """Greedy would give identical rollouts; sample so the pairs differ."""

    def __init__(self, model, tok, temperature: float = 0.9) -> None:
        self.model, self.tok = model, tok
        self.device = next(model.parameters()).device
        self.temperature = temperature

    def __call__(self, messages: list[dict]) -> str:
        text = self.tok.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
        ids = self.tok(text, return_tensors="pt", truncation=True, max_length=4096).to(self.device)
        with torch.no_grad():
            out = self.model.generate(**ids, max_new_tokens=MAX_NEW, do_sample=True,
                                      temperature=self.temperature, top_p=0.95,
                                      pad_token_id=self.tok.pad_token_id or self.tok.eos_token_id)
        return self.tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)


def main() -> int:
    tok = AutoTokenizer.from_pretrained(BASE)
    print(f"loading {BASE} (bf16) ...", flush=True)
    model = AutoModelForImageTextToText.from_pretrained(BASE, dtype=torch.bfloat16, device_map="cuda")
    model.eval()
    if ADAPTER:
        print(f"loading adapter {ADAPTER}", flush=True)
        model = PeftModel.from_pretrained(model, ADAPTER)
        model.eval()

    tasks = [t for t in EVERY_TASK + EXTRA_TASKS if t.repo not in TEST_REPOS][:N_TASKS]
    if FORCE_FAULTS:
        tasks = [replace(t, faults=FORCED) for t in tasks]
    print(f"sampling {K} rollouts on {len(tasks)} tasks (faults forced: {FORCE_FAULTS})", flush=True)

    rows, oks, fails = [], 0, 0
    for task in tasks:
        results = []
        for _ in range(K):
            r = run_episode(task, ModelPolicy(SamplingClient(model, tok), task), max_turns=MAX_TURNS)
            results.append(r)
            oks += r.success
            fails += not r.success
        pairs = pairs_from_results(task, results)
        rows += pairs
        print(f"  {task.id:18} pairs so far {len(rows):3}  (ok {oks} / fail {fails})", flush=True)

    Path(OUT).parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    print(f"{len(rows)} preference pairs -> {OUT}", flush=True)
    return 0 if rows else 3


if __name__ == "__main__":
    raise SystemExit(main())
