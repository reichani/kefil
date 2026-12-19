# SPDX-License-Identifier: Apache-2.0
"""The GitHub Action (action.yml) and the workflow template must stay in step with the CLI.

Checked without a YAML library (standard library only): every input is used,
every value the action passes is accepted by kefil_cli's parser, inputs reach
the shell only through environment variables, and the template uses only
inputs that exist.
"""
import os
import re
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

import kefil_cli  # noqa: E402


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


ACTION = read("action.yml")
TEMPLATE = read("examples/workflows/kefil.yml")


def inputs_with_defaults():
    block = ACTION.split("\ninputs:\n", 1)[1].split("\noutputs:\n", 1)[0]
    found = {}
    for m in re.finditer(r"^  ([a-z-]+):\n(?:    .*\n)*?    default: (.*)$", block, flags=re.M):
        found[m.group(1)] = m.group(2).strip().strip('"')
    return found


class TestAction(unittest.TestCase):
    def test_every_input_is_used(self):
        inputs = inputs_with_defaults()
        self.assertEqual(set(inputs), {"github-token", "languages", "post-comment", "fail-on", "days",
                                       "hold-back", "agent-keys", "cause-keys", "osv", "live-progress"})
        runs = ACTION.split("\nruns:\n", 1)[1]
        for name in inputs:
            self.assertIn("${{ inputs.%s }}" % name, runs, name)

    def test_defaults_are_accepted_by_the_cli(self):
        d = inputs_with_defaults()
        args = kefil_cli.build_parser().parse_args([
            "pr", "--repo", "o/r", "--number", "1", "--lang", d["languages"], "--fail-on", d["fail-on"],
            "--days", d["days"], "--hold-back", d["hold-back"], "--agent-keys", d["agent-keys"],
            "--cause-keys", d["cause-keys"], "--post", "--live-progress"])
        self.assertEqual(args.fail_on, "never")            # advisory unless the user opts in
        self.assertEqual(d["post-comment"], "true")
        self.assertEqual(d["live-progress"], "true")
        self.assertTrue(args.live_progress)

    def test_inputs_reach_the_shell_only_through_env(self):
        run_blocks = re.findall(r"^      run: \|\n((?:        .*\n?)+)", ACTION, flags=re.M)
        self.assertTrue(run_blocks)
        for block in run_blocks:
            self.assertNotIn("${{", block)

    def test_outputs_match_what_the_cli_writes(self):
        for name in ("decision", "rating", "agent"):
            self.assertIn(f"steps.rate.outputs.{name}", ACTION)

    def test_template_uses_existing_inputs_and_needs_write_permission(self):
        with_block = TEMPLATE.split("with:\n", 1)[1]
        used = set(re.findall(r"^\s+([a-z-]+):", with_block, flags=re.M))
        self.assertTrue(used <= set(inputs_with_defaults()), used)
        self.assertIn("pull-requests: write", TEMPLATE)
        self.assertIn("uses: reichani/kefil@", TEMPLATE)


# ---------------------------------------------------------------------------
# End to end: run the action's own shell step against a local fake GitHub API.
# ---------------------------------------------------------------------------

import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import threading  # noqa: E402
from datetime import datetime, timedelta, timezone  # noqa: E402
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer  # noqa: E402
from urllib.parse import parse_qsl, urlparse  # noqa: E402


def _ago(days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


class _FakeGitHub(BaseHTTPRequestHandler):
    state = None          # set per test: {"pulls": [...], "files": {...}, "comments": {...}, "auth": [...]}

    def log_message(self, *a):
        pass

    def _send(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _route(self, method):
        st = _FakeGitHub.state
        st["auth"].append(self.headers.get("Authorization"))
        url = urlparse(self.path)
        q = dict(parse_qsl(url.query))
        prefix = "/repos/acme/shop"
        if not url.path.startswith(prefix):
            return self._send(404, {"message": "Not Found"})
        path = url.path[len(prefix):]
        page, per = int(q.get("page", 1)), int(q.get("per_page", 30))
        sl = slice((page - 1) * per, page * per)
        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length)) if length else None
        parts = path.split("/")
        if method == "GET" and path == "/pulls" and st.get("fail_listing"):
            return self._send(502, {"message": "Bad Gateway"})
        if method == "GET" and path == "/pulls":
            pulls = sorted(st["pulls"], key=lambda p: p["updated_at"], reverse=True)
            return self._send(200, [p for p in pulls if p["state"] == "closed"][sl])
        if method == "GET" and len(parts) == 3 and parts[1] == "pulls":
            return self._send(200, next(p for p in st["pulls"] if p["number"] == int(parts[2])))
        if method == "GET" and len(parts) == 4 and parts[3] == "files":
            return self._send(200, st["files"].get(int(parts[2]), [])[sl])
        if len(parts) == 4 and parts[1] == "issues" and parts[3] == "comments":
            n = int(parts[2])
            if method == "GET":
                return self._send(200, st["comments"].get(n, [])[sl])
            cid = st["next_comment_id"]
            st["next_comment_id"] += 1
            st["comments"].setdefault(n, []).append({"id": cid, "body": payload["body"]})
            st["comment_writes"].append(payload["body"])
            return self._send(201, {"id": cid})
        if method == "PATCH" and path.startswith("/issues/comments/"):
            cid = int(parts[-1])
            for cs in st["comments"].values():
                for c in cs:
                    if c["id"] == cid:
                        c["body"] = payload["body"]
                        st["comment_writes"].append(payload["body"])
                        return self._send(200, {"id": cid})
            return self._send(404, {"message": "Not Found"})
        return self._send(404, {"message": "Not Found"})

    def do_GET(self):
        self._route("GET")

    def do_POST(self):
        self._route("POST")

    def do_PATCH(self):
        self._route("PATCH")


def _rate_step_script():
    step = ACTION.split("- name: Rate the pull request", 1)[1]
    block = step.split("      run: |\n", 1)[1]
    return "\n".join(line[8:] for line in block.splitlines() if line.startswith("        ") or not line.strip())


class TestActionEndToEnd(unittest.TestCase):
    """The shell step of action.yml, run as GitHub would run it, against a fake API."""

    @classmethod
    def setUpClass(cls):
        if not shutil.which("bash"):
            raise unittest.SkipTest("bash not available")
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _FakeGitHub)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.shim = tempfile.mkdtemp()
        os.symlink(sys.executable, os.path.join(cls.shim, "python3"))  # the action calls `python3`

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        shutil.rmtree(cls.shim, ignore_errors=True)

    def setUp(self):
        pulls = []
        for i in range(34):                       # 34 merged, 4 caught, 1 escaped: a rated channel
            pulls.append({"number": 100 + i, "state": "closed", "body": "Agent: shop-assistant",
                          "labels": [], "closed_at": _ago(10 + i), "merged_at": _ago(10 + i),
                          "updated_at": _ago(10 + i)})
        for i in range(4):
            pulls.append({"number": 200 + i, "state": "closed", "body": "Agent: shop-assistant",
                          "labels": [], "closed_at": _ago(20 + i), "merged_at": None, "updated_at": _ago(20 + i)})
        pulls.append({"number": 300, "state": "closed", "body": "Human fix.\n\nCause: #105", "labels": [],
                      "closed_at": _ago(9), "merged_at": _ago(9), "updated_at": _ago(9)})
        pulls.append({"number": 400, "state": "open", "body": "Adds CSV export.\n\nAgent: shop-assistant",
                      "labels": [], "closed_at": None, "merged_at": None, "updated_at": _ago(0)})
        pulls.append({"number": 401, "state": "open", "body": "A person's change", "labels": [],
                      "closed_at": None, "merged_at": None, "updated_at": _ago(0)})
        files = {400: [{"filename": "app/orders/export.py", "additions": 120, "deletions": 4},
                       {"filename": "tests/test_export.py", "additions": 40, "deletions": 0}]}
        _FakeGitHub.state = {"pulls": pulls, "files": files, "comments": {}, "auth": [],
                             "next_comment_id": 7000, "comment_writes": []}
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_step(self, number, **overrides):
        defaults = inputs_with_defaults()
        env = {
            "PATH": self.shim + os.pathsep + os.environ.get("PATH", ""),
            "GITHUB_ACTION_PATH": ROOT,
            "GITHUB_API_URL": f"http://127.0.0.1:{self.server.server_address[1]}",
            "GITHUB_OUTPUT": os.path.join(self.tmp, "output"),
            "GITHUB_STEP_SUMMARY": os.path.join(self.tmp, "summary"),
            "GITHUB_RUN_ID": "12345",
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_JOB": "rate",
            "GITHUB_TOKEN": "test-token",
            "KEFIL_REPO": "acme/shop",
            "KEFIL_PR": str(number),
            "KEFIL_LANG": defaults["languages"],
            "KEFIL_POST": defaults["post-comment"],
            "KEFIL_LIVE_PROGRESS": defaults["live-progress"],
            "KEFIL_FAIL_ON": defaults["fail-on"],
            "KEFIL_DAYS": defaults["days"],
            "KEFIL_HOLD_BACK": defaults["hold-back"],
            "KEFIL_AGENT_KEYS": defaults["agent-keys"],
            "KEFIL_CAUSE_KEYS": defaults["cause-keys"],
            "KEFIL_OSV": "false",
        }
        env.update(overrides)
        return subprocess.run(["bash", "-e", "-c", _rate_step_script()], env=env, capture_output=True,
                              text=True, timeout=60)

    def outputs(self):
        with open(os.path.join(self.tmp, "output")) as f:
            return dict(line.split("=", 1) for line in f.read().splitlines())

    def test_agent_pull_request_gets_one_comment_kept_up_to_date(self):
        r = self.run_step(400, KEFIL_LIVE_PROGRESS="false")
        self.assertEqual(r.returncode, 0, r.stderr)
        comments = _FakeGitHub.state["comments"][400]
        self.assertEqual(len(comments), 1)
        self.assertIn("closed 38, caught 4, escaped 1", comments[0]["body"])
        self.assertIn("### Kefil:", comments[0]["body"])
        out = self.outputs()
        self.assertEqual(out["agent"], "shop-assistant")
        self.assertIn(out["decision"], {"LIGHT_REVIEW", "STANDARD_REVIEW", "STRICT_HUMAN_GATE"})
        self.assertNotEqual(out["rating"], "NR")
        self.assertTrue(all(a == "Bearer test-token" for a in _FakeGitHub.state["auth"]))

        _FakeGitHub.state["files"][400].append({"filename": "app/orders/views.py", "additions": 30, "deletions": 2})
        r = self.run_step(400, KEFIL_LANG="en,tr", KEFIL_LIVE_PROGRESS="false")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(_FakeGitHub.state["comments"][400]), 1)        # edited, not duplicated
        self.assertIn("in 3 files", _FakeGitHub.state["comments"][400][0]["body"])

    def test_default_live_progress_is_separate_and_finalizes_in_place(self):
        r = self.run_step(400, KEFIL_LANG="en,tr")
        self.assertEqual(r.returncode, 0, r.stderr)
        st = _FakeGitHub.state
        comments = st["comments"][400]
        self.assertEqual(len(comments), 2)
        marker = "<!-- kefil:process-status:12345-1-rate -->"
        progress = next(c for c in comments if marker in c["body"])
        rating = next(c for c in comments if "<!-- kefil:pr-comment -->" in c["body"])
        self.assertNotEqual(progress["id"], rating["id"])
        self.assertIn("[GitHub Actions #12345]", progress["body"])
        self.assertIn("**Show or publish the result:** ✓ Completed", progress["body"])
        self.assertIn("**Sonucu göster veya yayımla:** ✓ Tamamlandı", progress["body"])
        self.assertIn("**Check new dependencies:** – Skipped", progress["body"])
        self.assertNotIn("⏳ In progress", progress["body"])
        self.assertTrue(any(marker in body and "⏳ In progress" in body
                            for body in st["comment_writes"]))
        self.assertIn("closed 38, caught 4, escaped 1", rating["body"])
        decision = self.outputs()

        # A new run gets its own status, not a new authoritative rating comment.
        r = self.run_step(400, GITHUB_RUN_ID="12346")
        self.assertEqual(r.returncode, 0, r.stderr)
        comments = st["comments"][400]
        self.assertEqual(len(comments), 3)
        self.assertEqual(sum("<!-- kefil:pr-comment -->" in c["body"] for c in comments), 1)
        self.assertEqual(self.outputs(), decision)

        # Opting out of status comments leaves the rating decision unchanged.
        r = self.run_step(400, GITHUB_RUN_ID="12347", KEFIL_LIVE_PROGRESS="false")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(st["comments"][400]), 3)
        self.assertEqual(self.outputs(), decision)

    def test_human_pull_request_is_skipped_without_a_comment(self):
        r = self.run_step(401)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn(401, _FakeGitHub.state["comments"])
        self.assertEqual(self.outputs()["decision"], "SKIPPED")

    def test_post_false_and_fail_on(self):
        _FakeGitHub.state["files"][400] = [{"filename": ".github/workflows/deploy.yml", "additions": 2, "deletions": 1}]
        r = self.run_step(400, KEFIL_POST="false", KEFIL_FAIL_ON="block")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(_FakeGitHub.state["comments"], {})
        self.assertEqual(self.outputs()["decision"], "BLOCK")
        with open(os.path.join(self.tmp, "summary")) as f:
            self.assertIn("### Kefil:", f.read())

    def test_github_outage_warns_in_advisory_mode_and_fails_otherwise(self):
        _FakeGitHub.state["fail_listing"] = True
        r = self.run_step(400)
        self.assertEqual(r.returncode, 0, r.stderr)                          # fail-on: never
        self.assertIn("::warning::", r.stderr)
        self.assertEqual(self.outputs()["decision"], "ERROR")
        r = self.run_step(400, KEFIL_FAIL_ON="block")
        self.assertEqual(r.returncode, 2)

    def test_a_crafted_input_is_not_executed(self):
        marker = os.path.join(self.tmp, "pwned")
        r = self.run_step(400, KEFIL_LANG=f"en; touch {marker}")
        self.assertNotEqual(r.returncode, 0)                                # rejected as a language list
        self.assertFalse(os.path.exists(marker))


if __name__ == "__main__":
    unittest.main()
