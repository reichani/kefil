# SPDX-License-Identifier: Apache-2.0
"""Advisory progress must not change rating evidence or review decisions."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import agent_map
import kefil_cli
import report
from collector import Window, count_channels
from progress import readiness, quality_checks, describe
from risk_engine import ChannelHistory, PullRequestChange, evaluate_pr

NOW = datetime(2026, 12, 19, 4, tzinfo=timezone.utc)
WINDOW = Window.lookback(90, 7, NOW)


def pr(n, days_ago, agent="dev", merged=True, body=None):
    t = (NOW - timedelta(days=days_ago)).isoformat()
    return {"number": n, "body": f"Agent: {agent}" if body is None else body,
            "closed_at": t, "merged_at": t if merged else None, "labels": []}


class TestProgress(unittest.TestCase):
    def test_first_closure_signal_not_rating(self):
        col = count_channels([pr(1, 1)], WINDOW)
        p = readiness(col, "dev", 7)
        self.assertEqual(col.channels, {})
        self.assertEqual((p["observed_closed"], p["held_back_prs"], p["remaining_mature_prs"]), (1, 1, 30))
        self.assertEqual(p["early_pd_fail_mean"], .25)
        self.assertAlmostEqual(p["early_pd_fail_up95"], .7715, delta=.001)
        self.assertIsNone(p["eligibility_eta_utc"])
        r = evaluate_pr(ChannelHistory(0, 0, 0), PullRequestChange(["src/app.py"], 1), quality=col.quality)
        self.assertEqual((r.rating, r.decision), ("NR", "HUMAN_REVIEW_REQUIRED"))

    def test_zero_observations_has_no_signal(self):
        p = readiness(count_channels([], WINDOW), "idle", 7)
        self.assertIsNone(p["early_pd_fail_mean"])
        self.assertIsNone(p["early_pd_fail_up95"])
        self.assertIn("no closed PRs", describe(p, "en"))

    def test_dedup_aliases_and_actual_outcomes(self):
        a = agent_map.parse_map({"aliases": {"old": "dev"}})
        prs = [pr(1, 20, "old"), pr(2, 3, merged=False), pr(3, 1, "fixer", body="Agent: fixer\nCause: #1")]
        col = count_channels(prs + [prs[1]], WINDOW, agent_map=a)
        p = readiness(col, "dev", 7)
        self.assertEqual((p["observed_closed"], p["observed_caught"], p["observed_escaped"]), (2, 1, 1))
        self.assertEqual((col.channels["dev"].closed, col.channels["dev"].escaped), (1, 1))

    def test_known_maturity_and_exclusive_boundary(self):
        prs = [pr(i, 20) for i in range(1, 28)] + [pr(28, 6), pr(29, 5), pr(30, 5)]
        p = readiness(count_channels(prs, WINDOW), "dev", 7)
        self.assertEqual((p["remaining_mature_prs"], p["held_back_prs"]), (3, 3))
        self.assertEqual((p["eligibility_eta_utc"], p["eta_basis"]), ("2026-12-21", "known_closures"))
        at = NOW + timedelta(days=2)
        self.assertEqual(count_channels(prs, Window.lookback(90, 7, at)).channels["dev"].closed, 28)
        self.assertEqual(count_channels(prs, Window.lookback(90, 7, at + timedelta(seconds=1))).channels["dev"].closed, 30)

    def test_rolling_expiry_prevents_false_date(self):
        prs = [pr(i, 89) for i in range(1, 30)] + [pr(30, 1)]
        p = readiness(count_channels(prs, WINDOW), "dev", 7)
        self.assertEqual(p["remaining_mature_prs"], 1)
        self.assertIsNone(p["eligibility_eta_utc"])

    def test_quality_gap_suppresses_date_without_removing_signal(self):
        prs = [pr(i, 20) for i in range(1, 28)] + [pr(28, 5), pr(29, 5), pr(30, 5)]
        prs += [pr(i, 20, body="") for i in range(31, 51)]
        col = count_channels(prs, WINDOW)
        p = readiness(col, "dev", 7)
        self.assertEqual(p["eta_status"], "quality_gaps")
        self.assertIsNone(p["eligibility_eta_utc"])
        self.assertFalse(quality_checks(col.quality)["attribution"]["met"])
        self.assertEqual(p["observed_closed"], 30)

    def test_observed_pace_is_conditional(self):
        p = readiness(count_channels([pr(i, i+7) for i in range(1, 21)], WINDOW), "dev", 7)
        self.assertEqual(p["eta_basis"], "observed_pace")
        self.assertEqual(p["eta_status"], "conditional_forecast")
        self.assertIsNotNone(p["eligibility_eta_utc"])

    def test_cli_and_report_show_first_closure(self):
        prs = [pr(1, 1)]
        col = count_channels(prs, WINDOW)
        m = agent_map.AgentMap()
        a = agent_map.analyse(prs, m, window=WINDOW)
        self.assertIn("Early signal (provisional): 1 closed PRs", report.build("o/r", col, a, m, 7, "en", NOW))
        self.assertIn("Erken sinyal (geçici): 1 kapalı PR", report.build("o/r", col, a, m, 7, "tr", NOW))
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json") as f:
            json.dump(prs, f); f.flush()
            out = io.StringIO()
            with contextlib.redirect_stdout(out), patch.object(Window, "lookback", return_value=WINDOW):
                rc = kefil_cli.main(["channels", "--repo", "o/r", "--input", f.name, "--format", "json"])
            self.assertEqual(rc, 0)
            row = json.loads(out.getvalue())["channels"][0]
            self.assertEqual((row["closed"], row["observed_closed"], row["rated"]), (0, 1, False))


if __name__ == "__main__":
    unittest.main()
