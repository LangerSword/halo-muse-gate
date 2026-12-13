"""Tests for the preference-pair builder."""
import unittest

from agentenv.preferences import first_divergence, pair_from_episodes, pairs_from_results, prompt_upto
from agentenv.runner import EpisodeResult, Step
from agentenv.tasks import by_id


def step(turn, tool, args, ok=True):
    return Step(turn, {"tool": tool, "args": args}, "obs", ok, None)


def episode(task_id, success, steps):
    return EpisodeResult(task_id, "test", success, False, False, 0, len(steps), "", steps)


class PreferencesTest(unittest.TestCase):
    def setUp(self):
        self.task = by_id("mean-1")

    def test_first_divergence(self):
        a = episode("t", True, [step(1, "read_file", {"path": "a"}), step(2, "write_file", {"path": "a"})])
        b = episode("t", False, [step(1, "read_file", {"path": "a"}), step(2, "list_dir", {})])
        self.assertEqual(first_divergence(a, b), 1)

    def test_prefix_has_no_divergence(self):
        a = episode("t", True, [step(1, "read_file", {"path": "a"})])
        b = episode("t", False, [step(1, "read_file", {"path": "a"}), step(2, "list_dir", {})])
        self.assertIsNone(first_divergence(a, b))

    def test_prompt_mirrors_the_training_protocol(self):
        steps = [step(1, "read_file", {"path": "a"})]
        msgs = prompt_upto(self.task, steps)
        self.assertEqual([m["role"] for m in msgs], ["system", "user", "assistant", "user"])
        self.assertEqual(msgs[1]["content"], self.task.instruction)
        self.assertIn("read_file", msgs[2]["content"])
        self.assertTrue(msgs[3]["content"].startswith("TOOL read_file -> "))

    def test_pair_at_the_divergence(self):
        ok = episode("t", True, [step(1, "read_file", {"path": "a"}), step(2, "write_file", {"path": "a"})])
        bad = episode("t", False, [step(1, "read_file", {"path": "a"}), step(2, "list_dir", {})])
        row = pair_from_episodes(self.task, ok, bad)
        self.assertEqual(len(row["prompt"]), 4)          # shared context only
        self.assertIn("write_file", row["chosen"][0]["content"])
        self.assertIn("list_dir", row["rejected"][0]["content"])
        self.assertEqual(row["task_id"], self.task.id)

    def test_rejects_wrong_arms(self):
        ok = episode("t", True, [step(1, "read_file", {"path": "a"})])
        with self.assertRaises(ValueError):
            pair_from_episodes(self.task, ok, ok)

    def test_pairs_are_deduped(self):
        ok = episode("t", True, [step(1, "read_file", {"path": "a"}), step(2, "write_file", {"path": "a"})])
        bad1 = episode("t", False, [step(1, "read_file", {"path": "a"}), step(2, "list_dir", {})])
        bad2 = episode("t", False, [step(1, "read_file", {"path": "a"}), step(2, "search", {})])
        rows = pairs_from_results(self.task, [ok, bad1, bad2])
        self.assertEqual(len(rows), 1)                    # same prompt, first pair kept

    def test_no_pairs_without_both_arms(self):
        ok = episode("t", True, [step(1, "read_file", {"path": "a"})])
        self.assertEqual(pairs_from_results(self.task, [ok]), [])


if __name__ == "__main__":
    unittest.main()
