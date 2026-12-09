#!/usr/bin/env python3
"""Score a model on the held-out tasks and print the recovery table.

    python3 eval_model.py --model base --base-url http://127.0.0.1:8000/v1
    python3 eval_model.py --model chat-backup --base-url http://127.0.0.1:8000/v1 \\
        --baseline base

Works against any OpenAI-compatible endpoint (vLLM, TGI, an HF Inference Endpoint).
For a LoRA adapter, serve the adapter as its own model name and pass that name;
nothing here loads weights itself.

The test split is repo-disjoint from what the dataset was built on, and the grader is
an end-state check, so the numbers mean something: an episode counts as a recovery
only when a fault fired AND the final workspace passes the task's own tests.
"""
from __future__ import annotations

import argparse
import json

from agentenv import run_episode, split_repos
from agentenv.model_policy import ModelPolicy, OpenAIClient
from agentenv.task_library import ALL_TASKS

TEST_REPOS = ("search-svc",)


def score(client, tasks, max_turns: int) -> list[dict]:
    out = []
    for task in tasks:
        r = run_episode(task, ModelPolicy(client, task), max_turns=max_turns)
        out.append(r.to_row() | {"detail": r.detail[:120]})
    return out


def fmt(name: str, rows: list[dict]) -> str:
    n = len(rows)
    succ = sum(r["success"] for r in rows) / n if n else 0
    faulted = [r for r in rows if r["faulted"]]
    rec = sum(r["recovered"] for r in faulted) / len(faulted) if faulted else float("nan")
    turns = sum(r["turns"] for r in rows) / n if n else 0
    return f"{name:16} success {succ:5.1%}   recovery {rec:5.1%} ({len(faulted)} faulted)   turns {turns:4.1f}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--api-key", default="none")
    ap.add_argument("--baseline", default=None, help="another model name to compare against")
    ap.add_argument("--max-turns", type=int, default=8)
    ap.add_argument("--save", default=None, help="write the per-task rows to this JSON file")
    args = ap.parse_args()

    tasks = split_repos(train=tuple({t.repo for t in ALL_TASKS} - set(TEST_REPOS)),
                        test=TEST_REPOS, tasks=ALL_TASKS)["test"]
    print(f"{len(tasks)} held-out tasks, repos {sorted({t.repo for t in tasks})}")

    reports = {}
    for name in filter(None, (args.baseline, args.model)):
        client = OpenAIClient(args.base_url, name, args.api_key)
        rows = score(client, tasks, args.max_turns)
        reports[name] = rows
        print(fmt(name, rows))
        for r in rows:
            if not r["success"]:
                print(f"  {r['task']:12} turns={r['turns']} {r['detail']}")

    if args.baseline and args.baseline in reports:
        b, m = reports[args.baseline], reports[args.model]
        print(f"\nper task ({args.baseline} -> {args.model}):")
        for rb, rm in zip(b, m):
            mark = "=" if rb["success"] == rm["success"] else ("+" if rm["success"] else "-")
            print(f"  {mark} {rb['task']:12} {rb['success']!s:5} -> {rm['success']!s:5}")

    if args.save:
        json.dump(reports, open(args.save, "w"), indent=1)
        print(f"\nwrote {args.save}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
