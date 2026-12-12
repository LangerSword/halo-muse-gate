"""Expert iteration: sample rollouts, keep the ones the grader accepts, retrain.

This is the simplest RL-flavoured use of our deterministic grader. The model acts in
the environment, the grader judges the end state, and only accepted trajectories go
back into training. Repeating that loop is rejection-sampling fine-tuning, which is a
real (if crude) policy-improvement step: it optimises for outcomes, not for imitating a
script.

Kept dependency-free so the filtering and row conversion can be tested on CPU, with the
policy factory injected.
"""
from __future__ import annotations

from typing import Callable

from .data import row_hash, to_row
from .runner import EpisodeResult, run_episode
from .tasks import Task


def collect(task: Task, policy_factory: Callable[[Task], object], k: int = 2,
            max_turns: int = 12, seen: set[str] | None = None) -> list[dict]:
    """Run up to `k` episodes and return a row for each one the grader accepts."""
    rows: list[dict] = []
    for _ in range(k):
        result: EpisodeResult = run_episode(task, policy_factory(task), max_turns=max_turns)
        if not result.success:
            continue
        row = to_row(task, result, "self")
        h = row_hash(row)
        if seen is not None:
            if h in seen:
                continue
            seen.add(h)
        rows.append(row)
    return rows


def collect_all(tasks, policy_factory, k: int = 2, max_turns: int = 12) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []
    for task in tasks:
        out += collect(task, policy_factory, k=k, max_turns=max_turns, seen=seen)
    return out


def acceptance(results: list[EpisodeResult]) -> float:
    """Share of sampled episodes the grader accepted, for the run log."""
    return sum(r.success for r in results) / len(results) if results else 0.0
