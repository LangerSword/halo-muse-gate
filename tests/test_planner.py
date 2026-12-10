"""Tests for PlannerPolicy: the long-horizon loop, its fault handling, determinism."""
import unittest

from agentenv import run_episode
from agentenv.planner import PlannerPolicy, failing_modules
from agentenv.task_library import LONG_HORIZON_TASKS
from agentenv.tasks import by_id


def run(task, max_turns=20):
    return run_episode(task, PlannerPolicy(task), max_turns=max_turns)


def tool_calls(result, tool):
    return [s for s in result.steps if s.action["tool"] == tool]


class FailingModulesTest(unittest.TestCase):
    def test_maps_test_module_to_source_file(self):
        obs = ('{"ok": false, "output": "FAIL: test_wrap (test_wrap.T.test_wrap)\\n'
               'ERROR: test_x (test_x.T.test_x)\\n\\nRan 2 tests in Xs", "error": "tests failed"}')
        self.assertEqual(failing_modules(obs, {"wrap.py", "x.py"}), ["wrap.py", "x.py"])

    def test_drops_names_the_task_does_not_own(self):
        # unittest.loader._FailedTest appears when a test imports something missing; it is
        # not a module of the task, so it must never become a repair target.
        obs = "ERROR: test_y (unittest.loader._FailedTest.test_y)"
        self.assertEqual(failing_modules(obs, {"y.py"}), [])


class PlannerPolicyTest(unittest.TestCase):
    def test_solves_long_horizon_tasks(self):
        # Two multi-bug tasks: the plan has to survive several failing runs, not one write.
        for task in LONG_HORIZON_TASKS[:2]:
            with self.subTest(task=task.id):
                r = run(task)
                self.assertTrue(r.success, r.detail)

    def test_trajectory_is_long(self):
        task = LONG_HORIZON_TASKS[0]
        r = run(task)
        self.assertTrue(r.success, r.detail)
        self.assertGreaterEqual(r.turns, 8)
        self.assertGreaterEqual(len(tool_calls(r, "run_tests")), 3)
        self.assertGreaterEqual(len(tool_calls(r, "read_file")), 3)
        self.assertGreaterEqual(len(tool_calls(r, "write_file")), 3)

    def test_starts_with_run_tests(self):
        r = run(LONG_HORIZON_TASKS[0])
        self.assertEqual(r.steps[0].action["tool"], "run_tests")

    def test_reads_a_module_before_rewriting_it(self):
        r = run(LONG_HORIZON_TASKS[0])
        tools = [s.action["tool"] for s in r.steps]
        first_read = tools.index("read_file")
        self.assertEqual(tools[first_read + 1], "write_file")
        # the module read is the one written
        read = r.steps[first_read].action["args"]["path"]
        self.assertEqual(r.steps[first_read + 1].action["args"]["path"], read)

    def test_recovers_from_a_write_fault(self):
        # ledger-multi-3's first fault is write_file #1: permission_denied, mid-plan.
        task = next(t for t in LONG_HORIZON_TASKS if t.id == "ledger-multi-3")
        self.assertEqual((task.faults[0].tool, task.faults[0].kind),
                         ("write_file", "permission_denied"))
        r = run(task)
        self.assertTrue(r.success, r.detail)
        self.assertTrue(r.faulted)
        self.assertTrue(r.recovered)
        at = next(i for i, s in enumerate(r.steps) if s.fault)
        self.assertEqual(r.steps[at + 1].action["tool"], "list_dir")       # inspect once
        self.assertEqual(r.steps[at + 2].action, r.steps[at].action)       # then retry it

    def test_recovers_from_a_single_bug_task(self):
        task = by_id("retry-1")     # also write_file #1 permission_denied
        r = run(task, max_turns=10)
        self.assertTrue(r.success, r.detail)
        self.assertTrue(r.recovered)

    def test_deterministic(self):
        task = LONG_HORIZON_TASKS[1]
        first = run(task).to_row()
        second = run(task).to_row()
        self.assertEqual(first, second)

    def test_stops_on_exhausted_budget(self):
        # With a tiny budget the planner must return, not loop forever.
        task = LONG_HORIZON_TASKS[0]
        r = run(task, max_turns=3)
        self.assertEqual(r.turns, 3)
        self.assertFalse(r.success)


if __name__ == "__main__":
    unittest.main()
