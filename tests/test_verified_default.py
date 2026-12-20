# SPDX-License-Identifier: Apache-2.0
"""Tests for the verified default definition (docs/VERIFIED-DEFAULT.md)."""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import verified_default as vd  # noqa: E402

T0 = datetime(2026, 10, 1, tzinfo=timezone.utc)


def pr(number, day, title="feature", body="", branch="feat/x", commits=None, agent="a"):
    return {"number": number, "merged_at": T0 + timedelta(days=day), "title": title, "body": body,
            "branch": branch, "commits": tuple(commits or (f"{number:040x}",)), "agent": agent}


class Rules(unittest.TestCase):
    def status(self, prs, blame=None, issues=frozenset(), as_of_day=200, window=30, n=1):
        out = vd.classify(prs, blame, issues, T0 + timedelta(days=as_of_day), window, repo="owner/repo")
        return out[n].status, out[n].rule

    def test_revert_by_number_is_verified(self):
        prs = [pr(1, 0), pr(2, 3, 'Revert "feature"', "Reverts owner/repo#1")]
        self.assertEqual(self.status(prs), (vd.VERIFIED, "V1 revert"))

    def test_revert_by_commit_sha_is_verified(self):
        sha = "ab" * 20
        prs = [pr(1, 0, commits=[sha]), pr(2, 3, "Undo", f"This reverts commit {sha[:12]}.")]
        self.assertEqual(self.status(prs), (vd.VERIFIED, "V1 revert"))

    def test_revert_that_is_reverted_again_is_ambiguous(self):
        prs = [pr(1, 0), pr(2, 3, 'Revert "feature"', "Reverts owner/repo#1"),
               pr(3, 5, 'Revert "Revert "feature""', "Reverts owner/repo#2")]
        self.assertEqual(self.status(prs), (vd.AMBIGUOUS, "A2 revert later reverted"))

    def test_declared_cause_alone_is_probable(self):
        prs = [pr(1, 0), pr(2, 4, "fix", "Cause: #1")]
        self.assertEqual(self.status(prs), (vd.PROBABLE, "P1 declared only"))

    def test_declared_cause_with_traced_lines_is_verified(self):
        prs = [pr(1, 0), pr(2, 4, "fix", "Cause: #1")]
        self.assertEqual(self.status(prs, {2: {1: 2, 9: 40}}), (vd.VERIFIED, "V2 declared + lines"))

    def test_declared_cause_with_defect_issue_is_verified(self):
        prs = [pr(1, 0), pr(2, 4, "fix", "Neden: #1\nCloses #50")]
        self.assertEqual(self.status(prs, issues=frozenset({50})), (vd.VERIFIED, "V3 declared + defect issue"))

    def test_undeclared_fix_traced_to_one_pr_is_verified(self):
        # `Cause: unknown` says it is a fix; the lines say which pull request.
        prs = [pr(1, 0), pr(2, 4, "change", "Cause: unknown")]
        self.assertEqual(self.status(prs, {2: {1: 5}}), (vd.VERIFIED, "V4 lines + corrective fix"))

    def test_lines_need_a_dominant_share_without_a_declaration(self):
        prs = [pr(1, 0), pr(2, 4, "change", "Cause: unknown")]
        self.assertEqual(self.status(prs, {2: {1: 2, 7: 3, 8: 3}}), (vd.AMBIGUOUS, "A1 diffuse lines"))

    def test_lines_on_a_pr_the_fix_does_not_name_are_ambiguous(self):
        prs = [pr(1, 0), pr(3, 1), pr(2, 4, "fix", "Cause: #3")]
        self.assertEqual(self.status(prs, {2: {1: 9}}), (vd.AMBIGUOUS, "A3 lines, but the fix names another pull request"))

    def test_fix_named_only_in_title_with_lines_is_probable(self):
        prs = [pr(1, 0), pr(2, 4, "fix: wrong label")]
        self.assertEqual(self.status(prs, {2: {1: 4}}), (vd.PROBABLE, "P2 lines + fix named in title or branch"))

    def test_lines_from_an_ordinary_change_are_not_evidence(self):
        prs = [pr(1, 0), pr(2, 4, "feat: extend the reader")]
        self.assertEqual(self.status(prs, {2: {1: 4}}), (vd.CLEAN, None))

    def test_correction_after_the_window_is_late(self):
        prs = [pr(1, 0), pr(2, 45, 'Revert "feature"', "Reverts owner/repo#1")]
        self.assertEqual(self.status(prs), (vd.LATE, None))

    def test_unmatured_unit_is_censored_with_early_evidence_kept(self):
        prs = [pr(1, 0), pr(2, 3, 'Revert "feature"', "Reverts owner/repo#1")]
        out = vd.classify(prs, as_of=T0 + timedelta(days=10), window_days=30, repo="owner/repo")
        self.assertEqual(out[1].status, vd.CENSORED)
        self.assertEqual(out[1].known_early, vd.VERIFIED)

    def test_cause_in_code_block_and_placeholder_ignored(self):
        prs = [pr(1, 0), pr(2, 4, "docs", "```\nCause: #1\n```\nCause: <#number>")]
        self.assertEqual(self.status(prs), (vd.CLEAN, None))

    def test_fix_merged_before_target_is_not_evidence(self):
        prs = [pr(2, 0, "fix", "Cause: #1"), pr(1, 4)]
        self.assertEqual(self.status(prs, {2: {1: 5}}), (vd.CLEAN, None))

    def test_defect_issue_labels(self):
        issues = [{"number": 5, "labels": [{"name": "bug"}]}, {"number": 6, "labels": [{"name": "S-0"}]},
                  {"number": 7, "labels": [{"name": "enhancement"}]},
                  {"number": 8, "labels": [{"name": "bug"}], "pull_request": {}}]
        self.assertEqual(vd.defect_issue_numbers(issues), frozenset({5, 6}))


class PointInTime(unittest.TestCase):
    """No information after the observation date may change an outcome (see also #45)."""

    def test_later_fixes_do_not_change_an_earlier_snapshot(self):
        base = [pr(1, 0), pr(2, 5)]
        later = base + [pr(3, 50, 'Revert "x"', "Reverts owner/repo#1"), pr(4, 51, "fix", "Cause: #2")]
        as_of = T0 + timedelta(days=40)
        a = vd.classify(base, as_of=as_of, repo="owner/repo")
        b = vd.classify(later, {4: {2: 3}}, as_of=as_of, repo="owner/repo")
        self.assertEqual({n: o.status for n, o in a.items()}, {n: o.status for n, o in b.items()})

    def test_proxy_respects_the_observation_date(self):
        prs = [pr(1, 0), pr(2, 50, "fix", "Cause: #1")]
        self.assertEqual(vd.proxy_escapes(prs, T0 + timedelta(days=40)), set())
        self.assertEqual(vd.proxy_escapes(prs, T0 + timedelta(days=60)), {1})

    def test_backtest_scores_each_unit_once_and_only_matured(self):
        prs = [pr(i, i) for i in range(1, 121)]
        prs.append(pr(200, 30, 'Revert "x"', "Reverts owner/repo#20"))
        res = vd.backtest(prs, window_days=30, step_days=7, end=T0 + timedelta(days=120), repo="owner/repo")
        # Units merged after end - window are never scored.
        self.assertLessEqual(res["scored_units"], 120 - 30)
        self.assertGreater(res["observation_dates"], 0)
        self.assertIn("proxy", res["brier_vs_verified_outcome"])

    def test_summary_has_only_counts(self):
        prs = [pr(1, 0, title="secret title", body="secret body"), pr(2, 3, 'Revert "x"', "Reverts owner/repo#1")]
        text = repr(vd.summary(prs, as_of=T0 + timedelta(days=90), repo="owner/repo"))
        self.assertNotIn("secret", text)
        self.assertNotIn("Revert", text)


if __name__ == "__main__":
    unittest.main()
