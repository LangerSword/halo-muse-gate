"""Tests for the recovery environment. Stdlib only: python3 -m unittest discover -s tests -q"""
import json
import unittest

from agentenv import (Fault, FaultSchedule, OraclePolicy, RecovererPolicy, RepeaterPolicy,
                      ScriptedPolicy, ToolBox, Workspace, by_id, run_episode, split_repos,
                      summarize)
from agentenv.tasks import TASKS


def box(files=None, test_cmd="python3 -m unittest discover -s tests -q", faults=()):
    ws = Workspace(files or {"a.py": "x = 1\n"})
    return ToolBox(ws, test_cmd, FaultSchedule(tuple(faults))), ws


class FaultScheduleTest(unittest.TestCase):
    def test_addresses_one_call(self):
        fs = FaultSchedule([Fault("write_file", 2, "timeout")])
        self.assertIsNone(fs.for_call("write_file", 1))
        self.assertEqual(fs.for_call("write_file", 2), "timeout")
        self.assertIsNone(fs.for_call("write_file", 3))
        self.assertIsNone(fs.for_call("read_file", 2))

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            Fault("write_file", 1, "explode")
        with self.assertRaises(ValueError):
            Fault("write_file", 0, "timeout")
        with self.assertRaises(ValueError):
            FaultSchedule([Fault("write_file", 1, "timeout"), Fault("write_file", 1, "rate_limit")])


class ToolBoxTest(unittest.TestCase):
    def test_timeout_does_not_execute(self):
        tb, ws = box(faults=[Fault("write_file", 1, "timeout")])
        res = tb.call("write_file", {"path": "a.py", "content": "changed"})
        self.assertFalse(res.ok)
        self.assertEqual(res.fault, "timeout")
        self.assertEqual(ws.files["a.py"], "x = 1\n")   # nothing happened

    def test_permission_denied_blocks_write(self):
        tb, ws = box(faults=[Fault("write_file", 1, "permission_denied")])
        res = tb.call("write_file", {"path": "a.py", "content": "changed"})
        self.assertFalse(res.ok)
        self.assertIn("permission denied", res.error)
        self.assertEqual(ws.files["a.py"], "x = 1\n")

    def test_fault_only_on_scheduled_call(self):
        tb, ws = box(faults=[Fault("write_file", 1, "permission_denied")])
        tb.call("write_file", {"path": "a.py", "content": "one"})
        res = tb.call("write_file", {"path": "a.py", "content": "two"})
        self.assertTrue(res.ok)
        self.assertEqual(ws.files["a.py"], "two")

    def test_malformed_observation_is_not_json(self):
        tb, _ = box(faults=[Fault("list_dir", 1, "malformed_json")])
        res = tb.call("list_dir", {"path": "."})
        self.assertTrue(res.ok)
        self.assertTrue(res.malformed)
        with self.assertRaises(json.JSONDecodeError):
            json.loads(res.as_observation())

    def test_rate_limit(self):
        tb, _ = box(faults=[Fault("read_file", 1, "rate_limit")])
        res = tb.call("read_file", {"path": "a.py"})
        self.assertFalse(res.ok)
        self.assertIn("429", res.error)

    def test_errors_are_observations(self):
        tb, _ = box()
        self.assertFalse(tb.call("read_file", {"path": "nope.py"}).ok)
        self.assertFalse(tb.call("teleport", {}).ok)
        self.assertFalse(tb.call("write_file", {"path": "a.py"}).ok)   # missing content

    def test_run_tests_reports_real_exit_code(self):
        tb, _ = box({"m.py": "def two(): return 1\n",
                     "tests/test_m.py": ("import unittest\nfrom m import two\n\n"
                                        "class T(unittest.TestCase):\n"
                                        "    def test_two(self):\n"
                                        "        self.assertEqual(two(), 2)\n")})
        res = tb.call("run_tests", {})
        self.assertFalse(res.ok)
        self.assertIn("FAIL", res.output.upper() + res.error.upper())
        tb.ws.files["m.py"] = "def two(): return 2\n"
        self.assertTrue(tb.call("run_tests", {}).ok)


class TaskTest(unittest.TestCase):
    def test_initial_state_is_unsolved_and_gold_solves(self):
        from agentenv.task_library import ALL_TASKS
        for task in ALL_TASKS:
            ws = Workspace(task.files)
            ok, _ = task.solved(ws)
            self.assertFalse(ok, task.id)
            for path, text in task.gold.items():
                ws.files[path] = text
            ok, detail = task.solved(ws)
            self.assertTrue(ok, f"{task.id}: {detail}")

    def test_editing_the_test_does_not_count(self):
        task = by_id("mean-1")
        ws = Workspace(task.files)
        for path, text in task.gold.items():
            ws.files[path] = text
        ws.files["tests/test_stats.py"] = "import unittest\n"
        ok, detail = task.solved(ws)
        self.assertFalse(ok)
        self.assertIn("protected file modified", detail)

    def test_grader_is_deterministic(self):
        # The reason no judge is needed for a closed-form task: the same workspace
        # always grades the same way, twice, with no model in the loop.
        for task in (by_id("mean-1"), by_id("retry-1")):
            ws = Workspace(task.files)
            for path, text in task.gold.items():
                ws.files[path] = text
            first, second = task.solved(ws), task.solved(ws)
            self.assertEqual(first, second)

    def test_split_is_repo_disjoint(self):
        s = split_repos()
        self.assertTrue(s["train"] and s["test"])
        self.assertFalse({t.repo for t in s["train"]} & {t.repo for t in s["test"]})
        with self.assertRaises(ValueError):
            split_repos(("a",), ("a",))


class RunnerTest(unittest.TestCase):
    def test_oracle_recovers_from_a_blocked_write(self):
        task = by_id("retry-1")      # fault: write_file #1 is permission-denied
        r = run_episode(task, OraclePolicy(task))
        self.assertTrue(r.success, r.detail)
        self.assertTrue(r.faulted)
        self.assertTrue(r.recovered)

    def test_repeater_never_recovers(self):
        task = by_id("retry-1")
        r = run_episode(task, RepeaterPolicy(), max_turns=5)
        self.assertFalse(r.success)
        self.assertEqual(r.turns, 5)
        self.assertEqual(r.repeats, 4)       # 5 identical failed calls -> 4 repeats

    def test_recoverer_inspects_then_retries(self):
        task = by_id("retry-1")
        r = run_episode(task, RecovererPolicy(task))
        self.assertTrue(r.success, r.detail)
        self.assertTrue(r.recovered)
        self.assertEqual(r.steps[1].action["tool"], "list_dir")   # inspected after the error
        self.assertEqual(r.steps[2].action["tool"], "write_file")  # then retried

    def test_unfaulted_task_is_not_a_recovery(self):
        task = by_id("mean-1")      # its fault is on search, which the oracle never calls
        r = run_episode(task, OraclePolicy(task))
        self.assertTrue(r.success)
        self.assertFalse(r.faulted)
        self.assertFalse(r.recovered)

    def test_deterministic(self):
        task = by_id("retry-1")
        a = run_episode(task, OraclePolicy(task)).to_row()
        b = run_episode(task, OraclePolicy(task)).to_row()
        self.assertEqual(a, b)

    def test_summarize(self):
        task = by_id("retry-1")
        results = [run_episode(task, OraclePolicy(task)),
                   run_episode(task, RepeaterPolicy(), max_turns=3)]
        s = summarize(results)
        self.assertEqual(s["episodes"], 2)
        self.assertEqual(s["success_rate"], 0.5)
        self.assertEqual(s["recovery_rate"], 1.0)   # the only faulted episode succeeded
        self.assertEqual(summarize([]), {"episodes": 0})

    def test_scripted_policy(self):
        task = by_id("mean-1")
        r = run_episode(task, ScriptedPolicy([{"tool": "read_file", "args": {"path": "stats.py"}},
                                              {"tool": "write_file",
                                               "args": {"path": "stats.py", "content": task.gold["stats.py"]}}]))
        self.assertTrue(r.success)


if __name__ == "__main__":
    unittest.main()
