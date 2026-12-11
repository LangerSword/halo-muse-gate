#!/usr/bin/env python3
"""Check QuixBugs tasks locally: each starts unsolved, the gold solves it, the planner solves it.

    PYTHONPATH=. PATH=.venv/bin:$PATH python3 scripts/check_quixbugs.py [name ...]

Run from the repo root. Needs pytest for the interpreter on PATH (the .venv has it).
"""
import os
import sys
from pathlib import Path

from agentenv import Workspace, run_episode
from agentenv.planner import PlannerPolicy
from agentenv.quixbugs import quixbugs_tasks

ROOT = Path(os.environ.get("QUIXBUGS", Path.home() / ".hermes/cache/scratch/quixbugs/QuixBugs-master"))
names = sys.argv[1:] or ["bitcount", "gcd", "sqrt"]

tasks = quixbugs_tasks(ROOT, names=names)
print(f"{len(tasks)} tasks from {ROOT}")
for task in tasks:
    ws = Workspace(task.files, task.links)
    unsolved, _ = task.solved(ws)
    for path, text in task.gold.items():
        ws.files[path] = text
    solved, detail = task.solved(ws)
    r = run_episode(task, PlannerPolicy(task), max_turns=10)
    print(f"{task.id:16} starts_unsolved={unsolved!s:5} gold_solves={solved!s:5} "
          f"planner={r.success!s:5} turns={r.turns} {'' if solved else detail[:60]}")
