"""Validate the extra task library: every spec must be a real repair task.

Each EXTRA_TASKS entry is graded twice: the buggy workspace must NOT be solved, and
the same workspace with gold applied must be solved. Appending to the library's ALL
set is done at run time, without editing any existing file.
"""
import unittest

import agentenv.task_library as lib
from agentenv import Workspace
from agentenv.task_library_extra import EXTRA_SPECS, EXTRA_TASKS

# Append at run time: the library's ALL set now covers the extra tasks too.
lib.ALL_TASKS = lib.ALL_TASKS + EXTRA_TASKS


class ExtraTaskLibraryTest(unittest.TestCase):
    def test_spec_count_and_shape(self):
        self.assertEqual(len(EXTRA_SPECS), 15)
        self.assertEqual(len(EXTRA_TASKS), 15)
        for spec in EXTRA_SPECS:
            self.assertEqual(len(spec), 6)
            repo, mod, instr, buggy, fixed, test = spec
            self.assertTrue(repo)
            self.assertNotEqual(buggy, fixed, mod)
            self.assertIn("tests/test_", instr, mod)

    def test_unique_ids(self):
        ids = [t.id for t in EXTRA_TASKS]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(i.startswith("x-") for i in ids))

    def test_repos_spread(self):
        repos = {t.repo for t in EXTRA_TASKS}
        self.assertEqual(repos, {"checkout-svc", "ledger-svc", "auth-svc", "search-svc"})
        counts = {r: sum(t.repo == r for t in EXTRA_TASKS) for r in repos}
        self.assertGreaterEqual(counts["search-svc"], 3, counts)

    def test_initial_unsolved_and_gold_solves(self):
        for task in EXTRA_TASKS:
            ws = Workspace(task.files)
            ok, detail = task.solved(ws)
            self.assertFalse(ok, f"{task.id} is solved before the fix: {detail}")
            for path, text in task.gold.items():
                ws.files[path] = text
            ok, detail = task.solved(ws)
            self.assertTrue(ok, f"{task.id}: {detail}")

    def test_test_file_is_protected(self):
        for task in EXTRA_TASKS:
            ws = Workspace(task.files)
            for path, text in task.gold.items():
                ws.files[path] = text
            for path in task.protected:
                ws.files[path] = "import unittest\n"
            ok, detail = task.solved(ws)
            self.assertFalse(ok, task.id)
            self.assertIn("protected file modified", detail)

    def test_appended_to_all(self):
        ids = {t.id for t in lib.ALL_TASKS}
        for task in EXTRA_TASKS:
            self.assertIn(task.id, ids)

    def test_faults_cycle(self):
        kinds = [t.faults[0].kind for t in EXTRA_TASKS]
        self.assertEqual(kinds[:5], [f.kind for f in lib._FAULTS[:4]] + [lib._FAULTS[0].kind])
        self.assertTrue(all(len(t.faults) == 1 for t in EXTRA_TASKS))


if __name__ == "__main__":
    unittest.main()
