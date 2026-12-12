"""Tests for expert iteration: only grader-accepted trajectories become rows."""
import unittest

from agentenv.self_improve import acceptance, collect


class FakePolicy:
    """Solves the task by writing the gold patch, like the planner would."""

    def __init__(self, task, solve=True):
        self.task = task
        self.solve = solve
        self.queue = list(task.gold.items())

    def next_action(self, history, task):
        if not self.queue:
            return {"finish": True}
        path, text = self.queue.pop(0)
        if not self.solve:
            text = task.files[path]          # writes the buggy version back
        return {"tool": "write_file", "args": {"path": path, "content": text}}


class SelfImproveTest(unittest.TestCase):
    def test_only_successful_rollouts_become_rows(self):
        from agentenv.task_library import LONG_HORIZON_TASKS
        task = LONG_HORIZON_TASKS[0]
        rows = collect(task, lambda t: FakePolicy(t, solve=True), k=2)
        self.assertEqual(len(rows), 2)       # both episodes solved
        self.assertTrue(all(r["variant"] == "self" for r in rows))

    def test_failed_rollouts_are_dropped(self):
        from agentenv.task_library import LONG_HORIZON_TASKS
        task = LONG_HORIZON_TASKS[0]
        rows = collect(task, lambda t: FakePolicy(t, solve=False), k=2)
        self.assertEqual(rows, [])

    def test_duplicates_are_dropped(self):
        from agentenv.task_library import LONG_HORIZON_TASKS
        task = LONG_HORIZON_TASKS[0]
        seen: set[str] = set()
        first = collect(task, lambda t: FakePolicy(t), k=1, seen=seen)
        second = collect(task, lambda t: FakePolicy(t), k=1, seen=seen)
        self.assertEqual(len(first), 1)
        self.assertEqual(second, [])        # the same trajectory again

    def test_acceptance(self):
        class R:
            def __init__(self, ok):
                self.success = ok
        self.assertEqual(acceptance([R(True), R(False), R(True)]), 2 / 3)
        self.assertEqual(acceptance([]), 0.0)


if __name__ == "__main__":
    unittest.main()
