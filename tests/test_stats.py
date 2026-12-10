"""Tests for the paired statistics. Exact values, not vibes."""
import unittest

from stats import bootstrap_diff, mcnemar_exact


class McNemarTest(unittest.TestCase):
    def test_no_discordant_pairs(self):
        self.assertEqual(mcnemar_exact(0, 0), 1.0)

    def test_symmetric(self):
        self.assertEqual(mcnemar_exact(3, 1), mcnemar_exact(1, 3))

    def test_known_values(self):
        # n = 6, k = 1: 2 * (1 + 6) / 64
        self.assertAlmostEqual(mcnemar_exact(5, 1), 2 * 7 / 64, places=6)
        # n = 10, k = 0: 2 * 1 / 1024
        self.assertAlmostEqual(mcnemar_exact(10, 0), 2 / 1024, places=6)
        self.assertEqual(mcnemar_exact(1, 1), 1.0)

    def test_balanced_is_not_significant(self):
        self.assertGreater(mcnemar_exact(4, 3), 0.05)
        self.assertLess(mcnemar_exact(8, 0), 0.05)


class BootstrapTest(unittest.TestCase):
    def test_interval_brackets_the_point(self):
        base = [True, False, True, False, True, False]
        tuned = [True, True, True, True, True, True]
        point, lo, hi = bootstrap_diff(base, tuned)
        self.assertAlmostEqual(point, 0.5)
        self.assertLess(lo, point)
        self.assertGreater(hi, point)

    def test_identical_arms_have_zero_difference(self):
        arm = [True, False, True, True]
        point, lo, hi = bootstrap_diff(arm, arm)
        self.assertEqual((point, lo, hi), (0.0, 0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
