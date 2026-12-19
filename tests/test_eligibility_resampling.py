# SPDX-License-Identifier: Apache-2.0
"""Check the research-only experiment's statistical and data invariants."""
import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("eligibility_resampling", ROOT / "benchmarks/aidev/eligibility_resampling.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class TestEligibilityResearch(unittest.TestCase):
    def test_posterior_matches_production(self):
        p, upper, limit = mod.posterior(30, 0)
        self.assertAlmostEqual(p, .5 / 31)
        self.assertAlmostEqual(upper, .061517, places=5)
        self.assertGreaterEqual(limit, 0)
        self.assertLessEqual(limit, mod.HOLDOUT)

    def test_reproducible_fixed_cohort(self):
        rows = [{"channel": "a", "agent": "x", "closed": 90, "merged": 80,
                 "caught": 10, "esc_strict": 1, "esc_broad": 2},
                {"channel": "b", "agent": "x", "closed": 2, "merged": 2,
                 "caught": 0, "esc_strict": 0, "esc_broad": 0}]
        a = mod.resample(rows, 30)
        self.assertEqual(a, mod.resample(rows, 30))
        self.assertEqual(a["cohort_channels"], 1)
        self.assertEqual(len(a["metrics"]), 18)
        for r in a["metrics"]:
            self.assertEqual(r["random_splits"], mod.REPEATS)
            self.assertTrue(0 <= r["brier"] <= 1)
            self.assertTrue(0 <= r["predictive_upper95_exceeded"] <= 1)

    def test_invalid_proxy_counts_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "bad.csv"
            path.write_text("channel,agent,closed,merged,caught,esc_strict,esc_broad\n"
                            "a,x,10,9,1,0,11\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                mod.load_channels(path)


if __name__ == "__main__":
    unittest.main()
