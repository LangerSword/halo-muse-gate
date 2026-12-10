#!/usr/bin/env python3
"""Collect RESULT/SUMMARY/FINAL_RESULTS lines from a job's log into results/paired_auth.json.

    python3 collect.py <job-id>

The job prints one JSON line per arm at the very end (FINAL_RESULTS), which log
truncation cannot drop. If those lines are missing, this exits non-zero rather than
guessing from partial per-episode lines.
"""
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

job = sys.argv[1]
log = subprocess.run(["hf", "jobs", "logs", job], capture_output=True, text=True).stdout

arms: dict[tuple[int, str], list[dict]] = {}
for line in log.splitlines():
    line = line.strip()
    if line.startswith('{"seed"') and '"rows"' in line:
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        arms[(d["seed"], d["arm"])] = d["rows"]

if not arms:
    sys.exit("no final results in the log; do not guess from truncated RESULT lines")

base = arms.get((1, "base"))
if not base:
    sys.exit("no base arm in the results")
base_by_task = {r["task"]: r["success"] for r in base}

tuned_seeds = sorted(s for s, a in arms if a == "tuned")
paired_base, paired_tuned = [], []
for seed in tuned_seeds:
    for r in arms[(seed, "tuned")]:
        paired_base.append(base_by_task[r["task"]])
        paired_tuned.append(r["success"])

out = Path("results/paired_auth.json")
out.write_text(json.dumps({
    "_note": (f"Job {job}. 14 held-out tasks x {len(tuned_seeds)} seeds, faults forced on every "
              "episode. Base is deterministic, so its outcomes are reused across seeds."),
    "base": paired_base, "tuned": paired_tuned}, indent=1) + "\n")

# Conservative view: each task votes once (majority over seeds), so the test does not
# count the same task three times.
per_task: dict[str, list[bool]] = defaultdict(list)
for seed in tuned_seeds:
    for r in arms[(seed, "tuned")]:
        per_task[r["task"]].append(r["success"])
task_rows = sorted(per_task)
base_task = [base_by_task[t] for t in task_rows]
tuned_task = [sum(per_task[t]) * 2 > len(per_task[t]) for t in task_rows]
Path("results/paired_auth_by_task.json").write_text(json.dumps({
    "_note": f"Job {job}, one vote per task (majority of {len(tuned_seeds)} seeds).",
    "base": base_task, "tuned": tuned_task}, indent=1) + "\n")

print(f"base arm: {sum(base_by_task.values())}/{len(base_by_task)} tasks solved")
for seed in tuned_seeds:
    rows = arms[(seed, "tuned")]
    print(f"seed {seed}: {sum(r['success'] for r in rows)}/{len(rows)} solved")
print(f"pairs: {len(paired_tuned)}  base {sum(paired_base)}  tuned {sum(paired_tuned)}")
print(f"wrote {out}")
