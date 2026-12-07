# SPDX-License-Identifier: Apache-2.0
"""Golden-output test for the Kefil risk engine.

The scenario tests in test_risk_engine.py check six worked cases. This test
locks everything else: every documented constant, and the full output of the
channel layer and the pull-request layer on a grid of 13 channel histories and
19 changes (247 pull-request evaluations). A changed prior, threshold, band,
path pattern or formula makes it fail, so the change cannot pass review
silently. To change a number on purpose, update docs/RISK-ENGINE.md, run
`python scripts/make_golden.py` and explain the diff in the pull request.
"""
import importlib.util
import json
import os
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GOLDEN = os.path.join(ROOT, "tests", "golden", "engine_outputs.json")


def _load_generator():
    spec = importlib.util.spec_from_file_location(
        "make_golden", os.path.join(ROOT, "scripts", "make_golden.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestGoldenOutputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(GOLDEN, encoding="utf-8") as f:
            cls.expected = json.load(f)
        cls.actual = _load_generator().build()
        # Compare at one digit less than stored, so last-bit differences in
        # floating-point libraries across platforms do not fail the test.
        cls.places = cls.expected["digits"] - 1

    def assertSame(self, expected, actual, where):
        if isinstance(expected, float) or isinstance(actual, float):
            self.assertIsNotNone(actual, where)
            self.assertIsNotNone(expected, where)
            self.assertAlmostEqual(expected, actual, places=self.places, msg=where)
        elif isinstance(expected, dict):
            self.assertEqual(sorted(expected), sorted(actual), where)
            for key in expected:
                self.assertSame(expected[key], actual[key], f"{where}.{key}")
        elif isinstance(expected, list):
            self.assertEqual(len(expected), len(actual), where)
            for i, (e, a) in enumerate(zip(expected, actual)):
                self.assertSame(e, a, f"{where}[{i}]")
        else:
            self.assertEqual(expected, actual, where)

    def test_constants_unchanged(self):
        self.assertSame(self.expected["constants"], self.actual["constants"], "constants")

    def test_channel_layer_unchanged(self):
        self.assertSame(self.expected["channels"], self.actual["channels"], "channels")

    def test_pull_request_layer_unchanged(self):
        self.assertSame(self.expected["pull_requests"], self.actual["pull_requests"], "pull_requests")

    def test_grid_covers_every_decision(self):
        decisions = {r["decision"] for r in self.expected["pull_requests"]}
        self.assertEqual(decisions, {"LIGHT_REVIEW", "STANDARD_REVIEW", "STRICT_HUMAN_GATE",
                                     "HUMAN_REVIEW_REQUIRED", "BLOCK"})

    def test_every_r4_change_is_blocked(self):
        for r in self.expected["pull_requests"]:
            if r["path_class"] == "R4":
                self.assertEqual(r["decision"], "BLOCK", r)


if __name__ == "__main__":
    unittest.main()
