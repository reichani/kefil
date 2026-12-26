# SPDX-License-Identifier: Apache-2.0
"""The data-boundary check catches what docs/DATA-BOUNDARY.md excludes.

Every sample secret and personal-data value below is built at run time from
pieces, so this file itself holds none and passes the check it tests.
"""
import importlib.util
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "data-boundary.yml")


def _tool():
    spec = importlib.util.spec_from_file_location(
        "check_data_boundary", os.path.join(ROOT, "scripts", "check_data_boundary.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cdb = _tool()


def kinds(text):
    return {kind for _, kind in cdb.scan_line(text)}


def levels(text):
    return {level for level, _ in cdb.scan_line(text)}


def tckn(first9):
    d = [int(c) for c in first9]
    d10 = ((sum(d[0:9:2]) * 7) - sum(d[1:8:2])) % 10
    d11 = (sum(d) + d10) % 10
    return first9 + str(d10) + str(d11)


def iban(country, bban):
    moved = bban + country + "00"
    check = 98 - int("".join(str(int(c, 36)) for c in moved)) % 97
    return f"{country}{check:02d}{bban}"


def luhn(prefix15):
    digits = [int(c) for c in prefix15]
    total = 0
    for i, n in enumerate(reversed(digits)):
        if i % 2 == 0:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return prefix15 + str((10 - total % 10) % 10)


AT = "@"
SECRETS = {
    "GitHub token": "gh" + "p_" + "aB3" * 12,
    "AWS access key": "AK" + "IA" + "QWERTYUIOPASDFGH",
    "Google API key": "AI" + "za" + "Sy" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q",
    "Slack token": "xo" + "xb-" + "123456789012-abcdefghijkl",
    "Stripe key": "sk" + "_live_" + "4eC39HqLyjWDarjtT1zdp7dc",
    "Anthropic API key": "sk-" + "ant-" + "api03-" + "x7Yz" * 6,
    "OpenAI API key": "sk-" + "proj-" + "Ab1Cd2Ef3Gh4Ij5Kl6Mn7Op8",
    "npm token": "np" + "m_" + "a1B2" * 9,
    "JSON web token": "ey" + "JhbGciOiJIUzI1NiJ9." + "ey" + "JzdWIiOiIxMjM0NTY3ODkwIn0." + "dozjgNryP4J3jVmNHl0w5N",
    "private key": "-----BEGIN " + "RSA PRIVATE" + " KEY-----",
}


class TestSecrets(unittest.TestCase):
    def test_every_secret_kind_is_an_error(self):
        for kind, value in SECRETS.items():
            with self.subTest(kind=kind):
                found = cdb.scan_line(f'token = "{value}"')
                self.assertIn((cdb.ERROR, kind), found)

    def test_password_in_a_url(self):
        self.assertIn("password in a URL", kinds("postgres://app:" + "S3cretPa55" + AT + "db.company.com:5432/main"))
        self.assertNotIn("password in a URL", kinds("https://user:${DB_PASSWORD}" + AT + "db.company.com/"))  # kefil-boundary: allow test sample
        self.assertNotIn("password in a URL", kinds("https://user:<password>" + AT + "host.example.com/"))  # kefil-boundary: allow test sample

    def test_literal_secret_assignment_is_a_warning(self):
        self.assertEqual(levels('api_key = "' + "q8Zr2LmV9xKt" + '"'), {cdb.WARNING})
        self.assertEqual(kinds('password: "${{ secrets.DB_PASSWORD }}"'), set())
        self.assertEqual(kinds('api_key = "your-api-key-here"'), set())
        self.assertEqual(kinds("api_key = os.environ['API_KEY']"), set())


class TestPersonalData(unittest.TestCase):
    def test_email_addresses(self):
        self.assertIn("e-mail address", kinds("Contact ayse.yilmaz" + AT + "firma.com.tr"))
        for allowed in ("your.email" + AT + "example.com", "ci" + AT + "build.example.org",
                        "123+someone" + AT + "users.noreply.github.com", "noreply" + AT + "anthropic.com"):
            with self.subTest(allowed=allowed):
                self.assertEqual(kinds(allowed), set())
        self.assertIn("e-mail address", kinds("someone" + AT + "anthropic.com"))

    def test_turkish_mobile_numbers(self):
        for number in ("0532 123 45 67", "+90 532 123 4567", "05321234567", "(532) 123 45 67"):  # kefil-boundary: allow test sample
            with self.subTest(number=number):
                self.assertIn("Turkish mobile number", kinds("Tel: " + number))
        self.assertEqual(kinds("version 5.32.1, 1234 merged"), set())

    def test_other_phone_numbers_are_warnings(self):
        self.assertEqual(cdb.scan_line("+31 6 8462 2980"), [(cdb.WARNING, "phone number")])  # kefil-boundary: allow test sample

    def test_national_id_needs_a_valid_checksum(self):
        valid = tckn("123456789")
        self.assertIn("Turkish national ID number", kinds(f"TC: {valid}"))
        broken = valid[:-1] + str((int(valid[-1]) + 1) % 10)
        self.assertEqual(kinds(f"TC: {broken}"), set())
        self.assertEqual(kinds(f"pd 0.{valid}"), set())

    def test_iban_needs_a_valid_checksum(self):
        good = iban("TR", "0006100519786457841326")
        self.assertIn("IBAN", kinds("IBAN: " + good))
        spaced = " ".join(good[i:i + 4] for i in range(0, len(good), 4))
        self.assertIn("IBAN", kinds("IBAN: " + spaced))
        bad = good[:2] + f"{(int(good[2:4]) + 1) % 100:02d}" + good[4:]
        self.assertEqual(kinds("IBAN: " + bad), set())

    def test_card_numbers_need_luhn_and_skip_published_test_cards(self):
        card = luhn("453201511283036")
        self.assertIn("payment card number", kinds("card " + card))
        self.assertIn("payment card number", kinds("card " + " ".join(card[i:i + 4] for i in range(0, 16, 4))))
        self.assertEqual(kinds("card " + card[:-1] + str((int(card[-1]) + 1) % 10)), set())
        self.assertEqual(kinds("card 4242 4242 4242 4242"), set())


class TestInternalUrls(unittest.TestCase):
    def test_internal_hosts_are_errors(self):
        for url in ("http://10.0.12.5:8080/admin", "https://jira.corp/browse/X-1", "https://build.internal/job",  # kefil-boundary: allow test sample
                    "http://192.168.1.20/", "https://nas.local/share"):  # kefil-boundary: allow test sample
            with self.subTest(url=url):
                self.assertIn("internal URL", kinds(url))

    def test_public_example_and_loopback_hosts_are_fine(self):
        for url in ("https://osv.dev/list", "http://localhost:8000/", "http://127.0.0.1:5000",
                    "https://npm.example.internal/x.tgz", "git+https://x/y.git"):
            with self.subTest(url=url):
                self.assertEqual(kinds(url), set())

    def test_single_label_host_and_bare_private_ip_are_warnings(self):
        self.assertEqual(cdb.scan_line("see http://jenkins/job/1"),  # kefil-boundary: allow test sample
                         [(cdb.WARNING, "URL with a single-label host (may be internal)")])
        self.assertEqual(cdb.scan_line("server at 10.1.2.3"), [(cdb.WARNING, "private IP address")])  # kefil-boundary: allow test sample
        self.assertEqual(kinds("version 10.1.2.3.4"), set())


class TestAllowAndTrailers(unittest.TestCase):
    def test_allow_marker_with_a_reason_is_reported_as_allowed(self):
        line = "demo" + AT + "acme-labs.com  <!-- kefil-boundary: allow synthetic demo address -->"
        findings = cdb.scan_lines([(3, line)], "examples/x.md")
        self.assertEqual(len(findings), 1)
        self.assertTrue(findings[0].allowed)
        out = io.StringIO()
        self.assertEqual(cdb.report(findings, out=out), 0)
        self.assertIn("::notice", out.getvalue())

    def test_allow_marker_without_a_reason_does_not_count(self):
        line = "demo" + AT + "acme-labs.com kefil-boundary: allow"
        self.assertFalse(cdb.scan_lines([(1, line)], "x.md")[0].allowed)

    def test_git_trailers_in_commit_messages_are_skipped(self):
        message = ["Add check", "", "Signed-off-by: Ayse Yilmaz <ayse" + AT + "firma.com.tr>"]
        self.assertEqual(cdb.scan_lines(((None, t) for t in message), "commit abc", trailers_ok=True), [])
        self.assertEqual(len(cdb.scan_lines(((None, t) for t in message), "pull request description")), 1)


class TestParticipants(unittest.TestCase):
    def test_published_tables_pass(self):
        folder = os.path.join(ROOT, "data", "participants")
        for dirpath, _, files in os.walk(folder):
            for name in files:
                path = os.path.join(dirpath, name)
                rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
                with open(path, encoding="utf-8") as f:
                    with self.subTest(path=rel):
                        self.assertEqual(cdb.check_participant_file(rel, f.read()), [])

    def test_unknown_column_and_free_text_fail(self):
        path = "data/participants/p02/channels.csv"
        found = cdb.check_participant_file(path, "channel,closed,pr_title\nC01,10,x\n")
        self.assertEqual([f.line for f in found], [1])
        found = cdb.check_participant_file(path, "channel,role,closed\nC01,fix login bug for #412 on checkout page,10\n")
        self.assertEqual([(f.level, f.line) for f in found], [(cdb.ERROR, 2)])

    def test_only_tables_and_readme_may_enter(self):
        found = cdb.check_participant_file("data/participants/p02/export.json", "{}")
        self.assertEqual(len(found), 1)
        self.assertEqual(cdb.check_participant_file("benchmarks/aidev/x.json", "{}"), [])


class TestReport(unittest.TestCase):
    def test_values_are_never_printed(self):
        secret = SECRETS["GitHub token"]
        email = "ayse" + AT + "firma.com.tr"
        findings = cdb.scan_lines([(7, f"{secret} {email}")], "src/config.py")
        out = io.StringIO()
        old = os.environ.pop("GITHUB_STEP_SUMMARY", None)
        with tempfile.NamedTemporaryFile("r+", suffix=".md") as summary:
            os.environ["GITHUB_STEP_SUMMARY"] = summary.name
            try:
                self.assertEqual(cdb.report(findings, out=out), 1)
            finally:
                del os.environ["GITHUB_STEP_SUMMARY"]
                if old is not None:
                    os.environ["GITHUB_STEP_SUMMARY"] = old
            written = out.getvalue() + summary.read()
        self.assertIn("file=src/config.py,line=7", out.getvalue())
        self.assertNotIn(secret, written)
        self.assertNotIn(email, written)
        self.assertNotIn("firma", written)

    def test_warnings_alone_pass(self):
        findings = cdb.scan_lines([(1, "+31 6 8462 2980")], "docs/x.md")  # kefil-boundary: allow test sample
        self.assertEqual(cdb.report(findings, out=io.StringIO()), 0)


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class TestPullRequestScan(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cwd = os.getcwd()
        os.chdir(self.dir)
        env = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        self.env = {**os.environ, **env, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t" + AT + "example.com",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t" + AT + "example.com"}
        self.git("init", "-q")
        self.write("README.md", "line one\nline two\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "base")
        self.base = self.git("rev-parse", "HEAD").strip()

    def tearDown(self):
        os.chdir(self.cwd)
        shutil.rmtree(self.dir, ignore_errors=True)

    def git(self, *args):
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True, env=self.env).stdout

    def write(self, path, text):
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def test_added_lines_commit_messages_and_description(self):
        self.write("README.md", "line one\nline two\nmail ayse" + AT + "firma.com.tr\n")
        self.write("data/participants/p02/raw.json", "{}\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "add contact\n\nCall 0532 123 45 67\n\nSigned-off-by: t <t" + AT + "firma.com.tr>")  # kefil-boundary: allow test sample
        head = self.git("rev-parse", "HEAD").strip()
        event = os.path.join(self.dir, "event.json")
        with open(event, "w", encoding="utf-8") as f:
            json.dump({"pull_request": {"title": "Add contact", "body": "Key: " + SECRETS["AWS access key"]}}, f)
        found = {(f.where, f.line, f.kind) for f in cdb.scan_pull_request(self.base, head, event)}
        sha = head[:7]
        self.assertIn(("README.md", 3, "e-mail address"), found)
        self.assertIn(("data/participants/p02/raw.json", None,
                       "file type not allowed in data/participants (aggregate CSV or README only)"), found)
        self.assertTrue(any(w.startswith("commit ") and k == "Turkish mobile number" for w, _, k in found))
        self.assertFalse(any(w.startswith("commit ") and k == "e-mail address" for w, _, k in found), sha)
        self.assertIn(("pull request description", None, "AWS access key"), found)

    def test_lines_already_on_the_base_branch_are_not_reported(self):
        self.write("README.md", "line one\nline two\nmail ayse" + AT + "firma.com.tr\n")
        self.git("commit", "-qam", "earlier")
        base = self.git("rev-parse", "HEAD").strip()
        self.write("README.md", "line one\nline two\nmail ayse" + AT + "firma.com.tr\nline four\n")
        self.git("commit", "-qam", "later")
        head = self.git("rev-parse", "HEAD").strip()
        self.assertEqual(cdb.scan_pull_request(base, head, None), [])


@unittest.skipUnless(shutil.which("git") and os.path.isdir(os.path.join(ROOT, ".git")), "not a git checkout")
class TestRepositoryIsClean(unittest.TestCase):
    def test_every_tracked_file_passes(self):
        cwd = os.getcwd()
        os.chdir(ROOT)
        try:
            files = subprocess.run(["git", "ls-files"], check=True, capture_output=True, text=True).stdout.splitlines()
            problems = [f for f in cdb.scan_files(files) if not f.allowed and f.level == cdb.ERROR]
        finally:
            os.chdir(cwd)
        self.assertEqual([(f.kind, f.location()) for f in problems], [])


class TestWorkflow(unittest.TestCase):
    def test_runs_read_only_pinned_and_from_the_base_branch(self):
        with open(WORKFLOW, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("contents: read", text)
        self.assertNotIn("write", text.split("jobs:")[0])
        self.assertIn("persist-credentials: false", text)
        for line in text.splitlines():
            if "uses:" in line:
                self.assertRegex(line, r"@[0-9a-f]{40}\b")
        self.assertIn('git show "$BASE_SHA:scripts/check_data_boundary.py"', text)
        self.assertNotIn("${{ github.event.pull_request.title", text)
        self.assertNotIn("${{ github.event.pull_request.body", text)


if __name__ == "__main__":
    unittest.main()
