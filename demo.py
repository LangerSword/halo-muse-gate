#!/usr/bin/env python3
"""Run every task against three policies and print the measured table.

    python3 demo.py

Policies stand in for models: the oracle knows the patch, the repeater re-sends the
failing call, the recoverer inspects the error and retries. The point is that the harness
separates them by number, not by opinion.
"""
from agentenv import (OraclePolicy, RecovererPolicy, RepeaterPolicy, TASKS, run_episode,
                      summarize)

POLICIES = {
    "oracle": lambda t: OraclePolicy(t),
    "recoverer": lambda t: RecovererPolicy(t),
    "repeater": lambda t: RepeaterPolicy(),
}

rows, all_results = [], {}
for name, make in POLICIES.items():
    results = [run_episode(task, make(task), max_turns=8) for task in TASKS]
    all_results[name] = results
    rows.extend(results)

print(f"{'task':10}{'policy':11}{'success':>8}{'faulted':>9}{'recovered':>11}{'repeats':>9}{'turns':>7}")
for r in rows:
    print(f"{r.task_id:10}{r.policy:11}{str(r.success):>8}{str(r.faulted):>9}"
          f"{str(r.recovered):>11}{r.repeats:>9}{r.turns:>7}")

print()
for name, results in all_results.items():
    print(f"{name:11}", summarize(results))

# A repeater must never look like a recoverer: assert the separation we report.
rep = summarize(all_results["repeater"])
rec = summarize(all_results["recoverer"])
assert rep["success_rate"] == 0.0, rep
assert rec["recovery_rate"] == 1.0, rec
print("\nseparation holds: repeater success 0.0, recoverer recovery 1.0")
