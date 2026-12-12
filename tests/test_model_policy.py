"""Tests for the model-backed policy, using a fake client so no GPU is needed."""
import unittest

from agentenv import by_id, run_episode
from agentenv.model_policy import ModelPolicy, parse_action, scripted_client


class ParseTest(unittest.TestCase):
    def test_bare_object(self):
        self.assertEqual(parse_action('{"tool": "read_file", "args": {"path": "a.py"}}'),
                         {"tool": "read_file", "args": {"path": "a.py"}})

    def test_fenced_and_prose(self):
        reply = 'Sure, I will look first:\n```json\n{"tool": "list_dir", "args": {"path": "."}}\n```'
        self.assertEqual(parse_action(reply), {"tool": "list_dir", "args": {"path": "."}})

    def test_missing_args_defaults(self):
        self.assertEqual(parse_action('{"tool": "run_tests"}'), {"tool": "run_tests", "args": {}})

    def test_finish(self):
        self.assertEqual(parse_action('{"finish": true}'), {"finish": True, "args": {}})

    def test_last_object_wins(self):
        # reasoning first, the real action last
        reply = ('I could try {"tool": "list_dir", "args": {"path": "."}} but better:\n'
                 '{"tool": "write_file", "args": {"path": "a.py", "content": "x = 1"}}')
        self.assertEqual(parse_action(reply)["tool"], "write_file")

    def test_two_objects_both_parse(self):
        # a greedy regex would span both objects and parse neither
        reply = '{"tool": "read_file", "args": {"path": "a.py"}}\n{"finish": true}'
        self.assertEqual(parse_action(reply), {"finish": True, "args": {}})

    def test_nested_args(self):
        reply = '{"tool": "write_file", "args": {"path": "a.py", "content": "def f():\\n  return {1: 2}\\n"}}'
        self.assertEqual(parse_action(reply)["args"]["path"], "a.py")

    def test_not_an_action(self):
        self.assertIsNone(parse_action("I think I should read the file first."))
        self.assertIsNone(parse_action('{"foo": 1}'))
        self.assertIsNone(parse_action("{not json}"))


class ModelPolicyTest(unittest.TestCase):
    def test_writes_gold_and_solves(self):
        task = by_id("mean-1")
        gold = task.gold["stats.py"]
        client = scripted_client(['{"tool": "read_file", "args": {"path": "stats.py"}}',
                                  '{"tool": "write_file", "args": {"path": "stats.py", "content": %s}}'
                                  % __import__("json").dumps(gold),
                                  '{"finish": true}'])
        r = run_episode(task, ModelPolicy(client, task))
        self.assertTrue(r.success, r.detail)
        self.assertEqual(r.turns, 2)

    def test_malformed_reply_gets_one_correction(self):
        task = by_id("mean-1")
        gold = task.gold["stats.py"]
        client = scripted_client([
            "Hmm, let me think about this.",
            '{"tool": "write_file", "args": {"path": "stats.py", "content": %s}}'
            % __import__("json").dumps(gold),
            '{"finish": true}'])
        policy = ModelPolicy(client, task)
        r = run_episode(task, policy)
        self.assertEqual(policy.repairs, 1)
        self.assertTrue(r.success, r.detail)

    def test_gives_up_after_max_repairs(self):
        task = by_id("mean-1")
        policy = ModelPolicy(scripted_client(["nope", "still nope", "nope again"]), task)
        r = run_episode(task, policy)
        self.assertFalse(r.success)
        self.assertEqual(policy.repairs, 1)
        self.assertEqual(r.turns, 0)

    def test_unknown_tool_is_an_observation_not_a_crash(self):
        task = by_id("mean-1")
        gold = task.gold["stats.py"]
        client = scripted_client(['{"tool": "teleport", "args": {}}',
                                  '{"tool": "write_file", "args": {"path": "stats.py", "content": %s}}'
                                  % __import__("json").dumps(gold)])
        r = run_episode(task, ModelPolicy(client, task))
        self.assertFalse(r.steps[0].ok)
        self.assertIn("unknown tool", r.steps[0].observation)
        self.assertTrue(r.success, r.detail)

    def test_transcript_uses_the_training_protocol(self):
        task = by_id("mean-1")
        seen = []

        def client(messages):
            seen.append(list(messages))
            return '{"finish": true}'

        run_episode(task, ModelPolicy(client, task))
        first = seen[0]
        self.assertEqual(first[0]["role"], "system")
        self.assertIn("write_file(path, content)", first[0]["content"])
        self.assertEqual(first[1], {"role": "user", "content": task.instruction})


if __name__ == "__main__":
    unittest.main()
