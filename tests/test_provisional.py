# SPDX-License-Identifier: Apache-2.0
"""Provisional tier (docs/PROVISIONAL-TIER.md): off by default, never loosens review."""
import contextlib
import io
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.dirname(__file__))

import kefil_cli  # noqa: E402
import provisional as prov  # noqa: E402
from collector import GitHub  # noqa: E402
from risk_engine import MIN_RATED, ChannelHistory, DataQuality, PullRequestChange, evaluate_pr, jeffreys  # noqa: E402
from test_collector import FakeGitHubAPI, _frozen_now, history_pulls, pr  # noqa: E402

SMALL = PullRequestChange(["src/app.py", "tests/test_app.py"], 40)
LARGE = PullRequestChange([f"src/m{i}.py" for i in range(20)], 2000)
WORKFLOW = PullRequestChange([".github/workflows/x.yml"], 5)


class TestProvisionalGrade(unittest.TestCase):
    def test_off_by_default_and_floor_unchanged(self):
        self.assertEqual(MIN_RATED, 30)
        self.assertEqual(prov.OFF, 0)
        self.assertIsNone(prov.provisional_grade(ChannelHistory(15, 0, 0), SMALL))

    def test_applies_only_between_from_and_the_floor(self):
        for closed, shown in ((9, False), (10, True), (29, True), (30, False), (45, False)):
            g = prov.provisional_grade(ChannelHistory(closed, 0, 0), SMALL, prov.PROPOSED_FROM)
            self.assertEqual(g is not None, shown, closed)

    def test_invalid_from_is_off(self):
        for n in (-1, 0, MIN_RATED, 40):
            self.assertIsNone(prov.provisional_grade(ChannelHistory(20, 0, 0), SMALL, n))

    def test_same_formula_as_a_rating(self):
        h = ChannelHistory(10, 1, 0)
        g = prov.provisional_grade(h, SMALL, 10)
        self.assertAlmostEqual(g.pd_fail_upper95, jeffreys(1, 10).upper95)
        self.assertEqual(g.needed_for_final, 20)
        self.assertEqual(g.failures, 1)

    def test_upper_bounds_quoted_in_the_design(self):
        # docs/PROVISIONAL-TIER.md and docs/decisions/0001: rounded to one decimal place.
        expected = {(0, 10): 17.1, (0, 20): 9.0, (0, 30): 6.2, (1, 10): 33.1, (1, 20): 18.0,
                    (1, 30): 12.3, (2, 10): 45.2, (2, 20): 25.0, (2, 30): 17.3}
        for (k, n), pct in expected.items():
            self.assertEqual(round(jeffreys(k, n).upper95 * 100, 1), pct, (k, n))

    def test_data_gap_stops_the_grade(self):
        q = DataQuality(window_days=30)
        self.assertIsNone(prov.provisional_grade(ChannelHistory(20, 0, 0), SMALL, 10, q))

    def test_never_loosens_and_only_escalates_when_asked(self):
        for h, change in ((ChannelHistory(12, 0, 0), SMALL), (ChannelHistory(12, 2, 1), LARGE)):
            r = evaluate_pr(h, change)
            self.assertEqual(r.decision, "HUMAN_REVIEW_REQUIRED")
            self.assertEqual(r.rating, "NR")
            g = prov.provisional_grade(h, change, 10)
            self.assertEqual(prov.effective_decision(r, g, escalate=False), "HUMAN_REVIEW_REQUIRED")
        good = prov.provisional_grade(ChannelHistory(12, 0, 0), SMALL, 10)
        self.assertFalse(good.escalates)
        r = evaluate_pr(ChannelHistory(12, 0, 0), SMALL)
        self.assertEqual(prov.effective_decision(r, good, escalate=True), "HUMAN_REVIEW_REQUIRED")
        bad = prov.provisional_grade(ChannelHistory(12, 2, 1), LARGE, 10)
        self.assertTrue(bad.escalates)
        r = evaluate_pr(ChannelHistory(12, 2, 1), LARGE)
        self.assertEqual(prov.effective_decision(r, bad, escalate=True), "STRICT_HUMAN_GATE")

    def test_block_is_never_changed(self):
        h = ChannelHistory(12, 3, 1)
        r = evaluate_pr(h, WORKFLOW)
        self.assertEqual(r.decision, "BLOCK")
        g = prov.provisional_grade(h, WORKFLOW, 10)
        self.assertEqual(prov.effective_decision(r, g, escalate=True), "BLOCK")

    def test_wording_says_it_is_not_a_rating(self):
        g = prov.provisional_grade(ChannelHistory(10, 0, 0), SMALL, 10)
        self.assertIn("not a rating", prov.describe(g, "en"))
        self.assertIn("derece değildir", prov.describe(g, "tr"))
        self.assertEqual(prov.describe(None, "en"), "")


class TestProvisionalCommandLine(unittest.TestCase):
    def run_cli(self, argv, api):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), _frozen_now():
            code = kefil_cli.main(argv, gh_factory=lambda repo: GitHub(repo, token="t", opener=api))
        return code, out.getvalue(), err.getvalue()

    def api(self, merged, caught, files):
        p = pr(500, 0, merged=False, body="Agent: docs-helper")
        p["closed_at"] = p["merged_at"] = None
        return FakeGitHubAPI(history_pulls(merged, caught) + [p], {500: files})

    def test_default_output_has_no_provisional_line(self):
        api = self.api(12, 0, [{"filename": "src/app.py", "additions": 30, "deletions": 0}])
        code, out, err = self.run_cli(["pr", "--repo", "o/r", "--number", "500", "--no-osv"], api)
        self.assertEqual(code, 0, err)
        self.assertNotIn("Provisional grade", out)

    def test_flag_adds_one_line_and_keeps_the_decision(self):
        api = self.api(12, 0, [{"filename": "src/app.py", "additions": 30, "deletions": 0}])
        code, out, err = self.run_cli(["pr", "--repo", "o/r", "--number", "500", "--no-osv", "--lang", "en,tr",
                                       "--provisional-from", "10", "--fail-on", "strict"], api)
        self.assertEqual(code, 0, err)
        self.assertIn("Provisional grade (trial, not a rating)", out)
        self.assertIn("Geçici derece (deneme, derece değildir)", out)
        self.assertIn("This agent cannot be rated yet", out)

    def test_escalation_can_fail_a_strict_check(self):
        files = [{"filename": f"src/m{i}.py", "additions": 100, "deletions": 0} for i in range(20)]
        api = self.api(10, 3, files)
        argv = ["pr", "--repo", "o/r", "--number", "500", "--no-osv", "--provisional-from", "10", "--fail-on", "strict"]
        code, out, err = self.run_cli(argv + ["--provisional-escalate"], api)
        self.assertEqual(code, 1, err)
        self.assertIn("raised to a strict human gate", out)
        code, _, err = self.run_cli(argv, api)
        self.assertEqual(code, 0, err)

    def test_bad_flags_are_refused(self):
        api = self.api(12, 0, [])
        for extra in (["--provisional-from", "30"], ["--provisional-from", "-2"], ["--provisional-escalate"]):
            code, _, err = self.run_cli(["pr", "--repo", "o/r", "--number", "500"] + extra, api)
            self.assertEqual(code, 2, extra)
            self.assertIn("provisional", err)


if __name__ == "__main__":
    unittest.main()
