"""Run one episode: policy in, measured outcome out.

An episode is deterministic given (task, policy, max_turns). No model, no network, no
randomness, so a number from this runner can be reproduced exactly.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from .faults import FaultSchedule
from .tasks import Task
from .tools import ToolBox, Workspace


@dataclass
class Step:
    turn: int
    action: dict
    observation: str
    ok: bool
    fault: str | None


@dataclass
class EpisodeResult:
    task_id: str
    policy: str
    success: bool
    faulted: bool
    recovered: bool
    repeats: int
    turns: int
    detail: str = ""
    steps: list[Step] = field(default_factory=list)

    def to_row(self) -> dict:
        return {"task": self.task_id, "policy": self.policy, "success": self.success,
                "faulted": self.faulted, "recovered": self.recovered,
                "repeats": self.repeats, "turns": self.turns}


def run_episode(task: Task, policy, max_turns: int = 8) -> EpisodeResult:
    ws = Workspace(task.files, task.links)
    box = ToolBox(ws, task.test_cmd, FaultSchedule(task.faults))
    steps: list[Step] = []
    repeats = 0
    last_failed_sig: str | None = None

    for turn in range(1, max_turns + 1):
        action = policy.next_action([s.__dict__ for s in steps], task)
        if action.get("finish"):
            break
        name, args = action.get("tool", ""), action.get("args", {})
        res = box.call(name, args)
        sig = f"{name}:{json.dumps(args, sort_keys=True)}"
        if not res.ok:
            repeats += int(sig == last_failed_sig)
            last_failed_sig = sig
        else:
            last_failed_sig = None
        steps.append(Step(turn, {"tool": name, "args": args}, res.as_observation(),
                          res.ok, res.fault))

    success, detail = task.solved(ws)
    faulted = any(s.fault for s in steps)
    return EpisodeResult(task.id, getattr(policy, "name", type(policy).__name__), success,
                         faulted, success and faulted, repeats, len(steps), detail, steps)


def summarize(results: list[EpisodeResult]) -> dict:
    n = len(results)
    if not n:
        return {"episodes": 0}
    faulted = [r for r in results if r.faulted]
    return {
        "episodes": n,
        "success_rate": round(sum(r.success for r in results) / n, 3),
        "recovery_rate": round(sum(r.recovered for r in faulted) / len(faulted), 3) if faulted else None,
        "repeat_rate": round(sum(r.repeats for r in results) / n, 3),
        "mean_turns": round(sum(r.turns for r in results) / n, 2),
    }
