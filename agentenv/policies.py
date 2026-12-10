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
    """Acts, and after any error inspects the workspace once, then retries that action.

    `prelude` runs first (check the tests, search, read the file), `inspect` is what it does
    after an error, and the gold writes come last. One class, several distinct
    trajectories, and the error handling is the same whatever action failed.
    """

    name = "recoverer"

    def __init__(self, task: Task, inspect: tuple[str, dict] | None = None,
                 prelude: tuple[dict, ...] = ()) -> None:
        self.queue = list(task.gold.items())
        self.prelude = [dict(a) for a in prelude]
        self.last: dict | None = None
        self.mode: str | None = None      # None | inspect | retry
        tool, args = inspect or ("list_dir", {"path": "."})
        self.inspect_action = {"tool": tool, "args": dict(args)}

    def next_action(self, history: list[dict], task: Task) -> dict[str, Any]:
        # Recover from infrastructure faults (timeout, 429, permission, malformed), not from
        # a failing test: "tests failed" is a valid result and means keep working.
        faulted = bool(history) and bool(history[-1].get("fault"))
        if faulted and self.mode is None and self.last is not None:
            self.mode = "inspect"
        if self.mode == "inspect":
            self.mode = "retry"
            return dict(self.inspect_action)
        if self.mode == "retry":
            self.mode = None
            assert self.last is not None
            return self.last
        if self.prelude:
            self.last = self.prelude.pop(0)
            return self.last
        if not self.queue:
            return {"finish": True}
        path, text = self.queue.pop(0)
        self.last = {"tool": "write_file", "args": {"path": path, "content": text}}
        return self.last


class VerifyingPolicy(RecovererPolicy):
    """Fixes, then runs the tests, and only finishes once they pass.

    This is the behaviour the eval actually rewards, and the one a short-episode
    dataset fails to teach: the model must keep going until the result is verified.
    """

    name = "verifying"

    def __init__(self, task: Task, inspect: tuple[str, dict] | None = None) -> None:
        super().__init__(task, inspect=inspect)
        self.verified = False
        self.rewrite = False

    def next_action(self, history: list[dict], task: Task) -> dict[str, Any]:
        if history:
            last = history[-1]
            if last["action"]["tool"] == "run_tests" and last.get("ok") and not last.get("fault"):
                return {"finish": True}
            if last["action"]["tool"] == "run_tests" and not last.get("ok") and not last.get("fault"):
                # tests still fail: put the gold back and try once more
                self.queue = list(task.gold.items())
                self.rewrite = True
        if not self.queue and not self.verified:
            self.verified = True
            action = {"tool": "run_tests", "args": {}}
            self.last = action
            return action
        return super().next_action(history, task)


class DiagnosePolicy(RecovererPolicy):
    """A realistic recovery: read the test, try a plausible fix, watch it fail, then fix it.

    The first write is the buggy file unchanged, which is what a model does when it has
    not understood the failure yet. The point of the episode is the middle: a failing
    test result, a read of the code, and only then the correct patch, verified.
    """

    name = "diagnose"

    def __init__(self, task: Task, first: dict | None = None) -> None:
        super().__init__(task)
        path = next(iter(task.gold))
        self.script: list[dict] = [
            first or {"tool": "read_file", "args": {"path": f"tests/test_{path.removesuffix('.py')}.py"}},
            {"tool": "write_file", "args": {"path": path, "content": task.files[path]}},  # no-op attempt
            {"tool": "run_tests", "args": {}},
            {"tool": "read_file", "args": {"path": path}},
            {"tool": "write_file", "args": {"path": path, "content": task.gold[path]}},
            {"tool": "run_tests", "args": {}},
        ]
        self.step = 0

    def next_action(self, history: list[dict], task: Task) -> dict[str, Any]:
        if history and history[-1].get("fault") and self.mode is None:
            self.mode = "inspect"
        if self.mode == "inspect":
            self.mode = "retry"
            return {"tool": "list_dir", "args": {"path": "."}}
        if self.mode == "retry":
            self.mode = None
            assert self.last is not None
            return self.last
        if self.step < len(self.script):
            self.last = self.script[self.step]
            self.step += 1
            return self.last
        return {"finish": True}


class ScriptedPolicy:
    """Replays a fixed list of actions, then finishes. For tests and demos."""

    name = "scripted"

    def __init__(self, actions: list[dict]) -> None:
        self.actions = list(actions)

    def next_action(self, history: list[dict], task: Task) -> dict[str, Any]:
        return self.actions.pop(0) if self.actions else {"finish": True}


def describe(action: dict) -> str:
    return json.dumps(action, sort_keys=True)[:160]
