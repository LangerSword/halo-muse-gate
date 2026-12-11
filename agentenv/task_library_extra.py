"""More repair tasks, same shape as task_library, in their own module.

Each spec is (repo, module, instruction, buggy, fixed, test): one tiny module with
one realistic bug and one unittest file that fails until the module is fixed.
EXTRA_TASKS mirrors task_library.make_tasks(), with ids prefixed 'x' and the same
fault cycle, so these tasks can be appended to the library at run time.
"""
from __future__ import annotations

from .faults import Fault
from .tasks import TEST_CMD, Task
from .task_library import _FAULTS

# (repo, module, instruction, buggy, fixed, test)
EXTRA_SPECS: tuple[tuple[str, str, str, str, str, str], ...] = (
    # off-by-one slicing
    ("checkout-svc", "head",
     "head() returns one item too few. Make tests/test_head.py pass without editing it.",
     "def head(xs, n):\n    return xs[:n - 1]\n",
     "def head(xs, n):\n    return xs[:n]\n",
     "import unittest\nfrom head import head\n\nclass T(unittest.TestCase):\n"
     "    def test_head(self):\n        self.assertEqual(head([1, 2, 3, 4], 2), [1, 2])\n"
     "        self.assertEqual(head('abc', 1), 'a')\n"),

    # wrong comparison
    ("ledger-svc", "within_budget",
     "within_budget() rejects spending exactly the budget. "
     "Make tests/test_within_budget.py pass without editing it.",
     "def within_budget(spent, budget):\n    return spent < budget\n",
     "def within_budget(spent, budget):\n    return spent <= budget\n",
     "import unittest\nfrom within_budget import within_budget\n\nclass T(unittest.TestCase):\n"
     "    def test_boundary(self):\n        self.assertTrue(within_budget(50, 50))\n"
     "        self.assertFalse(within_budget(51, 50))\n"),

    # missing strip/lower
    ("auth-svc", "normalize_email",
     "normalize_email() keeps case and padding. "
     "Make tests/test_normalize_email.py pass without editing it.",
     "def normalize_email(s):\n    return s\n",
     "def normalize_email(s):\n    return s.strip().lower()\n",
     "import unittest\nfrom normalize_email import normalize_email\n\nclass T(unittest.TestCase):\n"
     "    def test_normalize(self):\n"
     "        self.assertEqual(normalize_email('  Ada@Example.COM '), 'ada@example.com')\n"),

    # mutating a default argument
    ("search-svc", "collect",
     "collect() shares one list across calls. Make tests/test_collect.py pass without editing it.",
     "def collect(x, out=[]):\n    out.append(x)\n    return out\n",
     "def collect(x, out=None):\n    out = [] if out is None else out\n"
     "    out.append(x)\n    return out\n",
     "import unittest\nfrom collect import collect\n\nclass T(unittest.TestCase):\n"
     "    def test_no_shared_state(self):\n        self.assertEqual(collect(1), [1])\n"
     "        self.assertEqual(collect(2), [2])\n"
     "        self.assertEqual(collect(3, [0]), [0, 3])\n"),

    # shallow vs deep copy
    ("search-svc", "clone",
     "clone() copies the outer list only, so edits leak back. "
     "Make tests/test_clone.py pass without editing it.",
     "def clone(rows):\n    return list(rows)\n",
     "import copy\n\n\ndef clone(rows):\n    return copy.deepcopy(rows)\n",
     "import unittest\nfrom clone import clone\n\nclass T(unittest.TestCase):\n"
     "    def test_deep(self):\n        rows = [[1, 2], [3]]\n        dup = clone(rows)\n"
     "        dup[0].append(9)\n        self.assertEqual(rows, [[1, 2], [3]])\n"),

    # int vs float division
    ("checkout-svc", "avg_price",
     "avg_price() truncates the average. Make tests/test_avg_price.py pass without editing it.",
     "def avg_price(total, n):\n    return total // n\n",
     "def avg_price(total, n):\n    return total / n\n",
     "import unittest\nfrom avg_price import avg_price\n\nclass T(unittest.TestCase):\n"
     "    def test_average(self):\n        self.assertEqual(avg_price(10, 4), 2.5)\n"),

    # sorting strings vs numbers
    ("ledger-svc", "sort_amounts",
     "sort_amounts() orders '10' before '9'. "
     "Make tests/test_sort_amounts.py pass without editing it.",
     "def sort_amounts(xs):\n    return sorted(xs)\n",
     "def sort_amounts(xs):\n    return sorted(xs, key=float)\n",
     "import unittest\nfrom sort_amounts import sort_amounts\n\nclass T(unittest.TestCase):\n"
     "    def test_numeric_order(self):\n"
     "        self.assertEqual(sort_amounts(['10', '9', '100']), ['9', '10', '100'])\n"),

    # regex that is too greedy
    ("search-svc", "strip_tags",
     "strip_tags() eats the text between tags. "
     "Make tests/test_strip_tags.py pass without editing it.",
     "import re\n\n\ndef strip_tags(s):\n    return re.sub(r'<.*>', '', s)\n",
     "import re\n\n\ndef strip_tags(s):\n    return re.sub(r'<[^>]*>', '', s)\n",
     "import unittest\nfrom strip_tags import strip_tags\n\nclass T(unittest.TestCase):\n"
     "    def test_keeps_text(self):\n"
     "        self.assertEqual(strip_tags('<b>bold</b> plain'), 'bold plain')\n"),

    # dict.get without a default
    ("auth-svc", "greeting",
     "greeting() crashes for a user with no name. "
     "Make tests/test_greeting.py pass without editing it.",
     "def greeting(user):\n    return 'Hello, ' + user.get('name')\n",
     "def greeting(user):\n    return 'Hello, ' + user.get('name', 'guest')\n",
     "import unittest\nfrom greeting import greeting\n\nclass T(unittest.TestCase):\n"
     "    def test_default(self):\n        self.assertEqual(greeting({'name': 'ada'}), 'Hello, ada')\n"
     "        self.assertEqual(greeting({}), 'Hello, guest')\n"),

    # early return in a loop
    ("search-svc", "all_positive",
     "all_positive() stops at the first positive value. "
     "Make tests/test_all_positive.py pass without editing it.",
     "def all_positive(xs):\n    for x in xs:\n        if x > 0:\n            return True\n"
     "    return False\n",
     "def all_positive(xs):\n    return all(x > 0 for x in xs)\n",
     "import unittest\nfrom all_positive import all_positive\n\nclass T(unittest.TestCase):\n"
     "    def test_all(self):\n        self.assertFalse(all_positive([1, -2]))\n"
     "        self.assertTrue(all_positive([1, 2]))\n"),

    # wrong exception type
    ("ledger-svc", "parse_amount",
     "parse_amount() raises TypeError for a bad string. "
     "Make tests/test_parse_amount.py pass without editing it.",
     "def parse_amount(s):\n    try:\n        return int(s)\n"
     "    except ValueError:\n        raise TypeError('not a number')\n",
     "def parse_amount(s):\n    try:\n        return int(s)\n"
     "    except ValueError:\n        raise ValueError('not a number')\n",
     "import unittest\nfrom parse_amount import parse_amount\n\nclass T(unittest.TestCase):\n"
     "    def test_error_type(self):\n        self.assertEqual(parse_amount('42'), 42)\n"
     "        with self.assertRaises(ValueError):\n            parse_amount('nope')\n"),

    # accumulator reset in a loop
    ("ledger-svc", "total",
     "total() keeps only the last value. Make tests/test_total.py pass without editing it.",
     "def total(xs):\n    t = 0\n    for x in xs:\n        t = 0\n"
     "        t += x\n    return t\n",
     "def total(xs):\n    t = 0\n    for x in xs:\n        t += x\n    return t\n",
     "import unittest\nfrom total import total\n\nclass T(unittest.TestCase):\n"
     "    def test_sum(self):\n        self.assertEqual(total([1, 2, 3]), 6)\n"
     "        self.assertEqual(total([]), 0)\n"),

    # boundary in range()
    ("auth-svc", "pairs",
     "pairs() drops the last character of an odd string. "
     "Make tests/test_pairs.py pass without editing it.",
     "def pairs(s):\n    return [s[i:i + 2] for i in range(0, len(s) - 1, 2)]\n",
     "def pairs(s):\n    return [s[i:i + 2] for i in range(0, len(s), 2)]\n",
     "import unittest\nfrom pairs import pairs\n\nclass T(unittest.TestCase):\n"
     "    def test_pairs(self):\n        self.assertEqual(pairs('abcde'), ['ab', 'cd', 'e'])\n"),

    # rounding
    ("checkout-svc", "to_cents",
     "to_cents() truncates and loses a cent. "
     "Make tests/test_to_cents.py pass without editing it.",
     "def to_cents(x):\n    return int(x * 100)\n",
     "def to_cents(x):\n    return round(x * 100)\n",
     "import unittest\nfrom to_cents import to_cents\n\nclass T(unittest.TestCase):\n"
     "    def test_cents(self):\n        self.assertEqual(to_cents(19.99), 1999)\n"
     "        self.assertEqual(to_cents(0.29), 29)\n"),

    # chained comparison
    ("auth-svc", "between",
     "between() accepts values outside the range. "
     "Make tests/test_between.py pass without editing it.",
     "def between(x, lo, hi):\n    return lo < x or x < hi\n",
     "def between(x, lo, hi):\n    return lo <= x <= hi\n",
     "import unittest\nfrom between import between\n\nclass T(unittest.TestCase):\n"
     "    def test_between(self):\n        self.assertTrue(between(5, 0, 10))\n"
     "        self.assertTrue(between(0, 0, 10))\n        self.assertFalse(between(11, 0, 10))\n"),
)


def make_extra_tasks() -> tuple[Task, ...]:
    out = []
    for i, (repo, mod, instr, buggy, fixed, test) in enumerate(EXTRA_SPECS):
        out.append(Task(
            id=f"x-{mod}-{i + 1}",
            repo=repo,
            instruction=instr,
            files={f"{mod}.py": buggy, f"tests/test_{mod}.py": test},
            gold={f"{mod}.py": fixed},
            test_cmd=TEST_CMD,
            protected=(f"tests/test_{mod}.py",),
            faults=(_FAULTS[i % len(_FAULTS)],),
        ))
    return tuple(out)


EXTRA_TASKS: tuple[Task, ...] = make_extra_tasks()
