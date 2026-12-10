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

    # --- held-out repo: search-svc owns these, so the eval set is 6 tasks, not 2 ---
    ("search-svc", "unique_names",
     "unique_names() returns duplicates. Make tests/test_unique_names.py pass without editing it.",
     "def unique_names(xs):\n    return [x for x in xs]\n",
     "def unique_names(xs):\n    return list(dict.fromkeys(xs))\n",
     "import unittest\nfrom unique_names import unique_names\n\nclass T(unittest.TestCase):\n"
     "    def test_unique(self):\n        self.assertEqual(unique_names(['a', 'b', 'a']), ['a', 'b'])\n"),

    ("search-svc", "trim_prefix",
     "trim_prefix() cuts from the front even when the prefix is absent. Make tests/test_trim_prefix.py pass without editing it.",
     "def trim_prefix(s, p):\n    return s[len(p):]\n",
     "def trim_prefix(s, p):\n    return s[len(p):] if s.startswith(p) else s\n",
     "import unittest\nfrom trim_prefix import trim_prefix\n\nclass T(unittest.TestCase):\n"
     "    def test_trim(self):\n        self.assertEqual(trim_prefix('unhappy', 'happy'), 'unhappy')\n"
     "        self.assertEqual(trim_prefix('happyday', 'happy'), 'day')\n"),

    ("search-svc", "percent",
     "percent() returns a fraction and crashes on zero. Make tests/test_percent.py pass without editing it.",
     "def percent(part, whole):\n    return part / whole\n",
     "def percent(part, whole):\n    return round(100 * part / whole, 1) if whole else 0.0\n",
     "import unittest\nfrom percent import percent\n\nclass T(unittest.TestCase):\n"
     "    def test_percent(self):\n        self.assertEqual(percent(1, 4), 25.0)\n        self.assertEqual(percent(1, 0), 0.0)\n"),

    ("search-svc", "is_palindrome",
     "is_palindrome() rejects 'Race car'. Make tests/test_is_palindrome.py pass without editing it.",
     "def is_palindrome(s):\n    return s == s[::-1]\n",
     "def is_palindrome(s):\n    t = [c.lower() for c in s if c.isalnum()]\n    return t == t[::-1]\n",
     "import unittest\nfrom is_palindrome import is_palindrome\n\nclass T(unittest.TestCase):\n"
     "    def test_pal(self):\n        self.assertTrue(is_palindrome('Race car'))\n"
     "        self.assertFalse(is_palindrome('abc'))\n"),

    # --- training repos ---
    ("auth-svc", "hex_to_rgb",
     "hex_to_rgb() fails on a '#' prefix. Make tests/test_hex_to_rgb.py pass without editing it.",
     "def hex_to_rgb(h):\n    return tuple(int(h[i:i + 2], 16) for i in range(0, 6, 2))\n",
     "def hex_to_rgb(h):\n    h = h.lstrip('#')\n    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))\n",
     "import unittest\nfrom hex_to_rgb import hex_to_rgb\n\nclass T(unittest.TestCase):\n"
     "    def test_hex(self):\n        self.assertEqual(hex_to_rgb('#ff8800'), (255, 136, 0))\n"),

    ("ledger-svc", "max_by",
     "max_by() ignores its key. Make tests/test_max_by.py pass without editing it.",
     "def max_by(xs, key):\n    return max(xs)\n",
     "def max_by(xs, key):\n    return max(xs, key=key)\n",
     "import unittest\nfrom max_by import max_by\n\nclass T(unittest.TestCase):\n"
     "    def test_key(self):\n        self.assertEqual(max_by(['zz', 'a', 'bbb'], key=len), 'bbb')\n"),

    ("checkout-svc", "parse_bool",
     "parse_bool() treats 'false' as true. Make tests/test_parse_bool.py pass without editing it.",
     "def parse_bool(s):\n    return bool(s)\n",
     "def parse_bool(s):\n    return s.strip().lower() in ('1', 'true', 'yes', 'on')\n",
     "import unittest\nfrom parse_bool import parse_bool\n\nclass T(unittest.TestCase):\n"
     "    def test_bool(self):\n        self.assertFalse(parse_bool('false'))\n        self.assertTrue(parse_bool('Yes'))\n"),

    ("ledger-svc", "round_half_up",
     "round_half_up() truncates. Make tests/test_round_half_up.py pass without editing it.",
     "def round_half_up(x):\n    return int(x)\n",
     "import math\n\n\ndef round_half_up(x):\n    return math.floor(x + 0.5)\n",
     "import unittest\nfrom round_half_up import round_half_up\n\nclass T(unittest.TestCase):\n"
     "    def test_round(self):\n        self.assertEqual(round_half_up(2.5), 3)\n        self.assertEqual(round_half_up(2.4), 2)\n"),

    ("checkout-svc", "split_csv",
     "split_csv() keeps stray spaces and empty fields. Make tests/test_split_csv.py pass without editing it.",
     "def split_csv(s):\n    return s.split(',')\n",
     "def split_csv(s):\n    return [p.strip() for p in s.split(',') if p.strip()]\n",
     "import unittest\nfrom split_csv import split_csv\n\nclass T(unittest.TestCase):\n"
     "    def test_csv(self):\n        self.assertEqual(split_csv('a, b ,c'), ['a', 'b', 'c'])\n"
     "        self.assertEqual(split_csv('a,,b'), ['a', 'b'])\n"),

    # --- held-out repo grows: the eval is only as good as its task count ---
    ("search-svc", "last_word",
     "last_word() returns the first word. Make tests/test_last_word.py pass without editing it.",
     "def last_word(s):\n    return s.split()[0]\n",
     "def last_word(s):\n    return s.split()[-1]\n",
     "import unittest\nfrom last_word import last_word\n\nclass T(unittest.TestCase):\n"
     "    def test_last(self):\n        self.assertEqual(last_word('a b c'), 'c')\n"),

    ("search-svc", "truncate",
     "truncate() drops one character too many. Make tests/test_truncate.py pass without editing it.",
     "def truncate(s, n):\n    return s[:n - 1]\n",
     "def truncate(s, n):\n    return s[:n]\n",
     "import unittest\nfrom truncate import truncate\n\nclass T(unittest.TestCase):\n"
     "    def test_truncate(self):\n        self.assertEqual(truncate('abcdef', 3), 'abc')\n"),

    ("search-svc", "zip_dict",
     "zip_dict() ignores the values. Make tests/test_zip_dict.py pass without editing it.",
     "def zip_dict(keys, vals):\n    return dict(keys)\n",
     "def zip_dict(keys, vals):\n    return dict(zip(keys, vals))\n",
     "import unittest\nfrom zip_dict import zip_dict\n\nclass T(unittest.TestCase):\n"
     "    def test_zip(self):\n        self.assertEqual(zip_dict(['a', 'b'], [1, 2]), {'a': 1, 'b': 2})\n"),

    ("search-svc", "even_only",
     "even_only() keeps the odd numbers. Make tests/test_even_only.py pass without editing it.",
     "def even_only(xs):\n    return [x for x in xs if x % 2]\n",
     "def even_only(xs):\n    return [x for x in xs if not x % 2]\n",
     "import unittest\nfrom even_only import even_only\n\nclass T(unittest.TestCase):\n"
     "    def test_even(self):\n        self.assertEqual(even_only([1, 2, 3, 4]), [2, 4])\n"),

    ("search-svc", "capitalize_first",
     "capitalize_first() capitalises every word. Make tests/test_capitalize_first.py pass without editing it.",
     "def capitalize_first(s):\n    return s.title()\n",
     "def capitalize_first(s):\n    return s[:1].upper() + s[1:]\n",
     "import unittest\nfrom capitalize_first import capitalize_first\n\nclass T(unittest.TestCase):\n"
     "    def test_first(self):\n        self.assertEqual(capitalize_first('hello world'), 'Hello world')\n"),

    ("search-svc", "index_of",
     "index_of() is off by one. Make tests/test_index_of.py pass without editing it.",
     "def index_of(xs, x):\n    return xs.index(x) + 1\n",
     "def index_of(xs, x):\n    return xs.index(x)\n",
     "import unittest\nfrom index_of import index_of\n\nclass T(unittest.TestCase):\n"
     "    def test_index(self):\n        self.assertEqual(index_of([5, 7], 7), 1)\n        self.assertEqual(index_of(['a'], 'a'), 0)\n"),

    ("search-svc", "sum_even",
     "sum_even() sums everything. Make tests/test_sum_even.py pass without editing it.",
     "def sum_even(xs):\n    return sum(xs)\n",
     "def sum_even(xs):\n    return sum(x for x in xs if x % 2 == 0)\n",
     "import unittest\nfrom sum_even import sum_even\n\nclass T(unittest.TestCase):\n"
     "    def test_sum(self):\n        self.assertEqual(sum_even([1, 2, 3, 4]), 6)\n"),

    ("search-svc", "repeat_str",
     "repeat_str() repeats one time too few. Make tests/test_repeat_str.py pass without editing it.",
     "def repeat_str(s, n):\n    return s * (n - 1)\n",
     "def repeat_str(s, n):\n    return s * n\n",
     "import unittest\nfrom repeat_str import repeat_str\n\nclass T(unittest.TestCase):\n"
     "    def test_repeat(self):\n        self.assertEqual(repeat_str('ab', 3), 'ababab')\n        self.assertEqual(repeat_str('x', 0), '')\n"),

    # --- training repos ---
    ("auth-svc", "tokenize",
     "tokenize() splits on the wrong separator and keeps spaces. Make tests/test_tokenize.py pass without editing it.",
     "def tokenize(h):\n    return h.split(';')\n",
     "def tokenize(h):\n    return [p.strip() for p in h.split(',')]\n",
     "import unittest\nfrom tokenize import tokenize\n\nclass T(unittest.TestCase):\n"
     "    def test_tokens(self):\n        self.assertEqual(tokenize('a, b'), ['a', 'b'])\n"),

    ("auth-svc", "is_strong",
     "is_strong() accepts a password with no digit. Make tests/test_is_strong.py pass without editing it.",
     "def is_strong(pw):\n    return len(pw) >= 8\n",
     "def is_strong(pw):\n    return len(pw) >= 8 and any(c.isdigit() for c in pw)\n",
     "import unittest\nfrom is_strong import is_strong\n\nclass T(unittest.TestCase):\n"
     "    def test_strong(self):\n        self.assertFalse(is_strong('abcdefgh'))\n        self.assertTrue(is_strong('abcdefg1'))\n"),

    ("auth-svc", "mask_key",
     "mask_key() returns the secret unchanged. Make tests/test_mask_key.py pass without editing it.",
     "def mask_key(k):\n    return k\n",
     "def mask_key(k):\n    if len(k) <= 8:\n        return '*' * len(k)\n    return k[:4] + '*' * (len(k) - 8) + k[-4:]\n",
     "import unittest\nfrom mask_key import mask_key\n\nclass T(unittest.TestCase):\n"
     "    def test_mask(self):\n        self.assertEqual(mask_key('sk-1234567890'), 'sk-1*****7890')\n"
     "        self.assertEqual(mask_key('short'), '*****')\n"),

    ("ledger-svc", "running_total",
     "running_total() returns one number instead of the running list. Make tests/test_running_total.py pass without editing it.",
     "def running_total(xs):\n    t = 0\n    for x in xs:\n        t += x\n    return t\n",
     "def running_total(xs):\n    out, t = [], 0\n    for x in xs:\n        t += x\n        out.append(t)\n    return out\n",
     "import unittest\nfrom running_total import running_total\n\nclass T(unittest.TestCase):\n"
     "    def test_running(self):\n        self.assertEqual(running_total([1, 2, 3]), [1, 3, 6])\n"),

    ("ledger-svc", "balance",
     "balance() subtracts the wrong way round. Make tests/test_balance.py pass without editing it.",
     "def balance(credits, debits):\n    return debits - credits\n",
     "def balance(credits, debits):\n    return credits - debits\n",
     "import unittest\nfrom balance import balance\n\nclass T(unittest.TestCase):\n"
     "    def test_balance(self):\n        self.assertEqual(balance(100, 30), 70)\n"),

    ("ledger-svc", "top_n",
     "top_n() returns the smallest values. Make tests/test_top_n.py pass without editing it.",
     "def top_n(xs, n):\n    return sorted(xs)[:n]\n",
     "def top_n(xs, n):\n    return sorted(xs, reverse=True)[:n]\n",
     "import unittest\nfrom top_n import top_n\n\nclass T(unittest.TestCase):\n"
     "    def test_top(self):\n        self.assertEqual(top_n([3, 9, 1], 2), [9, 3])\n"),

    ("checkout-svc", "price_with_tax",
     "price_with_tax() forgets the tax. Make tests/test_price_with_tax.py pass without editing it.",
     "def price_with_tax(p, rate):\n    return p\n",
     "def price_with_tax(p, rate):\n    return round(p * (1 + rate), 2)\n",
     "import unittest\nfrom price_with_tax import price_with_tax\n\nclass T(unittest.TestCase):\n"
     "    def test_tax(self):\n        self.assertEqual(price_with_tax(100, 0.18), 118.0)\n"),

    ("checkout-svc", "cart_total",
     "cart_total() ignores quantity. Make tests/test_cart_total.py pass without editing it.",
     "def cart_total(items):\n    return sum(price for price, _ in items)\n",
     "def cart_total(items):\n    return sum(price * qty for price, qty in items)\n",
     "import unittest\nfrom cart_total import cart_total\n\nclass T(unittest.TestCase):\n"
     "    def test_total(self):\n        self.assertEqual(cart_total([(10, 2), (5, 3)]), 35)\n"),

    ("checkout-svc", "discount",
     "discount() subtracts a percentage as if it were money. Make tests/test_discount.py pass without editing it.",
     "def discount(total, pct):\n    return total - pct\n",
     "def discount(total, pct):\n    return round(total * (1 - pct / 100), 2)\n",
     "import unittest\nfrom discount import discount\n\nclass T(unittest.TestCase):\n"
     "    def test_discount(self):\n        self.assertEqual(discount(200, 10), 180.0)\n"),

    ("checkout-svc", "valid_zip",
     "valid_zip() accepts letters. Make tests/test_valid_zip.py pass without editing it.",
     "def valid_zip(z):\n    return len(z) == 5\n",
     "def valid_zip(z):\n    return len(z) == 5 and z.isdigit()\n",
     "import unittest\nfrom valid_zip import valid_zip\n\nclass T(unittest.TestCase):\n"
     "    def test_zip(self):\n        self.assertTrue(valid_zip('12345'))\n        self.assertFalse(valid_zip('1234a'))\n"),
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

# Multi-bug scenarios: several failing modules per task, so a solution needs many
# turns (run, read, fix, re-run, ...) instead of one write. Gold covers every module.
MULTI_SPECS: tuple[dict, ...] = (
    {"repo": "search-svc", "name": "textkit",
     "instruction": "Three tests fail across textkit (wrap, slug, title). Make the whole suite pass without editing any test.",
     "buggy": {
         "wrap.py": "def wrap(s, n):\n    return s[:n]\n",
         "slug.py": "def slug(s):\n    return s\n",
         "title.py": "def title(s):\n    return s.upper()\n",
     },
     "fixed": {
         "wrap.py": "def wrap(s, n):\n    return '\\n'.join(s[i:i + n] for i in range(0, len(s), n))\n",
         "slug.py": "def slug(s):\n    return '-'.join(s.lower().split())\n",
         "title.py": "def title(s):\n    return s.title()\n",
     },
     "tests": {
         "wrap": "from wrap import wrap\n\nclass T(unittest.TestCase):\n"
                 "    def test_wrap(self):\n        self.assertEqual(wrap('abcdef', 2), 'ab\\ncd\\nef')\n",
         "slug": "from slug import slug\n\nclass T(unittest.TestCase):\n"
                 "    def test_slug(self):\n        self.assertEqual(slug('Hello World'), 'hello-world')\n",
         "title": "from title import title\n\nclass T(unittest.TestCase):\n"
                  "    def test_title(self):\n        self.assertEqual(title('hello world'), 'Hello World')\n",
     }},
    {"repo": "checkout-svc", "name": "money",
     "instruction": "Three tests fail across money (tax, rounding, discount). Make the whole suite pass without editing any test.",
     "buggy": {
         "tax.py": "def with_tax(p, r):\n    return p\n",
         "rounding.py": "def money(x):\n    return int(x)\n",
         "discount.py": "def apply_discount(t, pct):\n    return t - pct\n",
     },
     "fixed": {
         "tax.py": "def with_tax(p, r):\n    return round(p * (1 + r), 2)\n",
         "rounding.py": "def money(x):\n    return round(x + 1e-9, 2)\n",
         "discount.py": "def apply_discount(t, pct):\n    return round(t * (1 - pct / 100), 2)\n",
     },
     "tests": {
         "tax": "from tax import with_tax\n\nclass T(unittest.TestCase):\n"
                "    def test_tax(self):\n        self.assertEqual(with_tax(100, 0.18), 118.0)\n",
         "rounding": "from rounding import money\n\nclass T(unittest.TestCase):\n"
                     "    def test_money(self):\n        self.assertEqual(money(2.345), 2.35)\n"
                     "        self.assertEqual(money(2.344), 2.34)\n",
         "discount": "from discount import apply_discount\n\nclass T(unittest.TestCase):\n"
                     "    def test_discount(self):\n        self.assertEqual(apply_discount(200, 10), 180.0)\n",
     }},
    {"repo": "ledger-svc", "name": "ledger",
     "instruction": "Three tests fail across ledger (running, balance, top). Make the whole suite pass without editing any test.",
     "buggy": {
         "running.py": "def running(xs):\n    t = 0\n    for x in xs:\n        t += x\n    return t\n",
         "balance.py": "def balance(c, d):\n    return d - c\n",
         "top.py": "def top(xs, n):\n    return sorted(xs)[:n]\n",
     },
     "fixed": {
         "running.py": "def running(xs):\n    out, t = [], 0\n    for x in xs:\n        t += x\n        out.append(t)\n    return out\n",
         "balance.py": "def balance(c, d):\n    return c - d\n",
         "top.py": "def top(xs, n):\n    return sorted(xs, reverse=True)[:n]\n",
     },
     "tests": {
         "running": "from running import running\n\nclass T(unittest.TestCase):\n"
                    "    def test_running(self):\n        self.assertEqual(running([1, 2, 3]), [1, 3, 6])\n",
         "balance": "from balance import balance\n\nclass T(unittest.TestCase):\n"
                    "    def test_balance(self):\n        self.assertEqual(balance(100, 30), 70)\n",
         "top": "from top import top\n\nclass T(unittest.TestCase):\n"
                "    def test_top(self):\n        self.assertEqual(top([3, 9, 1], 2), [9, 3])\n",
     }},
)


def make_multi_tasks() -> tuple[Task, ...]:
    out = []
    for i, spec in enumerate(MULTI_SPECS):
        files = dict(spec["buggy"])
        test_files = {}
        for mod, body in spec["tests"].items():
            test_files[f"tests/test_{mod}.py"] = "import unittest\n" + body
        files.update(test_files)
        out.append(Task(
            id=f"{spec['name']}-multi-{i + 1}",
            repo=spec["repo"],
            instruction=spec["instruction"],
            files=files,
            gold=dict(spec["fixed"]),
            test_cmd=TEST_CMD,
            protected=tuple(sorted(test_files)),
            faults=(_FAULTS[(i + 2) % len(_FAULTS)],),
        ))
    return tuple(out)


LONG_HORIZON_TASKS: tuple[Task, ...] = MULTI_TASKS if (MULTI_TASKS := make_multi_tasks()) else ()
EVERY_TASK: tuple[Task, ...] = ALL_TASKS + LONG_HORIZON_TASKS
