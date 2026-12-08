"""Policies: the thing that decides the next tool call.

A policy stands in for a model. The same episode can be run with the oracle (it knows
the patch), a repeater (it re-sends the failing call, the behaviour we train away) or a
recoverer (it reads the error and changes its action).
"""
from __future__ import annotations

import json
from typing import Any

from .tasks import Task


class OraclePolicy:
    """Writes the gold files, re-sending a write that a fault blocked."""

    name = "oracle"

    def __init__(self, task: Task) -> None:
        self.queue = list(task.gold.items())
        self.last: dict | None = None

    def next_action(self, history: list[dict], task: Task) -> dict[str, Any]:
        if history and not history[-1]["ok"] and self.last is not None:
            return self.last
        if not self.queue:
            return {"finish": True}
        path, text = self.queue.pop(0)
        self.last = {"tool": "write_file", "args": {"path": path, "content": text}}
        return self.last


class RepeaterPolicy:
    """Re-sends one failing call. This is the failure mode, not a strawman: it is what a
    model does when it does not read the error."""

    name = "repeater"

    def __init__(self, tool: str = "read_file", args: dict | None = None) -> None:
        self.tool = tool
        self.args = args or {"path": "does_not_exist.py"}

    def next_action(self, history: list[dict], task: Task) -> dict[str, Any]:
        return {"tool": self.tool, "args": self.args}


class RecovererPolicy:
    """Writes the gold, and after an error inspects the workspace once, then retries.

    Explicit states, because inferring the next move from the last result alone gets it
    wrong: a successful *inspect* must not be mistaken for a successful write.
    """

    name = "recoverer"

    def __init__(self, task: Task) -> None:
        self.queue = list(task.gold.items())
        self.pending: dict | None = None
        self.mode: str | None = None      # write | inspect | retry

    def next_action(self, history: list[dict], task: Task) -> dict[str, Any]:
        failed = bool(history) and not history[-1]["ok"]
        if self.mode == "write" and failed:
            self.mode = "inspect"
        if self.mode == "inspect":
            self.mode = "retry"
            return {"tool": "list_dir", "args": {"path": "."}}
        if self.mode == "retry":
            self.mode = "write"
            assert self.pending is not None
            return self.pending
        if self.mode == "write":          # the last write succeeded
            self.pending = None
        if not self.queue:
            return {"finish": True}
        path, text = self.queue.pop(0)
        self.pending = {"tool": "write_file", "args": {"path": path, "content": text}}
        self.mode = "write"
        return self.pending


class ScriptedPolicy:
    """Replays a fixed list of actions, then finishes. For tests and demos."""

    name = "scripted"

    def __init__(self, actions: list[dict]) -> None:
        self.actions = list(actions)

    def next_action(self, history: list[dict], task: Task) -> dict[str, Any]:
        return self.actions.pop(0) if self.actions else {"finish": True}


def describe(action: dict) -> str:
    return json.dumps(action, sort_keys=True)[:160]
