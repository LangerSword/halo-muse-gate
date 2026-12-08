"""Tests for dataset generation: every row must replay, and a tampered row must not."""
import copy
import unittest

from agentenv import RecovererPolicy, by_id, run_episode
from agentenv.data import flatten, replay, row_hash, to_row


def make_row(task_id="retry-1", variant="inspect-list"):
    task = by_id(task_id)
    policy = RecovererPolicy(task, inspect=("list_dir", {"path": "."}))
    result = run_episode(task, policy)
    assert result.success, result.detail
    return task, to_row(task, result, variant)


class DataTest(unittest.TestCase):
    def test_row_replays_to_success(self):
        for tid in ("retry-1", "parse-1", "mean-1"):
            task, row = make_row(tid)
            ok, detail = replay(task, row)
            self.assertTrue(ok, f"{tid}: {detail}")

    def test_tampered_observation_fails_replay(self):
        task, row = make_row()
        row = copy.deepcopy(row)
        tool_msgs = [m for m in row["messages"] if m["role"] == "tool"]
        tool_msgs[0]["content"] = tool_msgs[0]["content"].replace("permission", "all good")
        ok, detail = replay(task, row)
        self.assertFalse(ok)
        self.assertIn("observation mismatch", detail)

    def test_tampered_action_fails_replay(self):
        task, row = make_row()
        row = copy.deepcopy(row)
        call = next(m for m in row["messages"] if m["role"] == "assistant" and "tool_call" in m)
        call["tool_call"]["args"]["path"] = "other.py"
        ok, _ = replay(task, row)
        self.assertFalse(ok)

    def test_prompt_shape(self):
        _, row = make_row()
        p = row["prompt"]
        self.assertEqual(p[0]["role"], "system")
        self.assertEqual(p[1]["role"], "user")
        self.assertEqual(p[1]["content"], by_id("retry-1").instruction)
        self.assertEqual(p[-1], {"role": "assistant", "content": '{"finish": true}'})
        # no structured tool roles leak into the flat view
        self.assertTrue(all(m["role"] in ("system", "user", "assistant") for m in p))
        self.assertEqual(flatten(row["messages"]), p)

    def test_hash_is_stable_and_content_addressed(self):
        _, a = make_row()
        _, b = make_row()
        self.assertEqual(row_hash(a), row_hash(b))
        b2 = copy.deepcopy(b)
        b2["messages"][1]["content"] += " extra"
        self.assertNotEqual(row_hash(a), row_hash(b2))


if __name__ == "__main__":
    unittest.main()
