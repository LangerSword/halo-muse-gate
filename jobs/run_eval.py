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

import torch
from peft import PeftModel
from transformers import AutoModelForImageTextToText, AutoTokenizer

sys.path.insert(0, "/work")
from agentenv import run_episode, split_repos                      # noqa: E402
from agentenv.model_policy import ModelPolicy                      # noqa: E402
from agentenv.task_library import ALL_TASKS                        # noqa: E402

BASE = os.environ.get("MODEL", "meta-models/Muse-Glimmer-30B")
ADAPTER = os.environ["ADAPTER"]
TEST_REPOS = tuple(os.environ.get("TEST_REPOS", "search-svc").split(","))
MAX_TURNS = int(os.environ.get("MAX_TURNS", "8"))
MAX_NEW = int(os.environ.get("MAX_NEW", "128"))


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


def arm(name: str, tasks, model, tok) -> dict:
    client = LocalClient(model, tok)
    rows = []
    for task in tasks:
        r = run_episode(task, ModelPolicy(client, task), max_turns=MAX_TURNS)
        rows.append(r.to_row() | {"detail": r.detail[:100]})
        print(f"  {name:8} {task.id:12} success={r.success!s:5} faulted={r.faulted!s:5} "
              f"turns={r.turns}", flush=True)
    n = len(rows)
    faulted = [r for r in rows if r["faulted"]]
    return {"arm": name, "episodes": n,
            "success_rate": round(sum(r["success"] for r in rows) / n, 3),
            "recovery_rate": round(sum(r["recovered"] for r in faulted) / len(faulted), 3) if faulted else None,
            "mean_turns": round(sum(r["turns"] for r in rows) / n, 2),
            "generations": client.calls, "rows": rows}


def main() -> int:
    tok = AutoTokenizer.from_pretrained(BASE)
    print(f"loading {BASE} (bf16) ...", flush=True)
    model = AutoModelForImageTextToText.from_pretrained(BASE, dtype=torch.bfloat16, device_map="cuda")
    model.eval()
    tasks = split_repos(train=tuple({t.repo for t in ALL_TASKS} - set(TEST_REPOS)),
                        test=TEST_REPOS, tasks=ALL_TASKS)["test"]
    print(f"{len(tasks)} held-out tasks from {TEST_REPOS}: {[t.id for t in tasks]}", flush=True)

    print("\narm: base (no adapter)", flush=True)
    with model.disable_adapter() if hasattr(model, "disable_adapter") else _noop():
        base = arm("base", tasks, model, tok)

    print(f"\nloading adapter {ADAPTER}", flush=True)
    tuned_model = PeftModel.from_pretrained(model, ADAPTER)
    tuned_model.eval()
    print("arm: post-trained (adapter on)", flush=True)
    tuned = arm("tuned", tasks, tuned_model, tok)

    print("\n== summary ==")
    for r in (base, tuned):
        print(f"{r['arm']:6} success {r['success_rate']:.1%}  recovery {r['recovery_rate']}  "
              f"turns {r['mean_turns']}  generations {r['generations']}")
    json.dump({"base": base, "tuned": tuned}, open("/work/eval-out.json", "w"), indent=1)
    print("\nwrote /work/eval-out.json")
    return 0


class _noop:
    def __enter__(self):
        return None

    def __exit__(self, *a):
        return False


if __name__ == "__main__":
    raise SystemExit(main())
