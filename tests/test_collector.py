# SPDX-License-Identifier: Apache-2.0
"""Tests for the collector (src/collector.py) and the command line (src/kefil_cli.py).

Everything here is synthetic and offline: GitHub is replaced by a fake that
answers the same REST paths with invented pull requests.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from datetime import datetime, timedelta, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

import kefil_cli  # noqa: E402
from collector import (CollectorError, GitHub, Window, change_from_files, count_channels,  # noqa: E402
                       is_fix, parse_agent, parse_author, parse_causes)
from risk_engine import ChannelHistory, evaluate_pr, rate_channel  # noqa: E402

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
WINDOW = Window.lookback(90, 7, now=NOW)        # 2026-09-08 12:00 to 2026-11-30 12:00


def iso(days_ago: float) -> str:
    return (NOW - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def pr(number, closed_days_ago, merged=True, body="", labels=(), updated_days_ago=None, merged_days_ago=None):
    closed = iso(closed_days_ago)
    return {
        "number": number, "body": body, "labels": [{"name": l} for l in labels],
        "closed_at": closed,
        "merged_at": iso(merged_days_ago if merged_days_ago is not None else closed_days_ago) if merged else None,
        "updated_at": iso(updated_days_ago if updated_days_ago is not None else closed_days_ago),
        "state": "closed",
    }


class TestParsing(unittest.TestCase):
    def test_agent_line_variants(self):
        self.assertEqual(parse_agent("Fixes a bug.\n\nAgent: docs-helper\n"), "docs-helper")
        self.assertEqual(parse_agent("agent:  Docs-Helper  "), "docs-helper")
        self.assertEqual(parse_agent("- **Agent:** `shop-assistant`"), "shop-assistant")
        self.assertEqual(parse_agent("> Agent: quoted"), "quoted")
        self.assertIsNone(parse_agent("The agent: did something"))        # not at line start
        self.assertIsNone(parse_agent("Agent:"))
        self.assertIsNone(parse_agent(None))

    def test_custom_agent_keys_and_labels(self):
        self.assertEqual(parse_agent("Ajan: icerik-yazari"), "icerik-yazari")     # default, as in trailers.py
        self.assertIsNone(parse_agent("Ajan: icerik-yazari", agent_keys=("Agent",)))
        self.assertEqual(parse_agent("", labels=["bug", "agent:Bot-1"]), "bot-1")
        self.assertEqual(parse_agent("Agent: from-body", labels=["agent:from-label"]), "from-body")

    def test_causes(self):
        self.assertEqual(parse_causes("Cause: #12"), {12})
        self.assertEqual(parse_causes("cause: #12, #15 and #7"), {7, 12, 15})
        self.assertEqual(parse_causes("Reverts owner/repo#31\n\nThis reverts commit abc.", repo="Owner/Repo"), {31})
        self.assertEqual(parse_causes("Reverts owner/repo#31"), set())            # repository unknown
        self.assertEqual(parse_causes("Reverts other/lib#31", repo="owner/repo"), set())
        self.assertEqual(parse_causes("Cause: other/lib#12, #13", repo="owner/repo"), {13})
        self.assertEqual(parse_causes("Reverts #8"), {8})
        self.assertEqual(parse_causes("See #12 for context"), set())
        self.assertEqual(parse_causes("Neden: #9", cause_keys=("Cause", "Neden")), {9})
        self.assertEqual(parse_causes("**Cause:** #5"), {5})


class TestHostileAndTemplateInput(unittest.TestCase):
    def test_names_cannot_mention_or_break_markdown(self):
        name = parse_agent("Agent: x` @org/security-team `y")
        self.assertNotIn("@", name)
        self.assertNotIn("`", name)
        self.assertEqual(name, "x-org/security-team-y")
        self.assertEqual(parse_agent("Agent: a\u202e<script>alert(1)</script>"), "a-script-alert-1-/script")
        self.assertEqual(len(parse_agent("Agent: " + "a" * 500)), 64)
        self.assertIsNone(parse_agent("Agent: @@@"))

    def test_placeholders_and_code_blocks_are_not_declarations(self):
        self.assertIsNone(parse_agent("Agent: <name>"))
        template = "Describe the change.\n\n```\nAgent: docs-helper\nCause: #123\n```\n"
        self.assertIsNone(parse_agent(template))
        self.assertEqual(parse_causes(template), set())
        self.assertEqual(parse_agent(template + "\nAgent: real-one\n"), "real-one")

    def test_unfilled_cause_placeholder_is_not_a_fix(self):
        self.assertFalse(is_fix("t", "Agent: dev\nCause: <#number>\n"))
        self.assertFalse(is_fix("t", "Neden: `<#numara>`"))
        self.assertTrue(is_fix("t", "Cause: <#number>\nCause: #12"))
        self.assertTrue(is_fix("t", "Cause: unknown"))
        self.assertTrue(is_fix("t", "Cause:"))          # a bare line still counts, as documented

    def test_repository_template_declares_nothing(self):
        with open(os.path.join(ROOT, ".github", "pull_request_template.md"), encoding="utf-8") as f:
            template = f.read()
        self.assertIn("Agent: <name>", template)
        self.assertIn("Cause: <#number>", template)
        self.assertEqual(parse_author(template), (None, False))
        self.assertFalse(is_fix("t", template))


class TestCounting(unittest.TestCase):
    def test_closed_caught_escaped_and_window(self):
        prs = [
            pr(1, 60, body="Agent: a"),                      # merged, later fixed by #4
            pr(2, 50, merged=False, body="Agent: a"),        # caught
            pr(3, 40, body="Agent: a"),                      # merged, clean
            pr(4, 3, body="Agent: b\nCause: #1"),            # fix after the window still counts
            pr(5, 2, body="Agent: a"),                       # inside the hold-back: not counted
            pr(6, 120, body="Agent: a"),                     # before the window
            pr(7, 30, body="no agent line"),                 # unattributed
        ]
        col = count_channels(prs, WINDOW)
        self.assertEqual(col.channels["a"].closed, 3)
        self.assertEqual(col.channels["a"].caught, 1)
        self.assertEqual(col.channels["a"].escaped, 1)
        self.assertEqual(col.channels["a"].escaped_numbers, [1])
        self.assertNotIn("b", col.channels)                  # #4 closed in the hold-back
        self.assertEqual(col.unattributed_closed, 1)

    def test_escape_belongs_to_the_channel_that_introduced_it(self):
        prs = [pr(10, 40, body="Agent: writer"), pr(11, 20, body="Agent: fixer\nCause: #10")]
        col = count_channels(prs, WINDOW)
        self.assertEqual(col.channels["writer"].escaped, 1)
        self.assertEqual(col.channels["fixer"].escaped, 0)

    def test_unmerged_fixes_and_unmerged_causes_do_not_count(self):
        prs = [
            pr(20, 40, body="Agent: a"),
            pr(21, 20, merged=False, body="Agent: a\nCause: #20"),   # fix never merged
            pr(22, 45, merged=False, body="Agent: a"),
            pr(23, 20, body="Agent: a\nCause: #22"),                 # points to a caught PR
            pr(24, 20, body="Agent: a\nCause: #24"),                 # points to itself
            pr(25, 20, body="Agent: a\nCause: #999"),                # unknown number
        ]
        col = count_channels(prs, WINDOW)
        self.assertEqual(col.channels["a"].escaped, 0)
        self.assertEqual(col.unmerged_fixes_ignored, 1)

    def test_fix_merged_before_its_cause_does_not_count(self):
        prs = [pr(30, 20, body="Agent: a"), pr(31, 40, body="Agent: a\nCause: #30")]
        self.assertEqual(count_channels(prs, WINDOW).channels["a"].escaped, 0)

    def test_an_escape_is_counted_once_and_keeps_engine_invariants(self):
        prs = [pr(40, 40, body="Agent: a"), pr(41, 30, body="Cause: #40"), pr(42, 25, body="Reverts o/r#40")]
        h = count_channels(prs, WINDOW).channels["a"].history()
        self.assertEqual((h.closed, h.caught, h.escaped), (1, 0, 1))
        self.assertIsInstance(h, ChannelHistory)

    def test_a_pull_request_listed_twice_is_counted_once(self):
        p = pr(50, 30, merged=False, body="Agent: a")
        col = count_channels([p, dict(p)], WINDOW)
        self.assertEqual((col.channels["a"].closed, col.channels["a"].caught), (1, 1))

    def test_null_body_and_labels(self):
        p = pr(51, 30, body="")
        p["body"], p["labels"] = None, None
        self.assertEqual(count_channels([p], WINDOW).unattributed_closed, 1)

    def test_cross_repository_cause_is_not_an_escape(self):
        prs = [pr(60, 40, body="Agent: a"), pr(61, 20, body="Cause: other/lib#60")]
        self.assertEqual(count_channels(prs, WINDOW, repo="o/r").channels["a"].escaped, 0)
        prs[1]["body"] = "Cause: o/r#60"
        self.assertEqual(count_channels(prs, WINDOW, repo="o/r").channels["a"].escaped, 1)

    def test_window_validation(self):
        with self.assertRaises(ValueError):
            Window.lookback(7, 7)
        with self.assertRaises(ValueError):
            Window.lookback(0, 0)

    def test_python_310_timestamps(self):
        col = count_channels([{"number": 1, "body": "Agent: a", "closed_at": "2026-10-01T00:00:00Z",
                               "merged_at": None}], WINDOW)
        self.assertEqual(col.channels["a"].caught, 1)


class TestAlignedWithTrailers(unittest.TestCase):
    """The collector reads the same lines as src/trailers.py (merged in #17)."""

    def test_agent_none_declares_a_person(self):
        for v in ("none", "None", "human", "yok", "insan", "`none`"):
            with self.subTest(v=v):
                self.assertEqual(parse_author(f"Agent: {v}"), (None, True))
        self.assertEqual(parse_author("Ajan: yok"), (None, True))
        self.assertEqual(parse_author("Agent: nonesuch"), ("nonesuch", False))

    def test_neden_is_a_default_cause_key(self):
        self.assertEqual(parse_causes("Neden: #9"), {9})

    def test_is_fix(self):
        self.assertTrue(is_fix("", "Cause: #3"))
        self.assertTrue(is_fix("", "Neden: bilinmiyor"))
        self.assertTrue(is_fix('Revert "Add export"', ""))
        self.assertTrue(is_fix("", "This reverts commit abc1234."))
        self.assertFalse(is_fix("Add export", "See #3"))
        self.assertFalse(is_fix("", "```\nCause: #3\n```"))

    def test_human_and_bot_pull_requests_are_attributed_without_a_channel(self):
        bot = pr(72, 30, body="")
        bot["user"] = {"login": "renovate[bot]", "type": "Bot"}
        prs = [pr(70, 30, body="Agent: none"), pr(71, 30, body="nothing"), bot, pr(73, 30, body="Agent: a")]
        col = count_channels(prs, WINDOW)
        self.assertEqual(list(col.channels), ["a"])
        self.assertNotIn("none", col.channels)
        self.assertEqual(col.unattributed_closed, 1)
        self.assertEqual((col.quality.units_total, col.quality.units_attributed), (4, 3))
        self.assertEqual(col.quality.window_days, 83)

    def test_fix_linkage_feeds_data_sufficiency(self):
        prs = [pr(80, 40, body="Agent: a"), pr(81, 30, body="Agent: none\nCause: #80"),
               pr(82, 25, body="Agent: none\nNeden: bilinmiyor"), pr(83, 24, body="Agent: none\nCause: unknown"),
               pr(84, 20, merged=False, body="Agent: none\nCause: #80")]       # not merged: not a fix here
        q = count_channels(prs, WINDOW).quality
        self.assertEqual((q.fixes_total, q.fixes_linked), (3, 1))

    def test_insufficient_attribution_stops_a_rating(self):
        prs = history_pulls(40, 4) + [pr(900 + i, 30, body="no line") for i in range(20)]
        col = count_channels(prs, WINDOW)
        r = rate_channel(col.channels["docs-helper"].history(), col.quality)
        self.assertFalse(r.rated)
        self.assertEqual(r.gaps, ("attribution",))
        self.assertTrue(rate_channel(col.channels["docs-helper"].history()).rated)


class TestChangeFromFiles(unittest.TestCase):
    def test_lines_and_paths(self):
        ch = change_from_files([{"filename": "src/a.py", "additions": 10, "deletions": 2},
                                {"filename": "tests/test_a.py", "additions": 5, "deletions": 0}])
        self.assertEqual(ch.files, ["src/a.py", "tests/test_a.py"])
        self.assertEqual(ch.lines_changed, 17)

    def test_rename_cannot_lower_severity(self):
        ch = change_from_files([{"filename": "old/deploy.yml", "previous_filename": ".github/workflows/deploy.yml",
                                 "additions": 0, "deletions": 0, "status": "renamed"}])
        self.assertEqual(ch.files, [".github/workflows/deploy.yml"])
        self.assertEqual(evaluate_pr(ChannelHistory(100, 5, 0), ch).decision, "BLOCK")
        ch = change_from_files([{"filename": "src/new.py", "previous_filename": "notes/old.py",
                                 "additions": 1, "deletions": 1}])
        self.assertEqual(ch.files, ["src/new.py"])


class FakeGitHubAPI:
    """Answers GitHub REST paths for one repository from in-memory data."""

    def __init__(self, pulls, files=None, comments=None, write_status=None, read_status=None):
        self.pulls = sorted(pulls, key=lambda p: p["updated_at"], reverse=True)
        self.files = files or {}
        self.comments = comments if comments is not None else {}
        self.write_status = write_status
        self.read_status = read_status
        self.requests = []
        self.comment_writes = []

    def __call__(self, req, timeout=None):
        url = urllib.parse.urlparse(req.full_url)
        q = dict(urllib.parse.parse_qsl(url.query))
        path = url.path.split("/repos/o/r", 1)[1]
        method = req.get_method()
        self.requests.append((method, path, req.headers.get("Authorization")))
        if method == "GET" and self.read_status:
            raise urllib.error.HTTPError(req.full_url, self.read_status, "err", {}, None)
        if method != "GET" and self.write_status:
            raise urllib.error.HTTPError(req.full_url, self.write_status, "err", {}, None)
        page, per = int(q.get("page", 1)), int(q.get("per_page", 30))
        if path.startswith("/contents/"):
            text = getattr(self, "files_on_default", {}).get(urllib.parse.unquote(path[len("/contents/"):]))
            if text is None:
                raise urllib.error.HTTPError(req.full_url, 404, "nf", {}, None)
            return _RawText(text)
        if path == "/pulls":
            data = self.pulls[(page - 1) * per: page * per]
        elif path.startswith("/pulls/") and path.endswith("/files"):
            data = self.files.get(int(path.split("/")[2]), [])[(page - 1) * per: page * per]
        elif path.startswith("/pulls/"):
            n = int(path.split("/")[2])
            data = next(p for p in self.pulls if p["number"] == n)
        elif path.endswith("/comments") and method == "GET":
            data = self.comments.get(int(path.split("/")[2]), [])[(page - 1) * per: page * per]
        elif path.endswith("/comments") and method == "POST":
            n = int(path.split("/")[2])
            body = json.loads(req.data)["body"]
            cid = 1 + max([1000] + [c["id"] for cs in self.comments.values() for c in cs])
            self.comments.setdefault(n, []).append({"id": cid, "body": body})
            self.comment_writes.append(body)
            data = {"id": cid}
        elif path.startswith("/issues/comments/") and method == "PATCH":
            cid = int(path.rsplit("/", 1)[1])
            self.comment_writes.append(json.loads(req.data)["body"])
            for cs in self.comments.values():
                for c in cs:
                    if c["id"] == cid:
                        c["body"] = json.loads(req.data)["body"]
            data = {"id": cid}
        else:
            raise AssertionError(f"unexpected {method} {path}")
        return _Resp(data)


class _RawText(io.BytesIO):
    def __init__(self, text):
        super().__init__(text.encode())

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class _Resp(io.BytesIO):
    def __init__(self, data):
        super().__init__(json.dumps(data).encode())

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def history_pulls(n_merged=40, n_caught=4, agent="docs-helper"):
    """Synthetic history: closed PRs spread over days 10..80 ago."""
    out, num = [], 100
    for i in range(n_merged):
        out.append(pr(num, 10 + (i % 70), body=f"Agent: {agent}"))
        num += 1
    for i in range(n_caught):
        out.append(pr(num, 15 + i, merged=False, body=f"Agent: {agent}"))
        num += 1
    return out


class TestGitHubClient(unittest.TestCase):
    def test_pagination_stops_at_since(self):
        pulls = [pr(i, closed_days_ago=i * 0.5) for i in range(1, 400)]   # one every 12 hours
        api = FakeGitHubAPI(pulls)
        got = GitHub("o/r", token="t", opener=api).closed_pulls_since(NOW - timedelta(days=60))
        self.assertEqual(len(got), 120)                                    # updated at or after since
        self.assertEqual(sum(1 for m, p, _ in api.requests if p == "/pulls"), 2)
        self.assertEqual(api.requests[0][2], "Bearer t")

    def test_too_many_pull_requests_is_a_clear_error(self):
        import collector
        pulls = [pr(i, closed_days_ago=0.01 * i) for i in range(1, 260)]
        old = collector.MAX_PAGES
        collector.MAX_PAGES = 2
        try:
            with self.assertRaises(collector.APIError) as e:
                GitHub("o/r", token="t", opener=FakeGitHubAPI(pulls)).closed_pulls_since(NOW - timedelta(days=60))
        finally:
            collector.MAX_PAGES = old
        self.assertIn("--days", str(e.exception))

    def test_comment_is_found_past_the_first_page(self):
        comments = {5: [{"id": i, "body": "other"} for i in range(1, 151)] + [{"id": 999, "body": "x <!-- m -->"}]}
        api = FakeGitHubAPI([], comments=comments)
        how = GitHub("o/r", token="t", opener=api).upsert_comment(5, "new <!-- m -->", "<!-- m -->")
        self.assertEqual(how, "updated")
        self.assertEqual(api.comments[5][-1]["body"], "new <!-- m -->")
        self.assertEqual(len(api.comments[5]), 151)

    def test_errors_are_explained(self):
        with self.assertRaises(CollectorError) as e:
            GitHub("o/r", token="", opener=FakeGitHubAPI([], read_status=404)).pull(1)
        self.assertIn("GITHUB_TOKEN", str(e.exception))
        with self.assertRaises(CollectorError):
            GitHub("not a repo")


class TestCommandLine(unittest.TestCase):
    def run_cli(self, argv, api):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = kefil_cli.main(argv, gh_factory=lambda repo: GitHub(repo, token="t", opener=api))
        return code, out.getvalue(), err.getvalue()

    def test_channels_table_json_and_csv_from_a_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "prs.json")
            with open(path, "w") as f:
                json.dump(history_pulls(), f)
            with _frozen_now():
                code, out, _ = self.run_cli(["channels", "--repo", "o/r", "--input", path, "--format", "json"], None)
                self.assertEqual(code, 0)
                data = json.loads(out)
                _, table, _ = self.run_cli(["channels", "--repo", "o/r", "--input", path], None)
                _, csv_out, _ = self.run_cli(["channels", "--repo", "o/r", "--input", path, "--format", "csv"], None)
        row = data["channels"][0]
        self.assertEqual((row["channel"], row["closed"], row["caught"], row["escaped"]), ("docs-helper", 44, 4, 0))
        self.assertTrue(row["rated"])
        self.assertEqual(data["unattributed_closed"], 0)
        self.assertIn("| `docs-helper` | 44 | 4 | 0 |", table)
        self.assertTrue(csv_out.startswith("channel,closed,merged,caught,escaped"))

    def test_pr_comment_end_to_end(self):
        pulls = history_pulls(40, 4) + [pr(500, 0, merged=False, body="Agent: docs-helper")]
        pulls[-1]["closed_at"] = pulls[-1]["merged_at"] = None
        files = {500: [{"filename": "src/app.py", "additions": 50, "deletions": 10},
                       {"filename": "tests/test_app.py", "additions": 20, "deletions": 0}]}
        api = FakeGitHubAPI(pulls, files)
        with _frozen_now():
            code, out, err = self.run_cli(["pr", "--repo", "o/r", "--number", "500", "--post", "--lang", "en,tr"], api)
        self.assertEqual(code, 0, err)
        self.assertIn(kefil_cli.MARKER, out)
        self.assertIn("closed 44, caught 4, escaped 0", out)
        self.assertIn("Early signal (provisional): 44 closed PRs", out)
        self.assertIn("Erken sinyal (geçici): 44 kapalı PR", out)
        self.assertIn("### Kefil:", out)
        self.assertIn("comment created", err)
        # Running again edits the same comment instead of adding a second one.
        with _frozen_now():
            self.run_cli(["pr", "--repo", "o/r", "--number", "500", "--post"], api)
        self.assertEqual(len(api.comments[500]), 1)

    def test_pr_without_agent_line_is_skipped(self):
        api = FakeGitHubAPI([pr(7, 0, merged=False, body="Human change")])
        code, out, _ = self.run_cli(["pr", "--repo", "o/r", "--number", "7", "--post"], api)
        self.assertEqual(code, 0)
        self.assertIn("does not rate it", out)
        self.assertEqual(api.comments, {})

    def test_live_progress_is_separate_and_actual(self):
        p = pr(500, 0, merged=False, body="Agent: docs-helper")
        p["closed_at"] = p["merged_at"] = None
        p["head"] = {"sha": "0123456789abcdef"}
        api = FakeGitHubAPI(history_pulls() + [p], {500: [{"filename": "docs/guide.md", "additions": 1, "deletions": 0}]})
        with _env({"GITHUB_RUN_ID": "123456", "GITHUB_RUN_ATTEMPT": "1", "GITHUB_JOB": "rate",
                   "GITHUB_SERVER_URL": "https://github.com"}), _frozen_now():
            code, out, err = self.run_cli(["pr", "--repo", "o/r", "--number", "500", "--post", "--live-progress", "--no-osv", "--lang", "tr,en"], api)
        self.assertEqual(code, 0, err)
        self.assertEqual(len(api.comments[500]), 2)
        live = [c["body"] for c in api.comments[500] if "kefil:process-status:" in c["body"]][0]
        result = [c["body"] for c in api.comments[500] if kefil_cli.MARKER in c["body"]][0]
        self.assertIn("Yeni bağımlılıkları kontrol et:** – Atlandı", live)
        self.assertIn("Show or publish the result:** ✓ Completed", live)
        self.assertIn("https://github.com/o/r/actions/runs/123456", live)
        self.assertIn("PR head: `0123456789ab`", live)
        self.assertIn("Kefil — process status", result)
        self.assertNotIn(kefil_cli.MARKER, live)
        self.assertIn("Read previous PRs and check data:** ⏳ In progress", api.comment_writes[0])
        self.assertIn("Inspect the changed files:** ○ Not started", api.comment_writes[0])
        self.assertIn("Inspect the changed files:** ⏳ In progress", api.comment_writes[1])

    def test_live_progress_refusal_is_advisory(self):
        api = FakeGitHubAPI([pr(9, 0, merged=False, body="Agent: x")], write_status=403)
        code, out, err = self.run_cli(["pr", "--repo", "o/r", "--number", "9", "--post", "--live-progress", "--no-osv"], api)
        self.assertEqual(code, 0, err)
        self.assertIn("progress comment unavailable", err)
        self.assertIn("Human review required; no rating", out)
        self.assertEqual(sum(method == "POST" for method, _, _ in api.requests), 2)  # one failed progress, one final

    def test_live_progress_error_after_identification(self):
        class HistoryUnavailable(FakeGitHubAPI):
            def __call__(self, req, timeout=None):
                if urllib.parse.urlparse(req.full_url).path.endswith("/repos/o/r/pulls"):
                    raise urllib.error.HTTPError(req.full_url, 503, "unavailable", {}, None)
                return super().__call__(req, timeout)
        api = HistoryUnavailable([pr(9, 0, merged=False, body="Agent: x")])
        code, _, err = self.run_cli(["pr", "--repo", "o/r", "--number", "9", "--post", "--live-progress", "--soft-errors"], api)
        self.assertEqual(code, 0, err)
        self.assertEqual(len(api.comments[9]), 1)
        live = api.comments[9][0]["body"]
        self.assertIn("No new decision; review manually", live)
        self.assertIn("Read previous PRs and check data:** ✗ Could not complete", live)
        self.assertIn("Inspect the changed files:** – Not run", live)
        self.assertNotIn(kefil_cli.MARKER, live)

    def test_comment_write_refused_does_not_fail(self):
        pulls = [pr(9, 0, merged=False, body="Agent: x")]
        api = FakeGitHubAPI(pulls, {9: [{"filename": "README.md", "additions": 1, "deletions": 0}]}, write_status=403)
        code, out, err = self.run_cli(["pr", "--repo", "o/r", "--number", "9", "--post"], api)
        self.assertEqual(code, 0)
        self.assertIn("::warning::", err)
        self.assertIn("job summary", err)

    def test_fail_on_block(self):
        pulls = [pr(9, 0, merged=False, body="Agent: x")]
        api = FakeGitHubAPI(pulls, {9: [{"filename": ".github/workflows/ci.yml", "additions": 3, "deletions": 1}]})
        code, _, err = self.run_cli(["pr", "--repo", "o/r", "--number", "9", "--fail-on", "block"], api)
        self.assertEqual(code, 1)
        self.assertIn("BLOCK", err)
        code, _, _ = self.run_cli(["pr", "--repo", "o/r", "--number", "9"], api)
        self.assertEqual(code, 0)                                          # advisory by default

    def test_github_outputs_and_summary(self):
        pulls = [pr(9, 0, merged=False, body="Agent: x")]
        api = FakeGitHubAPI(pulls, {9: [{"filename": "docs/a.md", "additions": 3, "deletions": 1}]})
        with tempfile.TemporaryDirectory() as d:
            env = {"GITHUB_OUTPUT": os.path.join(d, "out"), "GITHUB_STEP_SUMMARY": os.path.join(d, "sum")}
            with _env(env):
                self.run_cli(["pr", "--repo", "o/r", "--number", "9"], api)
            with open(env["GITHUB_OUTPUT"]) as f:
                outputs = f.read()
            with open(env["GITHUB_STEP_SUMMARY"]) as f:
                summary = f.read()
        self.assertIn("decision=HUMAN_REVIEW_REQUIRED", outputs)
        self.assertIn("agent=x", outputs)
        self.assertIn("### Kefil:", summary)

    def test_bad_arguments_exit_2(self):
        api = FakeGitHubAPI([])
        code, _, err = self.run_cli(["channels", "--repo", "bad repo"], api)
        self.assertEqual(code, 2)
        self.assertIn("owner/name", err)
        code, _, err = self.run_cli(["channels", "--repo", "o/r", "--days", "5", "--hold-back", "7"], api)
        self.assertEqual(code, 2)


@contextlib.contextmanager
def _env(values):
    old = {k: os.environ.get(k) for k in values}
    os.environ.update(values)
    try:
        yield
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@contextlib.contextmanager
def _frozen_now():
    """Make Window.lookback use NOW, so synthetic dates fall in the window."""
    original = Window.lookback.__func__

    def lookback(cls, days=90, hold_back=7, now=None):
        return original(cls, days, hold_back, now or NOW)

    Window.lookback = classmethod(lookback)
    try:
        yield
    finally:
        Window.lookback = classmethod(original)


if __name__ == "__main__":
    unittest.main()
