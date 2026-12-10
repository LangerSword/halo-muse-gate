"""A real-repo task: gitone's flagUrl fix, reverted, graded by gitone's own vitest test.

Skipped when the checkout or its node_modules is not on this machine, so the suite
still runs anywhere.
"""
import unittest
from pathlib import Path

from agentenv import Workspace, run_episode
from agentenv.planner import PlannerPolicy
from agentenv.real_repo import GITONE, gitone_flag_task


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


if __name__ == "__main__":
    unittest.main()
