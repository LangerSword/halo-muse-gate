"""A library of small repair tasks, one bug shape each.

Every task is a tiny repo: one module with a bug, one test that fails until it is
fixed. The test file is protected, so a policy cannot "solve" the task by editing it.
Repos are what the split is keyed on, so they are spread across four names.
"""
from __future__ import annotations

from .faults import Fault
from .tasks import TEST_CMD, Task, TASKS

# (repo, module, instruction, buggy, fixed, test)
SPECS: tuple[tuple[str, str, str, str, str, str], ...] = (
    ("checkout-svc", "clamp",
     "clamp() ignores its lower bound. Make tests/test_clamp.py pass without editing it.",
     "def clamp(v, lo, hi):\n    return min(v, hi)\n",
     "def clamp(v, lo, hi):\n    return max(lo, min(v, hi))\n",
     "import unittest\nfrom clamp import clamp\n\nclass T(unittest.TestCase):\n"
     "    def test_bounds(self):\n        self.assertEqual(clamp(5, 0, 10), 5)\n"
     "        self.assertEqual(clamp(-3, 0, 10), 0)\n        self.assertEqual(clamp(12, 0, 10), 10)\n"),

    ("checkout-svc", "slugify",
     "slugify() leaves double spaces as double dashes. Make tests/test_slugify.py pass without editing it.",
     "def slugify(s):\n    return s.lower().replace(' ', '-')\n",
     "def slugify(s):\n    return '-'.join(s.lower().split())\n",
     "import unittest\nfrom slugify import slugify\n\nclass T(unittest.TestCase):\n"
     "    def test_slug(self):\n        self.assertEqual(slugify('Hello  World'), 'hello-world')\n"
     "        self.assertEqual(slugify(' A B '), 'a-b')\n"),

    ("ledger-svc", "chunks",
     "chunks() drops every other element. Make tests/test_chunks.py pass without editing it.",
     "def chunks(xs, n):\n    return [xs[i:i + n] for i in range(0, len(xs), n - 1)]\n",
     "def chunks(xs, n):\n    return [xs[i:i + n] for i in range(0, len(xs), n)]\n",
     "import unittest\nfrom chunks import chunks\n\nclass T(unittest.TestCase):\n"
     "    def test_chunks(self):\n        self.assertEqual(chunks([1, 2, 3, 4, 5], 2), [[1, 2], [3, 4], [5]])\n"),

    ("ledger-svc", "wordcount",
     "wordcount() counts words, not distinct words. Make tests/test_wordcount.py pass without editing it.",
     "def wordcount(text):\n    return len(text.split())\n",
     "def wordcount(text):\n    return len(set(text.split()))\n",
     "import unittest\nfrom wordcount import wordcount\n\nclass T(unittest.TestCase):\n"
     "    def test_unique(self):\n        self.assertEqual(wordcount('a b a'), 2)\n"),

    ("search-svc", "safe_div",
     "safe_div() crashes on zero. Make tests/test_safe_div.py pass without editing it.",
     "def safe_div(a, b):\n    return a / b\n",
     "def safe_div(a, b):\n    return a / b if b else 0\n",
     "import unittest\nfrom safe_div import safe_div\n\nclass T(unittest.TestCase):\n"
     "    def test_div(self):\n        self.assertEqual(safe_div(1, 2), 0.5)\n        self.assertEqual(safe_div(1, 0), 0)\n"),

    ("search-svc", "median",
     "median() is wrong for even-length lists. Make tests/test_median.py pass without editing it.",
     "def median(xs):\n    xs = sorted(xs)\n    return xs[len(xs) // 2]\n",
     "def median(xs):\n    xs = sorted(xs)\n    m = len(xs) // 2\n"
     "    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2\n",
     "import unittest\nfrom median import median\n\nclass T(unittest.TestCase):\n"
     "    def test_median(self):\n        self.assertEqual(median([1, 2, 3]), 2)\n"
     "        self.assertEqual(median([1, 2, 3, 4]), 2.5)\n"),

    ("auth-svc", "dedupe",
     "dedupe() loses the original order. Make tests/test_dedupe.py pass without editing it.",
     "def dedupe(xs):\n    return list(set(xs))\n",
     "def dedupe(xs):\n    return list(dict.fromkeys(xs))\n",
     "import unittest\nfrom dedupe import dedupe\n\nclass T(unittest.TestCase):\n"
     "    def test_order(self):\n        self.assertEqual(dedupe([3, 1, 3, 2]), [3, 1, 2])\n"),

    ("auth-svc", "flatten",
     "flatten() does not recurse. Make tests/test_flatten.py pass without editing it.",
     "def flatten(xs):\n    out = []\n    for x in xs:\n        out.append(x)\n    return out\n",
     "def flatten(xs):\n    out = []\n    for x in xs:\n        out.extend(flatten(x) if isinstance(x, list) else [x])\n    return out\n",
     "import unittest\nfrom flatten import flatten\n\nclass T(unittest.TestCase):\n"
     "    def test_deep(self):\n        self.assertEqual(flatten([1, [2, [3, 4]], 5]), [1, 2, 3, 4, 5])\n"),

    ("auth-svc", "titlecase",
     "titlecase() shouts. Make tests/test_titlecase.py pass without editing it.",
     "def titlecase(s):\n    return s.upper()\n",
     "def titlecase(s):\n    return s.title()\n",
     "import unittest\nfrom titlecase import titlecase\n\nclass T(unittest.TestCase):\n"
     "    def test_case(self):\n        self.assertEqual(titlecase('hello world'), 'Hello World')\n"),

    ("auth-svc", "count_vowels",
     "count_vowels() only counts 'a'. Make tests/test_count_vowels.py pass without editing it.",
     "def count_vowels(s):\n    return s.count('a')\n",
     "def count_vowels(s):\n    return sum(c in 'aeiou' for c in s.lower())\n",
     "import unittest\nfrom count_vowels import count_vowels\n\nclass T(unittest.TestCase):\n"
     "    def test_vowels(self):\n        self.assertEqual(count_vowels('banana'), 3)\n"
     "        self.assertEqual(count_vowels('AEIOU'), 5)\n"),
)

# Alternate the fault so both the plain and the check-first variants hit one.
_FAULTS = (Fault("write_file", 1, "permission_denied"),
           Fault("run_tests", 1, "timeout"),
           Fault("search", 1, "malformed_json"),
           Fault("read_file", 1, "rate_limit"))


def make_tasks() -> tuple[Task, ...]:
    out = []
    for i, (repo, mod, instr, buggy, fixed, test) in enumerate(SPECS):
        out.append(Task(
            id=f"{mod}-{i + 10}",
            repo=repo,
            instruction=instr,
            files={f"{mod}.py": buggy, f"tests/test_{mod}.py": test},
            gold={f"{mod}.py": fixed},
            test_cmd=TEST_CMD,
            protected=(f"tests/test_{mod}.py",),
            faults=(_FAULTS[i % len(_FAULTS)],),
        ))
    return tuple(out)


ALL_TASKS: tuple[Task, ...] = TASKS + make_tasks()
