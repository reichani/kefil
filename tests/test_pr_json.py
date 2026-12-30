# SPDX-License-Identifier: Apache-2.0
"""`kefil pr --format json` (src/pr_json.py): the shape promised in docs/PR-JSON.md.

Synthetic and offline, with the fake GitHub of tests/test_collector.py.
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

import kefil_cli  # noqa: E402
import osv  # noqa: E402
import pr_json  # noqa: E402
from agent_map import AgentMap  # noqa: E402
from collector import GitHub, Window  # noqa: E402
from risk_engine import ChannelHistory, DataQuality, PullRequestChange, data_gaps, evaluate_pr  # noqa: E402
from test_collector import NOW, FakeGitHubAPI, _env, _frozen_now, history_pulls, pr  # noqa: E402

DOC = os.path.join(ROOT, "docs", "PR-JSON.md")
SHA = "0123456789abcdef0123456789abcdef01234567"
MAP = {"version": 1, "owners": {"docs-helper": "Documentation lead"}, "default_owner": "Maintainer",
       "not_agents": ["release/"]}
SRC_FILES = [{"filename": "src/app.py", "additions": 50, "deletions": 10},
             {"filename": "tests/test_app.py", "additions": 20, "deletions": 0}]


def open_pr(number=500, body="Agent: docs-helper", ref="work/x"):
    p = pr(number, 0, merged=False, body=body)
    p.update(closed_at=None, state="open", head={"ref": ref, "sha": SHA}, base={"ref": "main", "sha": "f" * 40})
    return p


def api_for(history=(), pull=None, files=SRC_FILES, agent_map=MAP, **kw):
    pull = pull or open_pr()
    api = FakeGitHubAPI(list(history) + [pull], {pull["number"]: files}, **kw)
    api.files_on_default = {".github/kefil-map.json": json.dumps(agent_map)} if agent_map else {}
    return api


class FakeOSV:
    """Stands in for osv.OSV; osv.check is replaced so that no request is made."""


@contextlib.contextmanager
def osv_report(report):
    original = osv.check
    osv.check = lambda files, read_file, client: report
    try:
        yield
    finally:
        osv.check = original


def run(api, *argv, osv_result=None, number=500):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), _frozen_now(), \
            osv_report(osv_result or osv.DependencyReport()):
        code = kefil_cli.main(["pr", "--repo", "o/r", "--number", str(number), *argv],
                              gh_factory=lambda repo: GitHub(repo, token="t", opener=api), osv_factory=FakeOSV)
    return code, out.getvalue(), err.getvalue()


def run_json(api, *argv, **kw):
    code, out, err = run(api, "--format", "json", *argv, **kw)
    return code, json.loads(out), err          # fails unless stdout is exactly one JSON value


def shape(value):
    """The keys of an object, recursively; lists and scalars are leaves."""
    return {k: shape(v) for k, v in value.items()} if isinstance(value, dict) else None


class TestStatuses(unittest.TestCase):
    def test_rated(self):
        code, d, _ = run_json(api_for(history_pulls(40, 4)))
        self.assertEqual(code, 0)
        self.assertEqual((d["schema"], d["schema_version"], d["status"]), ("kefil.pr-rating", "1.0", "rated"))
        self.assertEqual(d["pull_request"], {"repo": "o/r", "number": 500, "head_sha": SHA})
        self.assertEqual(d["agent"], {"name": "docs-helper", "owner": "Documentation lead", "owner_source": "agent"})
        h = d["history"]
        self.assertEqual((h["closed"], h["merged"], h["caught"], h["escaped"], h["closed_needed_for_rating"]),
                         (44, 40, 4, 0, 30))
        self.assertEqual((h["window_start"], h["window_end"]), ("2026-09-08T12:00:00Z", "2026-11-30T12:00:00Z"))
        expected = evaluate_pr(ChannelHistory(44, 4, 0), PullRequestChange(["src/app.py", "tests/test_app.py"], 80))
        self.assertEqual((d["decision"], d["rating"], d["reasons"]), (expected.decision, expected.rating, []))
        self.assertAlmostEqual(d["expected_loss"], expected.expected_loss, places=6)
        self.assertAlmostEqual(d["pd_fail"]["upper95"], expected.pd_fail_upper95, places=6)
        self.assertLess(d["pd_fail"]["mean"], d["pd_fail"]["upper95"])
        self.assertEqual((d["change"]["files"], d["change"]["lines"], d["change"]["path_class"]), (2, 80, "R2"))
        self.assertIsNone(d["error"])

    def test_no_validity_period_is_claimed(self):
        for history in ((), history_pulls(40, 4)):
            _, d, _ = run_json(api_for(history))
            self.assertEqual(d["validity"], {"status": "not_set", "valid_until": None})

    def test_short_history_is_not_rated(self):
        _, d, _ = run_json(api_for(history_pulls(12, 1)))
        self.assertEqual((d["status"], d["decision"], d["rating"]), ("not_rated", "HUMAN_REVIEW_REQUIRED", "NR"))
        self.assertEqual(d["reasons"], ["short_history"])
        self.assertIsNone(d["expected_loss"])
        self.assertIsNotNone(d["pd_fail"])

    def test_no_history_gives_no_estimate(self):
        _, d, _ = run_json(api_for())
        self.assertEqual((d["status"], d["history"]["closed"], d["pd_fail"]), ("not_rated", 0, None))

    def test_data_gap_is_not_rated(self):
        unknown = [pr(900 + i, 30, body="no line") for i in range(20)]
        _, d, _ = run_json(api_for(history_pulls(40, 4) + unknown))
        self.assertEqual((d["status"], d["rating"]), ("not_rated", "NR"))
        self.assertEqual(d["reasons"], ["data_gap_attribution"])
        self.assertEqual(d["history"]["data_gaps"], ["attribution"])

    def test_block_keeps_the_rating_and_names_both_reasons(self):
        report = osv.DependencyReport(checked=2, not_checked=1,
                                      vulnerable=[(("npm", "left`pad", "1.0.0"), 9.8, ["GHSA-x"]),
                                                  (("PyPI", "demo", "2"), None, ["PYSEC-1"])])
        files = [{"filename": ".github/workflows/ci.yml", "additions": 3, "deletions": 1}]
        code, d, _ = run_json(api_for(history_pulls(40, 4), files=files), "--fail-on", "block", osv_result=report)
        self.assertEqual(code, 1)
        self.assertEqual((d["status"], d["decision"]), ("rated", "BLOCK"))
        self.assertNotEqual(d["rating"], "NR")
        self.assertEqual(d["reasons"], ["critical_vulnerability", "blocked_path"])
        self.assertEqual(d["dependencies"], {
            "status": "checked", "checked": 2, "not_checked": 1,
            "vulnerable": [{"ecosystem": "npm", "name": "left`pad", "version": "1.0.0", "cvss": 9.8, "ids": ["GHSA-x"]},
                           {"ecosystem": "PyPI", "name": "demo", "version": "2", "cvss": None, "ids": ["PYSEC-1"]}]})

    def test_unchecked_dependencies_are_not_reported_as_clean(self):
        off = {"checked": None, "not_checked": None, "vulnerable": None}
        _, d, _ = run_json(api_for(), "--no-osv")
        self.assertEqual(d["dependencies"], {"status": "disabled", **off})
        _, d, _ = run_json(api_for(), osv_result=osv.DependencyReport(error="offline"))
        self.assertEqual(d["dependencies"], {"status": "unavailable", **off})

    def test_owner_falls_back_and_may_be_missing(self):
        _, d, _ = run_json(api_for(pull=open_pr(body="Agent: other")))
        self.assertEqual(d["agent"], {"name": "other", "owner": "Maintainer", "owner_source": "default"})
        _, d, _ = run_json(api_for(agent_map=None))
        self.assertEqual(d["agent"], {"name": "docs-helper", "owner": None, "owner_source": None})

    def test_skipped_says_why(self):
        for body, ref, reason in (("Agent: none", "work/x", "declared_human"),
                                  ("no line", "release/1", "not_agent_in_map"),
                                  ("no line", "work/x", "no_agent_found")):
            with self.subTest(reason=reason):
                code, d, _ = run_json(api_for(pull=open_pr(body=body, ref=ref)))
                self.assertEqual((code, d["status"], d["reasons"]), (0, "skipped", [reason]))
                self.assertEqual((d["agent"], d["decision"], d["rating"]), (None, None, None))
                self.assertEqual(d["pull_request"]["head_sha"], SHA)


class TestErrors(unittest.TestCase):
    def test_github_error(self):
        for extra, exit_code in (((), 2), (("--soft-errors",), 0)):
            with self.subTest(extra=extra):
                code, d, err = run_json(api_for(read_status=403), *extra)
                self.assertEqual((code, d["status"], d["error"]["code"]), (exit_code, "error", "github_error"))
                self.assertEqual((d["decision"], d["rating"]), (None, None))
                self.assertIn(d["error"]["message"], err)          # stderr is unchanged

    def test_invalid_input_and_files(self):
        code, d, _ = run_json(api_for(), "--days", "5", "--hold-back", "7")
        self.assertEqual((code, d["error"]["code"]), (2, "invalid_input"))
        code, d, _ = run_json(api_for(agent_map={"version": 1, "typo": 1}))
        self.assertEqual((code, d["error"]["code"]), (2, "invalid_input"))
        code, d, _ = run_json(api_for(), "--input", os.path.join(ROOT, "no-such-file.json"))
        self.assertEqual((code, d["error"]["code"]), (2, "io_error"))

    def test_unexpected_error_is_json_and_still_raises(self):
        out = io.StringIO()

        def broken(repo):
            raise KeyError("private detail")
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(KeyError):
            kefil_cli.main(["pr", "--repo", "o/r", "--number", "1", "--format", "json"], gh_factory=broken)
        d = json.loads(out.getvalue())
        self.assertEqual(d["error"], {"code": "internal_error", "message": "KeyError"})

    def test_a_failure_after_the_result_does_not_print_a_second_object(self):
        with tempfile.TemporaryDirectory() as folder, _env({"GITHUB_STEP_SUMMARY": folder}):   # a folder: not writable
            code, d, _ = run_json(api_for(history_pulls(40, 4)))
        self.assertEqual((code, d["status"]), (2, "rated"))


class TestShape(unittest.TestCase):
    def test_top_level_keys_never_change_with_the_status(self):
        docs = [run_json(api_for(history_pulls(40, 4)))[1], run_json(api_for())[1],
                run_json(api_for(pull=open_pr(body="Agent: none")))[1], run_json(api_for(read_status=500))[1]]
        self.assertEqual([d["status"] for d in docs], list(pr_json.STATUSES))
        for d in docs[1:]:
            self.assertEqual(list(d), list(docs[0]))
            for key in ("pull_request", "validity", "engine"):
                self.assertEqual(list(d[key]), list(docs[0][key]))

    def test_every_engine_reason_has_a_code(self):
        histories = [ChannelHistory(0, 0, 0), ChannelHistory(12, 1, 0), ChannelHistory(80, 5, 2)]
        qualities = [None, DataQuality(30, 100, 10, 10, 1), DataQuality(83, 100, 95, 10, 9)]
        for history in histories:
            for quality in qualities:
                for files in (["README.md"], ["src/a.py"], [".github/workflows/x.yml"]):
                    for cvss in ([], [5.0], [9.0]):
                        change = PullRequestChange(files, 40, cvss)
                        result = evaluate_pr(history, change, quality=quality)
                        codes = pr_json.reason_codes(history, change, result, data_gaps(quality))
                        self.assertEqual(len(codes), len(result.reasons), result)

    def test_nothing_is_added_outside_the_format(self):
        with self.assertRaises(TypeError):
            pr_json._document("rated", "o/r", 1, provisional="A")
        with self.assertRaises(ValueError):
            pr_json.skipped_document("o/r", 1, None, "because")
        with self.assertRaises(ValueError):
            pr_json.error_document("o/r", 1, "oops", "x")

    def test_engine_checksum_is_the_file_in_the_repository(self):
        import hashlib
        with open(os.path.join(ROOT, "src", "risk_engine.py"), "rb") as f:
            want = hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()
        _, d, _ = run_json(api_for())
        self.assertEqual(d["engine"]["risk_engine_sha256"], want)
        self.assertIsNone(d["engine"]["release"])

    def test_titles_paths_and_descriptions_stay_out(self):
        pull = open_pr(body="Private description\n\nAgent: docs-helper")
        pull["title"] = "Private title"
        _, out, _ = run(api_for(history_pulls(40, 4), pull=pull), "--format", "json")
        for private in ("Private", "app.py"):
            self.assertNotIn(private, out)


class TestOnlyStdoutChanges(unittest.TestCase):
    def outcome(self, *argv, pull=None, **kw):
        api = api_for(history_pulls(40, 4), pull=pull, **kw)
        with tempfile.TemporaryDirectory() as d:
            env = {"GITHUB_OUTPUT": os.path.join(d, "out"), "GITHUB_STEP_SUMMARY": os.path.join(d, "sum")}
            with _env(env):
                code, out, err = run(api, "--post", *argv)
            files = []
            for path in env.values():
                with open(path, encoding="utf-8") as f:
                    files.append(f.read())
        return out, (code, err, files, api.comment_writes)

    def test_comment_summary_outputs_and_exit_code_are_the_same(self):
        for pull, fail in ((None, "never"), (None, "strict"), (open_pr(body="Agent: none"), "never")):
            with self.subTest(fail=fail, human=pull is not None):
                text, plain = self.outcome("--fail-on", fail, pull=pull)
                body, asked = self.outcome("--fail-on", fail, "--format", "json", pull=pull)
                self.assertEqual(plain, asked)
                json.loads(body)
                self.assertNotIn('"schema"', text)

    def test_markdown_is_the_default(self):
        self.assertEqual(self.outcome()[0], self.outcome("--format", "markdown")[0])
        self.assertTrue(self.outcome()[0].startswith(kefil_cli.MARKER))


class TestDocument(unittest.TestCase):
    def setUp(self):
        with open(DOC, encoding="utf-8") as f:
            self.text = f.read()

    def test_example_is_what_kefil_prints(self):
        example = json.loads(self.text.split("<!-- EXAMPLE-START -->\n```json\n")[1].split("```\n<!-- EXAMPLE-END -->")[0])
        _, d, _ = run_json(api_for(history_pulls(40, 4)))
        for doc in (example, d):                       # these three differ on every run or engine change
            doc["generated_at"] = doc["engine"]["risk_engine_sha256"] = doc["engine"]["collector_sha256"] = "x"
        self.assertEqual(json.dumps(example, indent=2), json.dumps(d, indent=2))

    def test_every_key_and_code_is_documented(self):
        _, d, _ = run_json(api_for(history_pulls(40, 4)))

        def names(tree, prefix=""):
            for k, v in tree.items():
                yield prefix + k
                if v:
                    yield from names(v, f"{prefix}{k}.")
        documented = set(re.findall(r"`([\w.]+)`", self.text))
        missing = [n for n in names(shape(d)) if n not in documented]
        self.assertEqual(missing, [])
        codes = (*pr_json.STATUSES, *pr_json.SKIP_REASONS, *pr_json.ERROR_CODES, "critical_vulnerability",
                 "blocked_path", "short_history", "data_gap_window", "data_gap_attribution", "data_gap_causes")
        self.assertEqual([c for c in codes if c not in documented], [])


if __name__ == "__main__":
    unittest.main()
