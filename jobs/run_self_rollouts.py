#!/usr/bin/env python3
"""Phase 1 of expert iteration: sample rollouts with the current adapter and keep the
trajectories the grader accepts.

    ADAPTER=LangerSword/muse-glimmer-recovery-adapter python jobs/run_self_rollouts.py

Writes $SCRATCH/self-rows.jsonl (one SFT row per accepted trajectory) and prints the
acceptance rate. Sampling uses temperature so the episodes differ; the grader, not the
model, decides which ones are kept.
"""
from __future__ import annotations

import json
import os
import sys

import torch
from peft import PeftModel
from transformers import AutoModelForImageTextToText, AutoTokenizer

sys.path.insert(0, "/work")
from agentenv import run_episode                                      # noqa: E402
from agentenv.data import to_row, row_hash                            # noqa: E402
from agentenv.model_policy import ModelPolicy                        # noqa: E402
from agentenv.task_library import EVERY_TASK                         # noqa: E402
from agentenv.task_library_extra import EXTRA_TASKS                   # noqa: E402

BASE = os.environ.get("MODEL", "meta-models/Muse-Glimmer-30B")
ADAPTER = os.environ.get("ADAPTER", "")
TEST_REPOS = tuple(os.environ.get("TEST_REPOS", "search-svc").split(","))
N_TASKS = int(os.environ.get("N_TASKS", "20"))
K = int(os.environ.get("K", "2"))
MAX_TURNS = int(os.environ.get("MAX_TURNS", "10"))
MAX_NEW = int(os.environ.get("MAX_NEW", "512"))
OUT = os.environ.get("OUT", "/scratch/self-rows.jsonl")


class SamplingClient:
    """Same as the eval client, but samples, so the rollouts differ from each other."""

    def __init__(self, model, tok, temperature: float = 0.8) -> None:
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

    # Never sample from a held-out repo: that would leak the eval into training.
    tasks = [t for t in EVERY_TASK + EXTRA_TASKS if t.repo not in TEST_REPOS][:N_TASKS]
    print(f"sampling {K} rollouts on {len(tasks)} training tasks", flush=True)

    seen: set[str] = set()
    rows, sampled, accepted = [], 0, 0
    for task in tasks:
        for _ in range(K):
            client = SamplingClient(model, tok)
            r = run_episode(task, ModelPolicy(client, task), max_turns=MAX_TURNS)
            sampled += 1
            if not r.success:
                continue
            row = to_row(task, r, "self")
            h = row_hash(row)
            if h in seen:
                continue
            seen.add(h)
            rows.append(row)
            accepted += 1
        print(f"  {task.id:18} accepted so far {accepted}/{sampled}", flush=True)

    with open(OUT, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    print(f"acceptance {accepted}/{sampled} = {accepted / max(1, sampled):.1%} -> {OUT}", flush=True)
    return 0 if rows else 3


if __name__ == "__main__":
    raise SystemExit(main())
