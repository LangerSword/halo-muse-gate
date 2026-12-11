#!/usr/bin/env python3
"""Generate the SFT dataset from verified episodes.

    python3 make_data.py [--out data/generated]

Every row is produced by a real episode that ends in a solved workspace, then replayed
before it is written. Variants differ in how the agent inspects the workspace after an
error, so the model sees several recovery styles instead of one script.
"""
from __future__ import annotations

import argparse
import os
import sys

from agentenv import RecovererPolicy, OraclePolicy, run_episode
from agentenv.data import replay, row_hash, to_row, write_jsonl
from agentenv.policies import DiagnosePolicy, VerifyingPolicy
from agentenv.planner import PlannerPolicy
from agentenv.task_library import EVERY_TASK
from agentenv.task_library_extra import EXTRA_TASKS

VARIANTS = {
    "oracle": lambda t: OraclePolicy(t),
    "inspect-list": lambda t: RecovererPolicy(t, inspect=("list_dir", {"path": "."})),
    "inspect-read": lambda t: RecovererPolicy(
        t, inspect=("read_file", {"path": next(iter(t.gold))})),
    # preludes exist so each task's fault is actually reached:
    #   check-first  calls run_tests   (parse-1's fault is a run_tests timeout)
    #   search-first calls search     (mean-1's fault is a malformed search response)
    "check-first": lambda t: RecovererPolicy(
        t, inspect=("list_dir", {"path": "."}), prelude=({"tool": "run_tests", "args": {}},)),
    "search-first": lambda t: RecovererPolicy(
        t, inspect=("read_file", {"path": next(iter(t.gold))}),
        prelude=({"tool": "search", "args": {"pattern": "def "}},)),
    # runs the tests after the fix and only stops once they pass: the behaviour the
    # eval rewards, which short episodes do not teach
    "verify": lambda t: VerifyingPolicy(t, inspect=("list_dir", {"path": "."})),
    # fail first, read the error, then fix and verify: what recovery actually looks like.
    # Three openers so this behaviour is a real share of the data, not one row in seven.
    "diagnose": lambda t: DiagnosePolicy(t),
    "diagnose-list": lambda t: DiagnosePolicy(t, first={"tool": "list_dir", "args": {"path": "."}}),
    "diagnose-search": lambda t: DiagnosePolicy(t, first={"tool": "search", "args": {"pattern": "def "}}),
    # the long-horizon loop: verify, repair one module, verify again
    "plan": lambda t: PlannerPolicy(t),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/generated")
    ap.add_argument("--test-repo", default=None,
                    help="repo to hold out (default: the last one alphabetically). "
                         "Hold out a different repo to check the result is not repo-specific.")
    args = ap.parse_args()

    rows, seen, skipped = [], set(), []
    for task in EVERY_TASK + EXTRA_TASKS:
        for name, make in VARIANTS.items():
            # 20 turns: the multi-bug tasks need many run/read/fix cycles
            result = run_episode(task, make(task), max_turns=20)
            if not result.success:
                skipped.append(f"{task.id}/{name}: {result.detail.splitlines()[:1]}")
                continue
            row = to_row(task, result, name)
            h = row_hash(row)
            if h in seen:
                skipped.append(f"{task.id}/{name}: duplicate")
                continue
            ok, detail = replay(task, row)
            if not ok:                      # never write an unverified row
                print(f"REPLAY FAILED {task.id}/{name}: {detail}", file=sys.stderr)
                return 1
            seen.add(h)
            rows.append(row)

    os.makedirs(args.out, exist_ok=True)
    # repo-disjoint split: every row of a repo lands in exactly one file
    repos = sorted({r["repo"] for r in rows})
    test_repo = args.test_repo or repos[-1]
    if test_repo not in repos:
        print(f"unknown test repo {test_repo!r}; have {repos}", file=sys.stderr)
        return 2
    splits = {
        "test": [r for r in rows if r["repo"] == test_repo],
        "train": [r for r in rows if r["repo"] != test_repo],
    }
    for name, part in splits.items():
        write_jsonl(part, os.path.join(args.out, f"{name}.jsonl"))

    print(f"{len(rows)} verified rows -> {args.out}/{{train,test}}.jsonl "
          f"(test repo: {test_repo})")
    for name, part in splits.items():
        variants = sorted({r['variant'] for r in part})
        print(f"  {name:5}: {len(part):2} rows  variants={variants}")
    for s in skipped:
        print(f"  skipped {s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
