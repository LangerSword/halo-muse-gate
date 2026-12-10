"""A planner policy: verify, read the failure, repair one module, verify again.

The interesting behaviour on a multi-bug repo is the loop, not the patch. This
policy scripts that loop from the test output alone, and it reuses the fault
handling of RecovererPolicy so an infrastructure error costs one inspect plus one
retry of the same action, never a wrong repair.
"""
from __future__ import annotations

import re
from typing import Any

from .tasks import Task

# unittest prints "FAIL: test_wrap (test_wrap.T.test_wrap)" (or ERROR) for each bad
# test. The observation is a JSON-encoded string, so the lines are separated by
# escaped newlines: match anywhere, never anchor to the start of a line.
_FAIL_LINE = re.compile(r"(?:FAIL|ERROR): \w+ \(([\w.]+)\)")


def failing_modules(observation: str, known: set[str]) -> list[str]:
    """Map unittest FAIL/ERROR lines to module paths, in the order they appear.

    unittest names the test as 'test_<mod>.<Class>.<method>', so the first dotted
    component is the test module and '<mod>.py' is the file to repair. Unknown
    names are dropped: the observation is a truncated tail, so a stray name must
    never send the planner after a file the task does not own.
    """
    out: list[str] = []
    for name in _FAIL_LINE.findall(observation):
        path = f"{name.split('.')[0].removeprefix('test_')}.py"
        if path in known and path not in out:
            out.append(path)
    return out


class PlannerPolicy:
    """The long-horizon repair loop: run the tests, fix what they report, re-run.

    The fault state machine has the same shape as RecovererPolicy's: a fault puts
    it in 'inspect', the inspect moves it to 'retry', and 'retry' re-sends the
    action kept in `self.last`. Holding the failed action there, instead of
    trusting the last observation's ok flag, is what stops a successful inspect
    from being mistaken for a successful write.
    """

    name = "planner"

    def __init__(self, task: Task) -> None:
        self.fixed: set[str] = set()
        self.queue: list[dict] = []
        self.last: dict | None = None
        self.mode: str | None = None      # None | inspect | retry
        # One verify per module plus the initial run, two turns per scheduled fault
        # (inspect + retry) and slack: past this the episode is out of budget.
        self.budget = 1 + 3 * len(task.gold) + 2 * len(task.faults) + 4

    def next_action(self, history: list[dict], task: Task) -> dict[str, Any]:
        last = history[-1] if history else None

        # Faults are infrastructure, not results: inspect once, then retry exactly
        # the action that failed. A failing test is a result and is handled below.
        faulted = bool(last) and bool(last.get("fault"))
        if faulted and self.mode is None and self.last is not None:
            self.mode = "inspect"
        if self.mode == "inspect":
            self.mode = "retry"
            return {"tool": "list_dir", "args": {"path": "."}}
        if self.mode == "retry":
            self.mode = None
            assert self.last is not None
            return self.last

        if len(history) >= self.budget:
            return {"finish": True}
        if last is None:
            return self._emit({"tool": "run_tests", "args": {}})
        if last["action"]["tool"] == "run_tests" and not last.get("ok"):
            self.queue = self._plan(task, last["observation"])
        if self.queue:
            return self._emit(self.queue.pop(0))
        return {"finish": True}

    def _emit(self, action: dict) -> dict:
        """Remember the action so a fault on it can be retried verbatim."""
        self.last = action
        return action

    def _plan(self, task: Task, observation: str) -> list[dict]:
        """The repair script for one module: read it, replace it with gold, re-verify.

        Choosing from the failing test names keeps the order honest (fix what the
        suite reports); the fallback covers the common case where the 12-line tail
        truncates every FAIL line. An empty plan means nothing is left to fix, so
        the caller finishes rather than looping on an unfixable failure.
        """
        candidates = failing_modules(observation, set(task.gold))
        path = next((p for p in candidates if p not in self.fixed), None)
        if path is None:
            path = next((p for p in task.gold if p not in self.fixed), None)
        if path is None:
            return []
        self.fixed.add(path)
        return [
            {"tool": "read_file", "args": {"path": path}},
            {"tool": "write_file", "args": {"path": path, "content": task.gold[path]}},
            {"tool": "run_tests", "args": {}},
        ]
