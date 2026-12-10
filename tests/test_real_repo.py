"""A real-repo task: gitone's flagUrl fix, reverted, graded by gitone's own vitest test.

Skipped when the checkout or its node_modules is not on this machine, so the suite
still runs anywhere.
"""
import unittest
from pathlib import Path

from agentenv import Workspace, run_episode
from agentenv.planner import PlannerPolicy
from agentenv.real_repo import GITONE, gitone_flag_task, task_from_history


@unittest.skipUnless((GITONE / ".git").is_dir() and (GITONE / "node_modules").is_dir(),
                     "gitone checkout with node_modules not present")
class RealRepoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.task = gitone_flag_task()

    def test_starts_unsolved_and_gold_solves(self):
        ws = Workspace(self.task.files, self.task.links)
        ok, _ = self.task.solved(ws)
        self.assertFalse(ok, "the reverted fix should fail the real test")
        for path, text in self.task.gold.items():
            ws.files[path] = text
        ok, detail = self.task.solved(ws)
        self.assertTrue(ok, detail)

    def test_planner_solves_it(self):
        r = run_episode(self.task, PlannerPolicy(self.task), max_turns=10)
        self.assertTrue(r.success, r.detail)
        self.assertTrue(r.recovered)     # write_file #1 is refused

    def test_editing_the_real_test_does_not_count(self):
        ws = Workspace(self.task.files, self.task.links)
        for path, text in self.task.gold.items():
            ws.files[path] = text
        ws.files["tests/flag-url.test.ts"] = "import { it } from 'vitest';\nit('noop', () => {});\n"
        ok, detail = self.task.solved(ws)
        self.assertFalse(ok)
        self.assertIn("protected file modified", detail)


class AnyLanguageTest(unittest.TestCase):
    """The extraction is not tied to JS: a real two-commit Python repo in a temp dir."""

    def test_python_repo_from_history(self):
        import subprocess
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)

            def git(*a):
                subprocess.run(["git", *a], cwd=repo, check=True, capture_output=True)

            git("init", "-q", "-b", "main")
            git("config", "user.email", "t@example.com")
            git("config", "user.name", "t")
            (repo / "calc.py").write_text("def add(a, b):\n    return a - b\n")
            git("add", "-A")
            git("commit", "-qm", "calc")
            (repo / "calc.py").write_text("def add(a, b):\n    return a + b\n")
            (repo / "tests").mkdir()
            (repo / "tests/test_calc.py").write_text(
                "import unittest\nfrom calc import add\n\nclass T(unittest.TestCase):\n"
                "    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n")
            git("add", "-A")
            git("commit", "-qm", "fix add and test it")
            commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True,
                                    text=True, check=True).stdout.strip()

            task = task_from_history(repo, commit, task_id="py-calc-1",
                                     test_cmd="python3 -m unittest discover -s tests -q")
            self.assertEqual(task.protected, ("tests/test_calc.py",))
            self.assertEqual(list(task.gold), ["calc.py"])

            ws = Workspace(task.files)
            ok, _ = task.solved(ws)
            self.assertFalse(ok, "the reverted fix must fail the real test")
            for path, text in task.gold.items():
                ws.files[path] = text
            ok, detail = task.solved(ws)
            self.assertTrue(ok, detail)

            r = run_episode(task, PlannerPolicy(task), max_turns=10)
            self.assertTrue(r.success, r.detail)


if __name__ == "__main__":
    unittest.main()
