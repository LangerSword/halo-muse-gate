#!/usr/bin/env python3
"""Eval one job: base model vs the LoRA adapter just trained, on the held-out repo.

Run inside the Halo image after training (jobs/eval_in_job.sh does both). The model is
loaded once and the adapter is toggled with PEFT's disable_adapter(), so the two arms
are the same weights, the same seed and the same prompts. Only the adapter differs.

    ADAPTER=/scratch/halo/checkpoints/.../checkpoint-20 python jobs/run_eval.py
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

# The repo root, wherever this checkout lives (the judges run it from the fork, not /work).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agentenv import run_episode, split_repos                      # noqa: E402
from agentenv.faults import Fault                                  # noqa: E402
from agentenv.model_policy import ModelPolicy                      # noqa: E402
from agentenv.task_library import ALL_TASKS                        # noqa: E402

BASE = os.environ.get("MODEL", "meta-models/Muse-Glimmer-30B")
ADAPTER = os.environ.get("ADAPTER", "")
SEED = int(os.environ.get("SEED", "0"))
TEST_REPOS = tuple(os.environ.get("TEST_REPOS", "search-svc").split(","))
MAX_TURNS = int(os.environ.get("MAX_TURNS", "20"))   # multi-bug tasks need many cycles
MAX_NEW = int(os.environ.get("MAX_NEW", "128"))

# Forced on every episode: the first write is refused, the first test run times out.
# Both are infrastructure faults, so a policy must retry rather than give up.
FORCED = (Fault("write_file", 1, "permission_denied"), Fault("run_tests", 1, "timeout"))


class LocalClient:
    """OpenAI-free client: generate with the loaded model, in-process."""

    def __init__(self, model, tok) -> None:
        self.model, self.tok = model, tok
        self.device = next(model.parameters()).device
        self.calls = 0

    def __call__(self, messages: list[dict]) -> str:
        self.calls += 1
        text = self.tok.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
        ids = self.tok(text, return_tensors="pt", truncation=True, max_length=4096).to(self.device)
        with torch.no_grad():
            out = self.model.generate(**ids, max_new_tokens=MAX_NEW, do_sample=False,
                                      pad_token_id=self.tok.pad_token_id or self.tok.eos_token_id)
        return self.tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)


def arm(name: str, tasks, model, tok) -> None:
    client = LocalClient(model, tok)
    rows = []
    for task in tasks:
        r = run_episode(task, ModelPolicy(client, task), max_turns=MAX_TURNS)
        rows.append({"seed": SEED, "arm": name, "task": task.id, "success": r.success,
                     "faulted": r.faulted, "recovered": r.recovered, "turns": r.turns})
        print("RESULT " + json.dumps(rows[-1]), flush=True)
    # `hf jobs logs` truncates long logs from the top, so the per-episode lines can be
    # lost. One compact line at the end always survives, and the file is printed again
    # at the very end of the job.
    print("SUMMARY " + json.dumps(rows), flush=True)
    # The result file's directory is not guaranteed to exist (a clean checkout has no
    # /scratch), and a crash here loses the whole arm after it has already run.
    result_file = Path(os.environ.get("RESULT_FILE", "/scratch/eval-results.jsonl"))
    result_file.parent.mkdir(parents=True, exist_ok=True)
    with result_file.open("a") as fh:
        fh.write(json.dumps({"seed": SEED, "arm": name, "rows": rows}) + "\n")


def main() -> int:
    tok = AutoTokenizer.from_pretrained(BASE)
    print(f"loading {BASE} (bf16) ...", flush=True)
    model = AutoModelForImageTextToText.from_pretrained(BASE, dtype=torch.bfloat16, device_map="cuda")
    model.eval()
    train_repos = tuple({t.repo for t in ALL_TASKS} - set(TEST_REPOS))
    tasks = [replace(t, faults=FORCED) for t in
             split_repos(train=train_repos, test=TEST_REPOS, tasks=ALL_TASKS)["test"]]
    print(f"seed {SEED}: {len(tasks)} held-out tasks from {TEST_REPOS}, faults forced on each: "
          f"{[t.id for t in tasks]}", flush=True)

    # The base arm is deterministic, so it runs once per job, not once per seed.
    if os.environ.get("SKIP_BASE") != "1":
        print("arm: base (no adapter)", flush=True)
        arm("base", tasks, model, tok)

    if not ADAPTER:
        return 0
    print(f"loading adapter {ADAPTER}", flush=True)
    tuned_model = PeftModel.from_pretrained(model, ADAPTER)
    tuned_model.eval()
    print("arm: post-trained (adapter on)", flush=True)
    arm("tuned", tasks, tuned_model, tok)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
