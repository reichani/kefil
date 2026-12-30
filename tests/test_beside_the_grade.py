# SPDX-License-Identifier: Apache-2.0
"""Counts shown beside the grade (docs/COLLECTOR.md): duplicates and replaced work
inside caught, merged work not seen on the default branch. Synthetic and offline."""
import contextlib
import copy
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

import agent_map as amap  # noqa: E402
import kefil_cli  # noqa: E402
import report  # noqa: E402
from collector import Window, count_channels  # noqa: E402
from risk_engine import PullRequestChange, evaluate_pr, rate_channel  # noqa: E402

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
WINDOW = Window.lookback(90, 7, now=NOW)
REPO = "o/r"


def pr(number, days_ago=20, merged=True, body="", labels=(), base="main", head=None, default="main",
       head_repo=REPO, now=NOW):
    t = (now - timedelta(days=days_ago)).isoformat()
    return {"number": number, "title": "", "body": f"{body}\n\nAgent: a", "labels": [{"name": l} for l in labels],
            "closed_at": t, "merged_at": t if merged else None, "updated_at": t,
            "head": {"ref": head or f"work-{number}", "repo": {"full_name": head_repo} if head_repo else None},
            "base": {"ref": base, "repo": {"full_name": REPO, "default_branch": default}}}


def count(prs, repo=REPO):
    return count_channels(prs, WINDOW, repo=repo).channels["a"]


class TestCloseReason(unittest.TestCase):
    def reasons(self, *prs):
        c = count(list(prs))
        return c.caught, c.caught_duplicate, c.caught_superseded

    def test_labels_and_lines(self):
        for kw in ({"labels": ["duplicate"]}, {"labels": ["Status: Duplicate"]}, {"labels": ["kopya"]},
                   {"body": "Duplicate of #7"}, {"body": "- **Duplicate of** o/r#7"}, {"body": "Kopyası: #7"}):
            self.assertEqual(self.reasons(pr(1, merged=False, **kw)), (1, 1, 0), kw)
        for kw in ({"labels": ["superseded"]}, {"body": "Superseded by #7"}, {"body": "Replaced by: #7"},
                   {"body": "Yerine geçen: #7"}):
            self.assertEqual(self.reasons(pr(1, merged=False, **kw)), (1, 0, 1), kw)

    def test_no_recorded_reason(self):
        for body in ("", "This is a duplicate of #7", "Duplicate of #1", "Duplicate of other/lib#7",
                     "```\nDuplicate of #7\n```", "Duplicate of the old page", "Superseded by <#number>"):
            self.assertEqual(self.reasons(pr(1, merged=False, body=body)), (1, 0, 0), body)

    def test_replacing_pull_request_names_it(self):
        old = pr(1, merged=False)
        for line in ("Supersedes #1", "Replaces #1", "Yerini aldığı: #1"):
            c = count([old, pr(2, body=line)])
            self.assertEqual((c.caught, c.caught_superseded), (1, 1), line)
        # A replacement that was itself never merged replaced nothing.
        self.assertEqual(count([old, pr(2, merged=False, body="Supersedes #1")]).caught_superseded, 0)

    def test_duplicate_wins_and_is_counted_once(self):
        self.assertEqual(self.reasons(pr(1, merged=False, labels=["duplicate", "superseded"])), (1, 1, 0))

    def test_marks_on_merged_work_are_ignored(self):
        c = count([pr(1, labels=["duplicate"], body="Superseded by #7")])
        self.assertEqual((c.closed, c.caught_duplicate, c.caught_superseded), (1, 0, 0))


class TestDefaultBranch(unittest.TestCase):
    def off(self, *prs):
        return count(list(prs)).off_default_numbers

    def test_merged_into_the_default_branch(self):
        self.assertEqual(self.off(pr(1)), [])
        self.assertEqual(self.off(pr(1, base="trunk", default="trunk")), [])

    def test_merged_elsewhere_and_never_on_main(self):
        self.assertEqual(self.off(pr(1, base="feature")), [1])

    def test_target_branch_merged_before_the_work_arrived(self):
        # The branch went into main first; what was merged into it afterwards stayed behind.
        self.assertEqual(self.off(pr(1, 20, head="feature"), pr(2, 19, base="feature")), [2])

    def test_target_branch_merged_later(self):
        self.assertEqual(self.off(pr(1, 20, base="feature"), pr(2, 19, head="feature")), [])

    def test_over_several_branches(self):
        chain = [pr(1, 22, base="b"), pr(2, 21, base="c", head="b"), pr(3, 20, head="c")]
        self.assertEqual(self.off(*chain), [])
        self.assertEqual(self.off(*chain[:2]), [1, 2])
        self.assertEqual(self.off(*chain[:2], pr(3, 20, merged=False, head="c")), [1, 2])

    def test_merges_in_a_circle_end(self):
        self.assertEqual(self.off(pr(1, base="b", head="c"), pr(2, base="c", head="b")), [1, 2])

    def test_a_forks_branch_of_the_same_name_does_not_count(self):
        for fork in ("x/r", None):        # None: the fork was deleted
            self.assertEqual(self.off(pr(1, 20, base="feature"), pr(2, 19, head="feature", head_repo=fork)), [1])

    def test_later_merge_inside_the_held_back_week_counts(self):
        c = count([pr(1, 20, base="feature"), pr(2, 1, head="feature")])
        self.assertEqual((c.closed, c.off_default_numbers), (1, []))

    def test_unknown_target_is_not_measured(self):
        p = pr(1)
        del p["base"]
        c = count([p, pr(2, default=None)])
        self.assertEqual((c.closed, c.off_default_numbers, c.merged_target_unknown), (2, [], 2))


def mixed(now=NOW):
    """40 units: 30 plain merges, 2 off the default branch, 1 fixed later; 8 stopped."""
    prs = [pr(100 + i, 20 + i, now=now) for i in range(30)]
    prs[0]["body"] = "Cause: #110\n\nAgent: a"
    prs += [pr(200 + i, 20, base="old", now=now) for i in range(2)]
    prs += [pr(300, 20, False, labels=["duplicate"], now=now), pr(301, 20, False, body="Duplicate of #100", now=now),
            pr(302, 20, False, labels=["superseded"], now=now)]
    return prs + [pr(310 + i, 20, False, now=now) for i in range(5)]


class TestGradeUnchanged(unittest.TestCase):
    def test_counts_rating_and_decision_are_the_same(self):
        prs = mixed()
        bare = copy.deepcopy(prs)
        for p in bare:                    # the same history without any of the new signals
            p["labels"], p["body"] = [], p["body"].replace("Duplicate of", "See")
            p["base"]["ref"] = "main"
        a, b = (count_channels(x, WINDOW, repo=REPO) for x in (prs, bare))
        ca, cb = a.channels["a"], b.channels["a"]
        self.assertEqual((ca.caught_duplicate, ca.caught_superseded, ca.off_default_numbers), (2, 1, [200, 201]))
        self.assertEqual((cb.caught_duplicate, cb.caught_superseded, cb.off_default_numbers), (0, 0, []))
        self.assertEqual((ca.closed, ca.caught, ca.escaped), (40, 8, 1))
        self.assertEqual(ca.history(), cb.history())
        self.assertEqual(a.quality, b.quality)
        self.assertEqual(a.observations, b.observations)
        self.assertEqual(rate_channel(ca.history(), a.quality), rate_channel(cb.history(), b.quality))
        self.assertTrue(rate_channel(ca.history(), a.quality).rated)
        change = PullRequestChange(files=["src/app.py"], lines_changed=50)
        self.assertEqual(evaluate_pr(ca.history(), change, quality=a.quality),
                         evaluate_pr(cb.history(), change, quality=b.quality))


class TestOutput(unittest.TestCase):
    def build(self, prs, lang):
        m = amap.AgentMap()
        return report.build(REPO, count_channels(prs, WINDOW, repo=REPO), amap.analyse(prs, m, window=WINDOW),
                            m, 7, lang, today=NOW)

    def test_report_in_both_languages(self):
        en, tr = self.build(mixed(), "en"), self.build(mixed(), "tr")
        self.assertIn("Stopped units 8: marked as duplicate 2, replaced by other work 1, no reason given 5.", en)
        self.assertIn("Merged units 32: not seen on the default branch 2 (#200, #201).", en)
        self.assertIn("Durdurulan iş 8: kopya işaretli 2, yerine başkası geçmiş 1, nedeni yazmayan 5.", tr)
        self.assertIn("Birleşen iş 32: ana dala ulaştığı görülmeyen 2 (#200, #201).", tr)
        self.assertIn("do not change ratings, bounds or decisions", en)
        self.assertIn("dereceyi, sınırları ve kararları değiştirmez", tr)

    def test_section_3_is_unchanged(self):
        plain = [pr(n) for n in range(1, 9)]
        moved = [pr(n, base="old") for n in range(1, 9)]
        a, b = (self.build(x, "en").split("### 3.")[1] for x in (plain, moved))
        self.assertEqual(a, b)

    def test_nothing_to_show_and_not_measured(self):
        clean, unknown = [pr(1)], [pr(1, default=None)]
        self.assertIn("Merged units 1: not seen on the default branch 0.", self.build(clean, "en"))
        text = self.build(unknown, "en")
        self.assertNotIn("not seen on the default branch", text)
        self.assertIn("these were not measured", text)
        self.assertNotIn("Beside the grade", self.build([], "en"))

    def test_long_lists_are_cut(self):
        self.assertIn("#8 and 2 more)", self.build([pr(n, base="old") for n in range(1, 11)], "en"))

    def test_channels_formats(self):
        def run(path, *extra):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(kefil_cli.main(["channels", "--repo", REPO, "--input", path, *extra]), 0)
            return out.getvalue()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "prs.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(mixed(datetime.now(timezone.utc)), f)
            row = json.loads(run(path, "--format", "json"))["channels"][0]
            line = next(csv.DictReader(io.StringIO(run(path, "--format", "csv"))))
            table = run(path)
        want = {"caught_duplicate": 2, "caught_superseded": 1, "merged_off_default": 2, "merged_target_unknown": 0}
        self.assertEqual({k: row[k] for k in want}, want)
        self.assertEqual({k: int(line[k]) for k in want}, want)
        self.assertIn("Beside the grade", table)


if __name__ == "__main__":
    unittest.main()
