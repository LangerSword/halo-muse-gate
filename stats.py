#!/usr/bin/env python3
"""Paired statistics for the two-arm evaluation.

    python3 stats.py results.json     # {"base": [true, ...], "tuned": [true, ...]}
    python3 stats.py --table results.ndjson

Reads paired per-episode outcomes (same task, same seed) and reports:
  * success and recovery per arm
  * McNemar's exact test on the discordant pairs (the right test for paired booleans)
  * a bootstrap 95% interval for the difference in proportions

With a handful of episodes this is the most it can honestly say, and it says it with
a p-value instead of two percentages side by side.
"""
import json
import random
import sys
from math import comb


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact p for b vs c discordant pairs (binomial, p = 0.5)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def bootstrap_diff(a: list[bool], b: list[bool], n: int = 20000, seed: int = 7) -> tuple[float, float, float]:
    rnd = random.Random(seed)
    k = len(a)
    diffs = []
    for _ in range(n):
        idx = [rnd.randrange(k) for _ in range(k)]
        diffs.append(sum(b[i] for i in idx) / k - sum(a[i] for i in idx) / k)
    diffs.sort()
    point = sum(b) / k - sum(a) / k
    return point, diffs[int(.025 * n)], diffs[int(.975 * n)]


def report(name: str, base: list[bool], tuned: list[bool]) -> None:
    assert len(base) == len(tuned), "arms must be paired"
    k = len(base)
    sb, st = sum(base), sum(tuned)
    b = sum(1 for x, y in zip(base, tuned) if x and not y)   # base only
    c = sum(1 for x, y in zip(base, tuned) if y and not x)   # tuned only
    p = mcnemar_exact(b, c)
    point, lo, hi = bootstrap_diff(base, tuned)
    print(f"\n{name}: {k} paired episodes")
    print(f"  base  {sb}/{k} = {sb / k:.1%}")
    print(f"  tuned {st}/{k} = {st / k:.1%}")
    print(f"  discordant: base-only {b}, tuned-only {c}")
    print(f"  difference {point:+.1%}  bootstrap 95% CI [{lo:+.1%}, {hi:+.1%}]")
    print(f"  McNemar exact two-sided p = {p:.3f}  "
          f"{'significant at 0.05' if p < 0.05 else 'NOT significant at 0.05'}")


def main() -> int:
    path = sys.argv[1]
    data = json.load(open(path))
    report("success", [bool(x) for x in data["base"]], [bool(x) for x in data["tuned"]])
    if "base_recovered" in data:
        # recovery is only defined on faulted episodes; keep the pairing
        pairs = [(bool(x), bool(y)) for x, y in zip(data["base_recovered"], data["tuned_recovered"])
                 if x is not None and y is not None]
        if pairs:
            report("recovery", [a for a, _ in pairs], [b for _, b in pairs])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
