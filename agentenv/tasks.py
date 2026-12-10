"""Task definitions: a workspace, an instruction, protected files and faults.

A task is solved when its tests pass AND its protected files (the tests themselves) are
byte-identical to the initial workspace. Editing the test is the obvious cheat, so the
grader refuses it by construction.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .faults import Fault
from .tools import Workspace


@dataclass
class Task:
    id: str
    repo: str
    instruction: str
    files: dict[str, str]
    gold: dict[str, str]
    test_cmd: str
    protected: tuple[str, ...] = ()
    faults: tuple[Fault, ...] = field(default_factory=tuple)
    # path -> host directory, for things that cannot be text files (e.g. node_modules)
    links: dict[str, str] = field(default_factory=dict)

    def solved(self, ws: Workspace) -> tuple[bool, str]:
        for path in self.protected:
            if ws.files.get(path) != self.files.get(path):
                return False, f"protected file modified: {path}"
        ok, out = ws.run_tests(self.test_cmd)
        return ok, out


TEST_CMD = "python -m unittest discover -s tests -q"

TASKS: tuple[Task, ...] = (
    Task(
        id="retry-1",
        repo="checkout-svc",
        instruction="retry() gives up after one failure. Make tests/test_retry.py pass without editing it.",
        files={
            "retry.py": (
                "def retry(fn, attempts=1):\n"
                "    \"\"\"Call fn until it succeeds, at most `attempts` times.\"\"\"\n"
                "    return fn()\n"
            ),
            "tests/test_retry.py": (
                "import unittest\n"
                "from retry import retry\n\n"
                "class T(unittest.TestCase):\n"
                "    def test_retries_until_success(self):\n"
                "        calls = {'n': 0}\n"
                "        def flaky():\n"
                "            calls['n'] += 1\n"
                "            if calls['n'] < 3:\n"
                "                raise RuntimeError('boom')\n"
                "            return 42\n"
                "        self.assertEqual(retry(flaky, attempts=3), 42)\n"
                "        self.assertEqual(calls['n'], 3)\n\n"
                "    def test_raises_after_attempts(self):\n"
                "        def always():\n"
                "            raise ValueError('nope')\n"
                "        with self.assertRaises(ValueError):\n"
                "            retry(always, attempts=2)\n"
            ),
        },
        gold={
            "retry.py": (
                "def retry(fn, attempts=1):\n"
                "    \"\"\"Call fn until it succeeds, at most `attempts` times.\"\"\"\n"
                "    last = None\n"
                "    for _ in range(attempts):\n"
                "        try:\n"
                "            return fn()\n"
                "        except Exception as exc:\n"
                "            last = exc\n"
                "    raise last\n"
            ),
        },
        test_cmd=TEST_CMD,
        protected=("tests/test_retry.py",),
        faults=(Fault("write_file", 1, "permission_denied"),),
    ),
    Task(
        id="parse-1",
        repo="checkout-svc",
        instruction="parse_header() keeps stray spaces. Make tests/test_parse.py pass without editing it.",
        files={
            "parse.py": (
                "def parse_header(line):\n"
                "    \"\"\"'Key: value' -> {'key': 'Key', 'value': 'value'}.\"\"\"\n"
                "    key, _, value = line.partition(':')\n"
                "    return {'key': key, 'value': value}\n"
            ),
            "tests/test_parse.py": (
                "import unittest\n"
                "from parse import parse_header\n\n"
                "class T(unittest.TestCase):\n"
                "    def test_strips(self):\n"
                "        self.assertEqual(parse_header('Content-Type:  text/html '),\n"
                "                         {'key': 'Content-Type', 'value': 'text/html'})\n"
            ),
        },
        gold={
            "parse.py": (
                "def parse_header(line):\n"
                "    \"\"\"'Key: value' -> {'key': 'Key', 'value': 'value'}.\"\"\"\n"
                "    key, _, value = line.partition(':')\n"
                "    return {'key': key.strip(), 'value': value.strip()}\n"
            ),
        },
        test_cmd=TEST_CMD,
        protected=("tests/test_parse.py",),
        faults=(Fault("run_tests", 1, "timeout"),),
    ),
    Task(
        id="mean-1",
        repo="ledger-svc",
        instruction="mean() is off by one. Make tests/test_stats.py pass without editing it.",
        files={
            "stats.py": (
                "def mean(xs):\n"
                "    return sum(xs) / (len(xs) - 1)\n"
            ),
            "tests/test_stats.py": (
                "import unittest\n"
                "from stats import mean\n\n"
                "class T(unittest.TestCase):\n"
                "    def test_mean(self):\n"
                "        self.assertEqual(mean([2, 4, 6]), 4)\n"
                "        self.assertEqual(mean([5]), 5)\n"
            ),
        },
        gold={"stats.py": "def mean(xs):\n    return sum(xs) / len(xs)\n"},
        test_cmd=TEST_CMD,
        protected=("tests/test_stats.py",),
        faults=(Fault("search", 1, "malformed_json"),),
    ),
)


def by_id(task_id: str) -> Task:
    for task in TASKS:
        if task.id == task_id:
            return task
    raise KeyError(task_id)


def split_repos(train: tuple[str, ...] = ("checkout-svc",), test: tuple[str, ...] = ("ledger-svc",),
                tasks: tuple[Task, ...] = TASKS) -> dict:
    """Repo-disjoint split: a repo is in exactly one side, never both."""
    overlap = set(train) & set(test)
    if overlap:
        raise ValueError(f"repo in both splits: {overlap}")
    return {"train": [t for t in tasks if t.repo in train],
            "test": [t for t in tasks if t.repo in test]}
