# SPDX-License-Identifier: Apache-2.0
"""Tests for dependency vulnerabilities (src/osv.py) and their use in `kefil_cli.py pr`.

Offline and synthetic: OSV.dev and GitHub are replaced by fakes.
"""
import contextlib
import io
import json
import os
import sys
import unittest
import urllib.error

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.dirname(__file__))

import kefil_cli  # noqa: E402
import osv  # noqa: E402
from collector import GitHub  # noqa: E402
from test_collector import FakeGitHubAPI, _Resp, pr  # noqa: E402


class TestCvss(unittest.TestCase):
    def test_known_vectors(self):
        # Reference scores from the FIRST CVSS v3.1 calculator.
        cases = {
            "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H": 9.8,
            "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H": 10.0,
            "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N": 6.5,
            "CVSS:3.0/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N": 3.1,
            "CVSS:3.1/AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H": 7.8,
            "CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N": 6.1,
            "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N": 0.0,
        }
        for vector, score in cases.items():
            with self.subTest(vector=vector):
                self.assertEqual(osv.cvss3_base_score(vector), score)

    def test_not_a_v3_vector(self):
        self.assertIsNone(osv.cvss3_base_score("CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N"))
        self.assertIsNone(osv.cvss3_base_score("CVSS:3.1/AV:N"))
        self.assertIsNone(osv.cvss3_base_score(""))

    def test_record_score(self):
        v3 = {"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}
        low = {"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N"}
        self.assertEqual(osv.vuln_score({"severity": [low, v3]}), 9.8)
        self.assertEqual(osv.vuln_score({"affected": [{"severity": [v3]}]}), 9.8)
        # Only a v4 vector: fall back to the label's lower bound, never above it.
        self.assertEqual(osv.vuln_score({"severity": [{"type": "CVSS_V4", "score": "CVSS:4.0/AV:N"}],
                                         "database_specific": {"severity": "CRITICAL"}}), 9.0)
        self.assertEqual(osv.vuln_score({"database_specific": {"severity": "moderate"}}), 4.0)
        self.assertIsNone(osv.vuln_score({}))


class TestManifests(unittest.TestCase):
    def test_package_lock_v3_keeps_public_registry_only(self):
        lock = {"lockfileVersion": 3, "packages": {
            "": {"name": "app"},
            "node_modules/lodash": {"version": "4.17.15", "resolved": "https://registry.npmjs.org/lodash/-/lodash-4.17.15.tgz"},
            "node_modules/@scope/ui": {"version": "1.0.0"},
            "node_modules/a/node_modules/b": {"version": "2.0.0"},
            "node_modules/internal": {"version": "1.0.0", "resolved": "https://npm.example.internal/internal.tgz"},
            "node_modules/local": {"link": True, "version": "0.0.0"},
        }}
        self.assertEqual(osv.parse_package_lock(json.dumps(lock)),
                         {("npm", "lodash", "4.17.15"), ("npm", "@scope/ui", "1.0.0"), ("npm", "b", "2.0.0")})

    def test_package_lock_v1(self):
        lock = {"lockfileVersion": 1, "dependencies": {
            "x": {"version": "1.0.0", "dependencies": {"y": {"version": "2.0.0"}}},
            "z": {"version": "git+https://example.org/z.git"}}}
        self.assertEqual(osv.parse_package_lock(json.dumps(lock)), {("npm", "x", "1.0.0"), ("npm", "y", "2.0.0")})

    def test_package_json_exact_versions_only(self):
        pkg = {"dependencies": {"a": "1.2.3", "b": "^1.2.3", "c": "=2.0.0-beta.1"}, "devDependencies": {"d": "*"}}
        self.assertEqual(osv.parse_package_json(json.dumps(pkg)),
                         ({("npm", "a", "1.2.3"), ("npm", "c", "2.0.0-beta.1")}, 2))

    def test_requirements(self):
        text = "\n".join(["Django==3.2.0", "requests[security] == 2.25.1 ; python_version>'3'", "flask>=2",
                          "# comment", "-r base.txt", "Jinja2==2.4.1  # pinned", "git+https://x/y.git", "a==1.*"])
        self.assertEqual(osv.parse_requirements(text),
                         ({("PyPI", "django", "3.2.0"), ("PyPI", "requests", "2.25.1"), ("PyPI", "jinja2", "2.4.1")}, 3))

    def test_manifest_kind(self):
        self.assertEqual(osv.manifest_kind("web/package-lock.json"), "package-lock")
        self.assertEqual(osv.manifest_kind("package.json"), "package-json")
        self.assertEqual(osv.manifest_kind("requirements-dev.txt"), "requirements")
        self.assertIsNone(osv.manifest_kind("src/requirements.py"))

    def test_only_added_or_changed_versions_are_new(self):
        base = {"requirements.txt": "django==3.2.0\nflask==2.0.0\n"}
        head = {"requirements.txt": "django==3.2.0\nflask==2.0.1\nrequests==2.25.1\n"}
        files = [{"filename": "requirements.txt", "status": "modified"}]
        got, _ = osv.new_packages(files, lambda p, side: (head if side == "head" else base).get(p))
        self.assertEqual(got, {("PyPI", "flask", "2.0.1"), ("PyPI", "requests", "2.25.1")})

    def test_removed_and_unreadable_manifests(self):
        files = [{"filename": "requirements.txt", "status": "removed"},
                 {"filename": "package-lock.json", "status": "added"}]
        got, not_checked = osv.new_packages(files, lambda p, side: "{not json")
        self.assertEqual((got, not_checked), (set(), 1))


class FakeOSV:
    """Answers /v1/querybatch and /v1/vulns/{id} from a table of known vulnerabilities."""

    def __init__(self, vulns, records, status=None, page=None):
        self.vulns, self.records, self.status, self.page = vulns, records, status, page
        self.requests = []

    def __call__(self, req, timeout=None):
        path = req.full_url.split("://", 1)[1].split("/", 1)[1]
        body = json.loads(req.data) if req.data else None
        self.requests.append((req.get_method(), "/" + path, body))
        if self.status:
            raise urllib.error.HTTPError(req.full_url, self.status, "err", {}, None)
        if path == "v1/querybatch":
            results = []
            for q in body["queries"]:
                key = (q["package"]["ecosystem"], q["package"]["name"], q["version"])
                ids = self.vulns.get(key, [])
                if self.page and key == self.page and "page_token" not in q:
                    results.append({"vulns": [{"id": ids[0]}], "next_page_token": "t1"})
                elif self.page and key == self.page:
                    results.append({"vulns": [{"id": i} for i in ids[1:]]})
                else:
                    results.append({"vulns": [{"id": i} for i in ids]} if ids else {})
            return _Resp({"results": results})
        return _Resp(self.records[path.rsplit("/", 1)[1]])


CRIT = {"severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}]}
MED = {"severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N"}]}


class TestCheck(unittest.TestCase):
    def files(self):
        return [{"filename": "requirements.txt", "status": "modified"}]

    def reader(self, head, base="django==3.2.0\n"):
        return lambda p, side: head if side == "head" else base

    def test_scores_per_package_and_what_is_sent(self):
        api = FakeOSV({("PyPI", "requests", "2.25.1"): ["GHSA-1", "GHSA-2"], ("PyPI", "flask", "0.1"): ["PYSEC-9"]},
                      {"GHSA-1": MED, "GHSA-2": CRIT, "PYSEC-9": {}})
        rep = osv.check(self.files(), self.reader("django==3.2.0\nrequests==2.25.1\nflask==0.1\nsix==1.16.0\n"),
                        osv.OSV(api="https://osv.test", opener=api))
        self.assertEqual(rep.checked, 3)
        self.assertEqual(rep.cvss, [9.8])                   # flask has a vulnerability with no usable score
        self.assertEqual(rep.unscored, 1)
        self.assertEqual(len(rep.vulnerable), 2)
        sent = api.requests[0][2]["queries"]
        self.assertEqual({q["package"]["name"] for q in sent}, {"requests", "flask", "six"})   # not django: unchanged
        self.assertTrue(all(set(q) == {"package", "version"} for q in sent))                  # names and versions only

    def test_pagination(self):
        api = FakeOSV({("PyPI", "requests", "2.25.1"): ["GHSA-1", "GHSA-2"]}, {"GHSA-1": MED, "GHSA-2": CRIT},
                      page=("PyPI", "requests", "2.25.1"))
        rep = osv.check(self.files(), self.reader("requests==2.25.1\n"), osv.OSV(api="https://osv.test", opener=api))
        self.assertEqual(rep.vulnerable[0][2], ["GHSA-1", "GHSA-2"])
        self.assertEqual(rep.cvss, [9.8])

    def test_no_new_packages_means_no_request(self):
        api = FakeOSV({}, {})
        rep = osv.check(self.files(), self.reader("django==3.2.0\n"), osv.OSV(opener=api))
        self.assertEqual((rep.checked, api.requests), (0, []))

    def test_outage_is_reported_not_raised(self):
        rep = osv.check(self.files(), self.reader("requests==2.25.1\n"),
                        osv.OSV(api="https://osv.test", opener=FakeOSV({}, {}, status=503)))
        self.assertIn("503", rep.error)
        self.assertEqual(rep.cvss, [])

    def test_bad_vulnerability_id_is_not_requested(self):
        api = FakeOSV({("PyPI", "requests", "2.25.1"): ["../../evil"]}, {})
        rep = osv.check(self.files(), self.reader("requests==2.25.1\n"), osv.OSV(api="https://osv.test", opener=api))
        self.assertIn("unexpected vulnerability id", rep.error)
        self.assertEqual(len(api.requests), 1)


class ContentsGitHub(FakeGitHubAPI):
    """FakeGitHubAPI plus the contents endpoint, serving manifests at base and head."""

    def __init__(self, pulls, files, contents):
        super().__init__(pulls, files)
        self.contents = contents

    def __call__(self, req, timeout=None):
        url = req.full_url
        if "/contents/" in url:
            import urllib.parse
            u = urllib.parse.urlparse(url)
            path = urllib.parse.unquote(u.path.split("/contents/", 1)[1])
            ref = dict(urllib.parse.parse_qsl(u.query)).get("ref")   # None: default branch (agent map)
            text = self.contents.get((ref, path))
            if text is None:
                raise urllib.error.HTTPError(url, 404, "nf", {}, None)
            assert req.headers.get("Accept") == "application/vnd.github.raw+json"
            return _RawResp(text)
        return super().__call__(req, timeout)


class _RawResp(io.BytesIO):
    def __init__(self, text):
        super().__init__(text.encode())

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class TestCommandLineWithOSV(unittest.TestCase):
    def setUp(self):
        p = pr(9, 0, merged=False, body="Agent: x")
        p["closed_at"] = None
        p["base"], p["head"] = {"sha": "b0"}, {"sha": "h1"}
        self.gh = ContentsGitHub([p], {9: [{"filename": "requirements.txt", "status": "modified",
                                            "additions": 1, "deletions": 0}]},
                                 {("b0", "requirements.txt"): "django==3.2.0\n",
                                  ("h1", "requirements.txt"): "django==3.2.0\nrequests==2.25.1\n"})

    def run_cli(self, argv, osv_api):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = kefil_cli.main(argv, gh_factory=lambda repo: GitHub(repo, token="t", opener=self.gh),
                                  osv_factory=lambda: osv.OSV(api="https://osv.test", opener=osv_api))
        return code, out.getvalue(), err.getvalue()

    def test_critical_dependency_blocks(self):
        api = FakeOSV({("PyPI", "requests", "2.25.1"): ["GHSA-1"]}, {"GHSA-1": CRIT})
        code, out, err = self.run_cli(["pr", "--repo", "o/r", "--number", "9", "--fail-on", "block"], api)
        self.assertEqual(code, 1, err)
        self.assertIn("CVSS 9.8", out)
        self.assertIn("`requests@2.25.1` GHSA-1", out)

    def test_no_osv_flag_and_outage(self):
        api = FakeOSV({("PyPI", "requests", "2.25.1"): ["GHSA-1"]}, {"GHSA-1": CRIT})
        code, out, _ = self.run_cli(["pr", "--repo", "o/r", "--number", "9", "--fail-on", "block", "--no-osv"], api)
        self.assertEqual(code, 0)
        self.assertEqual(api.requests, [])
        code, out, err = self.run_cli(["pr", "--repo", "o/r", "--number", "9", "--fail-on", "block"],
                                      FakeOSV({}, {}, status=503))
        self.assertEqual(code, 0)                           # unknown is not a block
        self.assertIn("dependencies not checked", out)
        self.assertIn("::warning::", err)

    def test_package_names_are_inert_in_the_comment(self):
        self.gh.contents[("h1", "package-lock.json")] = json.dumps({"lockfileVersion": 3, "packages": {
            "node_modules/x`@team <b>": {"version": "1.0.0"}}})
        self.gh.files[9] = [{"filename": "package-lock.json", "status": "added", "additions": 5, "deletions": 0}]
        api = FakeOSV({("npm", "x`@team <b>", "1.0.0"): ["GHSA-3"]}, {"GHSA-3": MED})
        code, out, _ = self.run_cli(["pr", "--repo", "o/r", "--number", "9"], api)
        self.assertEqual(code, 0)
        self.assertIn("`x-@team-b-@1.0.0`", out)
        self.assertNotIn("<b>", out)


if __name__ == "__main__":
    unittest.main()
