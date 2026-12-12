"""Tests for the native ATEM protocol helpers."""
import unittest

from agentenv.native import atem_call, parse_atem, to_native_messages, tool_output


class AtemTest(unittest.TestCase):
    def test_call_round_trips(self):
        text = atem_call("write_file", {"path": "a.py", "content": "def f():\n    return 1\n"})
        self.assertIn('<atem:invoke name="write_file">', text)
        self.assertEqual(parse_atem(text), {"tool": "write_file",
                                            "args": {"path": "a.py", "content": "def f():\n    return 1\n"}})

    def test_structured_parameter(self):
        text = atem_call("x", {"items": [1, 2], "flag": True})
        self.assertEqual(parse_atem(text)["args"], {"items": [1, 2], "flag": True})

    def test_last_invoke_wins(self):
        text = atem_call("read_file", {"path": "a"}) + "\nthinking...\n" + atem_call("run_tests", {})
        self.assertEqual(parse_atem(text)["tool"], "run_tests")

    def test_no_invoke(self):
        self.assertIsNone(parse_atem("I will read the file first."))

    def test_code_content_round_trips(self):
        # raw, like the template: the model sees `<`, not `&lt;`
        content = "if a < b and c > d:\n    pass"
        text = atem_call("write_file", {"content": content})
        self.assertIn(content, text)
        self.assertEqual(parse_atem(text)["args"]["content"], content)

    def test_messages_are_rewritten(self):
        msgs = [{"role": "system", "content": "s"},
                {"role": "user", "content": "fix it"},
                {"role": "assistant", "tool_call": {"tool": "read_file", "args": {"path": "a.py"}}},
                {"role": "tool", "name": "read_file", "content": "x = 1"},
                {"role": "assistant", "content": '{"finish": true}'}]
        out = to_native_messages(msgs)
        self.assertEqual([m["role"] for m in out], ["system", "user", "assistant", "user", "assistant"])
        self.assertIn("<atem:invoke", out[2]["content"])
        self.assertEqual(out[3]["content"], tool_output("read_file", "x = 1"))
        self.assertEqual(out[0], {"role": "system", "content": "s"})


if __name__ == "__main__":
    unittest.main()
