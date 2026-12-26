# SPDX-License-Identifier: Apache-2.0
"""The no-channel baseline quoted in docs/decisions/0001-rating-eligibility.md reproduces."""
import contextlib
import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "benchmarks", "aidev"))

import baseline_check  # noqa: E402


class TestBaselineCheck(unittest.TestCase):
    def test_numbers_in_the_decision_record(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(baseline_check.main(), 0)
        d = json.loads(out.getvalue())
        self.assertEqual(d["cohort_channels"], 549)
        self.assertEqual(d["baseline_brier"], 0.1714)
        self.assertEqual(d["jeffreys_brier"]["1"], 0.193)
        self.assertEqual(d["jeffreys_brier"]["3"], 0.1628)
        self.assertEqual(d["first_fit_better_than_baseline"], 3)


if __name__ == "__main__":
    unittest.main()
