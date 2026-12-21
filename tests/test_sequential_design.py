# SPDX-License-Identifier: Apache-2.0
"""The pre-registered sequential stopping rule (docs/PROVISIONAL-TIER.md) spends 0.025."""
import math
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "benchmarks", "aidev"))

import sequential_design as sd  # noqa: E402


class TestSequentialDesign(unittest.TestCase):
    def test_spending_function(self):
        self.assertAlmostEqual(sd.spent(1.0), 0.025, places=6)
        self.assertLess(sd.spent(0.25), 1e-4)
        self.assertAlmostEqual(sd.spent(0.5), 0.00153, places=4)
        self.assertAlmostEqual(sd.spent(0.75), 0.00965, places=4)

    def test_boundaries_keep_the_false_positive_rate(self):
        rng = random.Random(20270113)
        n, hits = 100000, 0
        for _ in range(n):
            s = 0.0
            for k, b in enumerate(sd.EFFICACY_Z):
                s += rng.gauss(0, 1)
                if s / math.sqrt(k + 1) >= b:
                    hits += 1
                    break
        self.assertLess(abs(hits / n - sd.ALPHA), 0.0025)

    def test_decisions(self):
        self.assertEqual(sd.decide(1, 3.0, 400, 40), "continue")       # early look needs 4.333
        self.assertEqual(sd.decide(1, -2.0, 400, 40), "continue")      # no futility at look 1
        self.assertEqual(sd.decide(2, 3.0, 400, 40), "better")
        self.assertEqual(sd.decide(2, 3.0, 150, 40), "continue")       # sample floor
        self.assertEqual(sd.decide(3, -0.1, 400, 40), "worse")
        self.assertEqual(sd.decide(4, 1.9, 400, 40), "insufficient")
        self.assertEqual(sd.decide(2, 3.0, 400, 40, at_cap=True, events=8), "insufficient")
        self.assertEqual(sd.decide(2, 1.0, 400, 40, at_cap=True, events=12), "insufficient")
        with self.assertRaises(ValueError):
            sd.decide(5, 1.0, 400, 40)


if __name__ == "__main__":
    unittest.main()
