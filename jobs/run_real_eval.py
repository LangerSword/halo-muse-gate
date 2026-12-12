#!/usr/bin/env python3
"""Evaluate base vs adapter on REAL tasks cut from gitone's history.

Run inside the Halo image (jobs/real_eval_in_job.sh sets it up). A real task is a
commit that changed both tests and source: the test stays, the source is reverted to
the parent. A candidate is kept only if the reverted source fails the test and the
gold fix passes it, so the task is verified before it is scored.

Prints RESULT lines per episode and one SUMMARY line per arm.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForImageTextToText, AutoTokenizer

# The repo root, wherever this checkout lives (the judges run it from the fork, not /work).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agentenv import Workspace, run_episode                              # noqa: E402
from agentenv.faults import Fault                                         # noqa: E402
from agentenv.model_policy import ModelPolicy                      # noqa: E402
from agentenv.native import TOOL_DEFS                              # noqa: E402
from agentenv.real_repo import classify, task_from_history               # noqa: E402
from agentenv.quixbugs import quixbugs_tasks                             # noqa: E402

BASE = os.environ.get("MODEL", "meta-models/Muse-Glimmer-30B")
ADAPTER = os.environ.get("ADAPTER", "")
GITONE = Path(os.environ.get("GITONE", "/scratch/gitone"))
WANT = int(os.environ.get("N_TASKS", "4"))
CANDIDATES = int(os.environ.get("N_CANDIDATES", "12"))
MAX_TURNS = int(os.environ.get("MAX_TURNS", "16"))   # training episodes run up to 20
MAX_NEW = int(os.environ.get("MAX_NEW", "512"))   # a write_file action can be long
# Native mode: the model's own ATEM tool protocol, with the tool schemas rendered into
# the system block by its chat template.
NATIVE = os.environ.get("NATIVE") == "1"
FORCED = (Fault("write_file", 1, "permission_denied"), Fault("run_tests", 1, "timeout"))
EXTRA = ("vitest.config.ts", "tsconfig.json", "package.json")


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(GITONE), *args], capture_output=True,
                          text=True, check=True).stdout


def candidate_commits() -> list[str]:
    """Commits that touched tests/, newest first."""
    out = git("log", "--format=%H", "--", "tests/")
    return [c for c in out.split()][:CANDIDATES]


def verify(task) -> bool:
    """Keep a task only if the bug reproduces and the gold fix repairs it."""
    ws = Workspace(task.files, task.links)
    ok, _ = task.solved(ws)
    if ok:
        return False                      # the "bug" does not fail the test: not a task
    for path, text in task.gold.items():
        ws.files[path] = text
    ok, detail = task.solved(ws)
    if not ok:
        print(f"  reject {task.id}: gold does not pass: {detail[:80]}", flush=True)
    return ok


def build_tasks() -> list:
    if os.environ.get("TASK_SOURCE") == "quixbugs":
        root = Path(os.environ.get("QUIXBUGS", "/scratch/QuixBugs-master"))
        names = os.environ.get("QB_NAMES", "").split() or None
        tasks = list(quixbugs_tasks(root, names=names, python=sys.executable))
        print(f"  {len(tasks)} QuixBugs tasks from {root}", flush=True)
        return tasks[:WANT]
    tasks = []
    for commit in candidate_commits():
        try:
            task = task_from_history(
                GITONE, commit,
                task_id=f"gitone-{commit[:7]}",
                test_cmd=f"node_modules/.bin/vitest run {' '.join(sorted(_tests(commit)))}",
                extra_files=EXTRA,
                links={"node_modules": str(GITONE / "node_modules")},
                faults=(),
            )
        except Exception as exc:                     # noqa: BLE001 - a candidate may not qualify
            print(f"  skip {commit[:7]}: {type(exc).__name__}: {str(exc)[:80]}", flush=True)
            continue
        if verify(task):
            tasks.append(task)
            print(f"  keep {task.id}: {len(task.gold)} source files, {len(task.protected)} tests", flush=True)
        if len(tasks) >= WANT:
            break
    return tasks


def _tests(commit: str) -> set[str]:
    changed = [p for p in git("show", "--name-only", "--format=", commit).splitlines() if p]
    return set(classify(changed)[0])


class LocalClient:
    def __init__(self, model, tok, tools: list | None = None) -> None:
        self.model, self.tok = model, tok
        self.tools = tools
        self.device = next(model.parameters()).device
        self.truncated = 0

    def __call__(self, messages: list[dict]) -> str:
        kw = {"tools": self.tools} if self.tools else {}
        text = self.tok.apply_chat_template(messages, add_generation_prompt=True, tokenize=False, **kw)
        ids = self.tok(text, return_tensors="pt", truncation=True, max_length=4096).to(self.device)
        with torch.no_grad():
            out = self.model.generate(**ids, max_new_tokens=MAX_NEW, do_sample=False,
                                      pad_token_id=self.tok.pad_token_id or self.tok.eos_token_id)
        new = out[0][ids["input_ids"].shape[1]:]
        if new.shape[0] >= MAX_NEW:
            # The reply hit the cap: the JSON is probably cut, which is a measurement
            # problem, not a model problem. Count it so it cannot hide.
            self.truncated += 1
        return self.tok.decode(new, skip_special_tokens=True)


def arm(name: str, tasks, model, tok) -> dict:
    client = LocalClient(model, tok, tools=TOOL_DEFS if NATIVE else None)
    rows = []
    for task in tasks:
        r = run_episode(task, ModelPolicy(client, task, native=NATIVE), max_turns=MAX_TURNS)
        rows.append({"arm": name, "task": task.id, "success": r.success,
                     "recovered": r.recovered, "turns": r.turns})
        print("RESULT " + json.dumps(rows[-1]), flush=True)
    n = len(rows) or 1
    summary = {"arm": name, "episodes": len(rows),
               "success_rate": round(sum(r["success"] for r in rows) / n, 3),
               "recovery_rate": round(sum(r["recovered"] for r in rows) / n, 3),
               "truncated_replies": client.truncated,
               "solved": sorted(r["task"] for r in rows if r["success"])}
    print("SUMMARY " + json.dumps(summary), flush=True)
    return summary


def main() -> int:
    tok = AutoTokenizer.from_pretrained(BASE)
    print(f"loading {BASE} (bf16) ...", flush=True)
    model = AutoModelForImageTextToText.from_pretrained(BASE, dtype=torch.bfloat16, device_map="cuda")
    model.eval()

    print("building real tasks from gitone history", flush=True)
    tasks = [replace(t, faults=FORCED) for t in build_tasks()]
    print(f"{len(tasks)} verified real tasks: {[t.id for t in tasks]}", flush=True)
    if not tasks:
        print("no real task survived verification", flush=True)
        return 1

    summaries = {"base": arm("base", tasks, model, tok)}
    if ADAPTER:
        print(f"loading adapter {ADAPTER}", flush=True)
        tuned = PeftModel.from_pretrained(model, ADAPTER)
        tuned.eval()
        summaries["tuned"] = arm("tuned", tasks, tuned, tok)
    # One line at the very end: `hf jobs logs` truncates from the top, so this survives
    # even when the per-arm summaries above do not.
    print("FINAL " + json.dumps(summaries), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
