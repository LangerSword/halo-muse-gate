"""Turn sampled rollouts into preference pairs for SMPO/DPO.

Halo's preference methods read three columns, each a message list:
`prompt` (the conversation up to where the answers diverge), `chosen` and `rejected`.
The grader decides which rollout is chosen, so the preference signal is the outcome,
not my opinion of the text.

A pair is taken at the FIRST divergence of a successful and a failed rollout of the same
task: everything before it is shared context, so the pair isolates the decision that
actually differed.
"""
from __future__ import annotations

import json

from .data import TOOL_PROTOCOL
from .runner import EpisodeResult
from .tasks import Task


def _action_text(step) -> str:
    return json.dumps(step.action, sort_keys=True)


def _obs_text(step) -> str:
    return step.observation


def first_divergence(ok: EpisodeResult, bad: EpisodeResult) -> int | None:
    """Index of the first step whose action differs, or None if one is a prefix."""
    for i, (a, b) in enumerate(zip(ok.steps, bad.steps)):
        if a.action != b.action:
            return i
    return None


def prompt_upto(task: Task, steps: list) -> list[dict]:
    """The conversation as the model saw it, before step len(steps)."""
    msgs = [{"role": "system", "content": TOOL_PROTOCOL},
            {"role": "user", "content": task.instruction}]
    for st in steps:
        msgs.append({"role": "assistant", "content": _action_text(st)})
        msgs.append({"role": "user", "content": f"TOOL {st.action['tool']} -> {_obs_text(st)}"})
    return msgs


def pair_from_episodes(task: Task, ok: EpisodeResult, bad: EpisodeResult) -> dict | None:
    """One preference row, or None when the two rollouts never made a different choice."""
    if not ok.success or bad.success:
        raise ValueError("pair_from_episodes wants one successful and one failed rollout")
    i = first_divergence(ok, bad)
    if i is None:
        return None
    chosen, rejected = ok.steps[i], bad.steps[i]
    if chosen.action == rejected.action:
        return None
    return {"prompt": prompt_upto(task, ok.steps[:i]),
            "chosen": [{"role": "assistant", "content": _action_text(chosen)}],
            "rejected": [{"role": "assistant", "content": _action_text(rejected)}],
            "task_id": task.id}


def pairs_from_results(task: Task, results: list[EpisodeResult]) -> list[dict]:
    """Every successful x failed pairing, one row each, deduplicated by prompt."""
    oks = [r for r in results if r.success]
    bads = [r for r in results if not r.success]
    seen: set[str] = set()
    rows = []
    for ok in oks:
        for bad in bads:
            row = pair_from_episodes(task, ok, bad)
            if row is None:
                continue
            key = json.dumps(row["prompt"], sort_keys=True)
            if key in seen:
                continue
            seen.add(key)
            rows.append(row)
    return rows
