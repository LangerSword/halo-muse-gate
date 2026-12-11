#!/usr/bin/env python3
"""Scan every QuixBugs program: is it a valid, fast task?

    PYTHONPATH=. PATH=.venv/bin:$PATH python3 scripts/scan_quixbugs.py

For each program it records whether the initial state fails, the gold solves it, the
planner solves it, and how long the planner took. Writes one line per program to
/tmp/qb-scan.log as it goes, so a slow or hung program does not lose the results.
"""
import time
from pathlib import Path

from agentenv import Workspace, run_episode
from agentenv.planner import PlannerPolicy
from agentenv.quixbugs import quixbugs_tasks

ROOT = Path.home() / ".hermes/cache/scratch/quixbugs/QuixBugs-master"
LOG = Path("/tmp/qb-scan.log")
tasks = quixbugs_tasks(ROOT)
LOG.write_text(f"{len(tasks)} programs\n")
for task in tasks:
    t0 = time.time()
    try:
        ws = Workspace(task.files, task.links)
        starts_ok, _ = task.solved(ws)
        for path, text in task.gold.items():
            ws.files[path] = text
        gold_ok, _ = task.solved(ws)
        r = run_episode(task, PlannerPolicy(task), max_turns=10)
        ok = (not starts_ok) and gold_ok and r.success
        line = (f"{'PASS' if ok else 'fail'} {task.id:22} starts_ok={starts_ok!s:5} "
                f"gold_ok={gold_ok!s:5} planner={r.success!s:5} turns={r.turns:2} "
                f"{time.time() - t0:5.1f}s")
    except Exception as exc:                      # noqa: BLE001 - one bad program must not stop the scan
        line = f"ERROR {task.id:22} {type(exc).__name__}: {str(exc)[:60]}"
    with LOG.open("a") as fh:
        fh.write(line + "\n")
print("done")
