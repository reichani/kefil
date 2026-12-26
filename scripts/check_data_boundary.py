# SPDX-License-Identifier: Apache-2.0
"""Look for what docs/DATA-BOUNDARY.md says must never enter this repository.

Usage:
    python scripts/check_data_boundary.py --base SHA --head SHA [--event FILE]
    python scripts/check_data_boundary.py --all            # every tracked file
    python scripts/check_data_boundary.py PATH [PATH ...]   # whole files

With --base and --head it reads only what a pull request adds: the added lines
of the diff, the messages of its commits and, with --event, its title and
description. It looks for secrets (tokens, keys, private keys, passwords in
URLs), personal data (e-mail addresses, Turkish mobile numbers, national ID
numbers, IBANs and card numbers that pass their checksums), internal URLs, and
anything under data/participants/ that is not an aggregate table.

It never prints what it found, only the kind and the place, because the job
log of a public repository is public too. Findings marked "error" fail the
check; "warning" findings only annotate the pull request. A line that contains
"kefil-boundary: allow" followed by a reason is not reported as a problem; it
is listed as a notice so the reviewer still sees it.

Standard library only, like the engine (SECURITY.md).
"""
import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
from typing import Iterable, List, NamedTuple, Optional

ERROR = "error"
WARNING = "warning"

ALLOW_MARKER = re.compile(r"kefil-boundary:\s*allow\b\s*\S")

# Domains reserved for examples (RFC 2606, RFC 6761) and no-reply addresses that
# identify no one. Anything else is treated as someone's address.
ALLOWED_EMAIL_DOMAINS = (
    "example.com", "example.org", "example.net", "example", "test", "invalid", "localhost",
    "users.noreply.github.com", "noreply.github.com", "anthropic.com",
)
ALLOWED_EMAIL_LOCALS_FOR_ANTHROPIC = ("noreply",)

# Git trailers carry the author's own identity (the DCO sign-off asks for it).
TRAILER = re.compile(r"^\s*(signed-off-by|co-authored-by|reviewed-by|acked-by|tested-by|reported-by|helped-by)\s*:",
                     re.IGNORECASE)

# Card numbers published by payment networks for testing; they belong to no one.
TEST_CARD_NUMBERS = {
    "4111111111111111", "4242424242424242", "4012888888881881", "4000056655665556",
    "5555555555554444", "5105105105105100", "5200828282828210", "378282246310005",
    "371449635398431", "6011111111111117", "6011000990139424", "3530111333300000",
}

PLACEHOLDER = re.compile(r"(\$\{|\$\(|<|\{\{|%\(|xxx|\*\*\*|example|changeme|change_me|your[_-]|placeholder|dummy|"
                         r"redacted|secret_here|password|passwd|^pass$|^user$|^token$|\.\.\.)", re.IGNORECASE)

SECRET_PATTERNS = [
    ("private key", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b")),
    ("GitHub token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b")),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA|AGPA|AIDA|AROA)[0-9A-Z]{16}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("Slack token", re.compile(r"\bxox[abposr]-[0-9A-Za-z-]{10,}")),
    ("Slack webhook", re.compile(r"https://hooks\.slack\.com/services/[A-Za-z0-9_/]{20,}")),
    ("Stripe key", re.compile(r"\b(?:sk|rk)_live_[0-9A-Za-z]{20,}\b")),
    ("Anthropic API key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}")),
    ("OpenAI API key", re.compile(r"\bsk-(?:proj|svcacct|admin)-[A-Za-z0-9_\-]{20,}")),
    ("OpenAI API key", re.compile(r"\bsk-[A-Za-z0-9]{48}\b")),
    ("npm token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("PyPI token", re.compile(r"\bpypi-AgEIcHlwaS5vcmc[A-Za-z0-9_\-]{20,}")),
    ("JSON web token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
]

URL_CREDENTIALS = re.compile(r"\b[a-z][a-z0-9+.-]*://([^\s/:@'\"<>]+):([^\s/@'\"<>]+)@[^\s/]+", re.IGNORECASE)
ASSIGNED_SECRET = re.compile(
    r"\b(password|passwd|pwd|secret|client[_-]?secret|api[_-]?key|apikey|access[_-]?token|auth[_-]?token|"
    r"private[_-]?key)\b[\"']?\s*[:=]\s*[\"']([^\"'\s]{8,})[\"']", re.IGNORECASE)

EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])([A-Za-z0-9._%+-]+)@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})\b")
TR_MOBILE = re.compile(r"(?<![\d.])(?:\+90[\s.-]?|0090[\s.-]?|0)?\(?5\d{2}\)?[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}(?![\d.])")
INTL_PHONE = re.compile(r"(?<![\w+])\+(?!90)[1-9]\d{0,2}[\s.-]?\(?\d{1,4}\)?(?:[\s.-]?\d{2,4}){2,4}(?![\d.])")
TCKN = re.compile(r"(?<![\d.,])[1-9]\d{10}(?![\d.,])")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b")
CARD = re.compile(r"(?<![\d.,])[3-6]\d{3}(?:[ -]?\d{4}){2}[ -]?\d{1,7}(?![\d.,])")

URL = re.compile(r"\b(?:https?|ssh|ftp|wss?)://(?:[^\s/@'\"<>]*@)?([^\s/:?#'\"<>)\]]+)", re.IGNORECASE)
PRIVATE_HOST_SUFFIXES = (".internal", ".local", ".lan", ".corp", ".intranet", ".intra", ".home.arpa", ".localdomain")
PRIVATE_IP = re.compile(
    r"(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01])|169\.254)\.\d{1,3}\.\d{1,3}(?![\d.])")
LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0", "[::1]")

PARTICIPANTS_DIR = "data/participants/"
# Columns an aggregate table may have (docs/DATA-BOUNDARY.md, May enter). A new
# column is a change to this list, which the maintainer reviews.
PARTICIPANT_COLUMNS = {
    "channel", "role", "agent", "window_start", "window_end", "window_days", "hold_back_days",
    "closed", "merged", "caught", "escaped", "escaped_strict", "escaped_broad", "authors",
    "pd_defect", "pd_defect_mean", "pd_fail", "pd_fail_mean", "pd_escape", "pd_escape_mean",
    "pd_escape_up95", "pd_escape_strict", "pd_escape_strict_up95", "pd_escape_broad",
    "pd_escape_broad_up95", "el", "rating", "rated", "decision",
}
PARTICIPANT_LABEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._()/+-]{0,39}$")
PARTICIPANT_VALUE = re.compile(r"^(?:-?\d+(?:\.\d+)?(?:e-?\d+)?|\d{4}-\d{2}-\d{2}|true|false|)$", re.IGNORECASE)
PARTICIPANT_FILES = (".csv", ".md")


class Finding(NamedTuple):
    level: str
    kind: str
    where: str            # "path", "commit abc1234", "pull request description" ...
    line: Optional[int]
    allowed: bool = False

    def location(self) -> str:
        return f"{self.where}:{self.line}" if self.line else self.where


# -- checksums ---------------------------------------------------------------

def tckn_valid(digits: str) -> bool:
    if len(digits) != 11 or not digits.isdigit() or digits[0] == "0" or len(set(digits)) == 1:
        return False
    d = [int(c) for c in digits]
    if ((sum(d[0:9:2]) * 7) - sum(d[1:8:2])) % 10 != d[9]:
        return False
    return sum(d[:10]) % 10 == d[10]


def iban_valid(text: str) -> bool:
    s = text.replace(" ", "")
    if not 15 <= len(s) <= 34:
        return False
    if s.startswith("TR") and len(s) != 26:
        return False
    moved = s[4:] + s[:4]
    try:
        number = int("".join(str(int(c, 36)) for c in moved))
    except ValueError:
        return False
    return number % 97 == 1


def luhn_valid(digits: str) -> bool:
    if not 13 <= len(digits) <= 19 or len(set(digits)) == 1:
        return False
    total = 0
    for i, c in enumerate(reversed(digits)):
        n = int(c)
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


# -- one line ----------------------------------------------------------------

def _email_allowed(local: str, domain: str) -> bool:
    domain = domain.lower()
    for allowed in ALLOWED_EMAIL_DOMAINS:
        if domain == allowed or domain.endswith("." + allowed):
            if allowed == "anthropic.com":
                return local.lower() in ALLOWED_EMAIL_LOCALS_FOR_ANTHROPIC
            return True
    # Package and image references such as "pkg@1.2.3" or "node@sha256" are not addresses.
    return False


def _host_level(host: str) -> Optional[str]:
    """ERROR for a host that only resolves inside a network, WARNING for a bare
    single-label host (often a placeholder, sometimes a server name), else None."""
    host = host.lower().rstrip(".")
    if "@" in host:
        host = host.rsplit("@", 1)[1]
    if host in LOOPBACK_HOSTS or "example" in host.split("."):
        return None
    if PRIVATE_IP.fullmatch(host) or host.endswith(PRIVATE_HOST_SUFFIXES):
        return ERROR
    if "." not in host and len(host) >= 3 and host.isascii() and host.replace("-", "").isalnum():
        return WARNING
    return None


def scan_line(text: str) -> List[tuple]:
    """Return (level, kind) for each problem on one line of text."""
    found = []
    for kind, pattern in SECRET_PATTERNS:
        if pattern.search(text):
            found.append((ERROR, kind))
    for m in URL_CREDENTIALS.finditer(text):
        if not PLACEHOLDER.search(m.group(2)) and not PLACEHOLDER.search(m.group(1)):
            found.append((ERROR, "password in a URL"))
    for m in ASSIGNED_SECRET.finditer(text):
        if not PLACEHOLDER.search(m.group(2)):
            found.append((WARNING, f"{m.group(1).lower()} written as a literal value"))
    for m in EMAIL.finditer(text):
        if not _email_allowed(m.group(1), m.group(2)):
            found.append((ERROR, "e-mail address"))
    if TR_MOBILE.search(text):
        found.append((ERROR, "Turkish mobile number"))
    elif INTL_PHONE.search(text):
        found.append((WARNING, "phone number"))
    if any(tckn_valid(m.group(0)) for m in TCKN.finditer(text)):
        found.append((ERROR, "Turkish national ID number"))
    if any(iban_valid(m.group(0)) for m in IBAN.finditer(text)):
        found.append((ERROR, "IBAN"))
    for m in CARD.finditer(text):
        digits = re.sub(r"[ -]", "", m.group(0))
        if luhn_valid(digits) and digits not in TEST_CARD_NUMBERS:
            found.append((ERROR, "payment card number"))
            break
    levels = {_host_level(m.group(1)) for m in URL.finditer(text)}
    if ERROR in levels:
        found.append((ERROR, "internal URL"))
    elif WARNING in levels:
        found.append((WARNING, "URL with a single-label host (may be internal)"))
    else:
        url_free = URL.sub(" ", text)
        if PRIVATE_IP.search(url_free):
            found.append((WARNING, "private IP address"))
    # One report per kind per line is enough to point a reviewer at it.
    seen, unique = set(), []
    for item in found:
        if item not in seen:
            seen.add(item)
            unique.append(item)
    return unique


def scan_lines(lines: Iterable[tuple], where: str, trailers_ok: bool = False) -> List[Finding]:
    """lines: (line_number or None, text)."""
    findings = []
    for number, text in lines:
        if trailers_ok and TRAILER.match(text):
            continue
        problems = scan_line(text)
        if not problems:
            continue
        allowed = bool(ALLOW_MARKER.search(text))
        for level, kind in problems:
            findings.append(Finding(level, kind, where, number, allowed))
    return findings


# -- data/participants -------------------------------------------------------

def check_participant_file(path: str, content: Optional[str]) -> List[Finding]:
    """An aggregate table may enter data/participants/, nothing else."""
    if not path.startswith(PARTICIPANTS_DIR):
        return []
    if not path.lower().endswith(PARTICIPANT_FILES):
        return [Finding(ERROR, "file type not allowed in data/participants (aggregate CSV or README only)", path, None)]
    if not path.lower().endswith(".csv") or content is None:
        return []
    findings = []
    rows = list(csv.reader(io.StringIO(content)))
    if not rows:
        return []
    header = [h.strip() for h in rows[0]]
    unknown = [h for h in header if h.lower() not in PARTICIPANT_COLUMNS]
    if unknown:
        findings.append(Finding(ERROR, "column not in the aggregate-table list (" + ", ".join(unknown) + ")", path, 1))
    for number, row in enumerate(rows[1:], start=2):
        for cell in row:
            cell = cell.strip()
            if PARTICIPANT_VALUE.match(cell):
                continue
            if not PARTICIPANT_LABEL.match(cell) or "://" in cell:
                findings.append(Finding(ERROR, "free text in an aggregate table (labels are at most 40 plain characters)",
                                        path, number))
                break
    return findings


# -- sources -----------------------------------------------------------------

def _git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def added_lines(diff: str) -> dict:
    """Parse `git diff --unified=0` output into {path: [(line, text), ...]}."""
    result, path, line = {}, None, 0
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            target = raw[4:]
            path = None if target == "/dev/null" else target[2:] if target.startswith("b/") else target
            if path is not None:
                result.setdefault(path, [])
            continue
        if raw.startswith("--- ") or raw.startswith("diff --git"):
            continue
        m = HUNK.match(raw)
        if m:
            line = int(m.group(1))
            continue
        if path is None:
            continue
        if raw.startswith("+"):
            result[path].append((line, raw[1:]))
            line += 1
    return result


def scan_pull_request(base: str, head: str, event: Optional[str]) -> List[Finding]:
    findings = []
    diff = _git("diff", "--unified=0", "--no-color", "--no-renames", "--no-ext-diff", f"{base}...{head}")
    for path, lines in added_lines(diff).items():
        findings += scan_lines(lines, path)
        if path.startswith(PARTICIPANTS_DIR):
            try:
                content = _git("show", f"{head}:{path}")
            except subprocess.CalledProcessError:
                content = None
            findings += check_participant_file(path, content)
    log = _git("log", "--format=%h%x00%B%x1e", f"{base}..{head}")
    for entry in log.split("\x1e"):
        entry = entry.strip("\n")
        if not entry:
            continue
        sha, _, message = entry.partition("\x00")
        findings += scan_lines(((None, t) for t in message.splitlines()), f"commit {sha.strip()} message",
                               trailers_ok=True)
    if event:
        with open(event, encoding="utf-8") as f:
            pr = (json.load(f) or {}).get("pull_request") or {}
        findings += scan_lines([(None, pr.get("title") or "")], "pull request title")
        body = pr.get("body") or ""
        findings += scan_lines(((None, t) for t in body.splitlines()), "pull request description")
    return findings


def scan_files(paths: Iterable[str]) -> List[Finding]:
    findings = []
    for path in paths:
        try:
            with open(path, encoding="utf-8") as f:
                content = f.read()
        except (UnicodeDecodeError, IsADirectoryError, FileNotFoundError):
            continue
        rel = path[2:] if path.startswith("./") else path
        findings += scan_lines(enumerate(content.splitlines(), start=1), rel)
        findings += check_participant_file(rel, content)
    return findings


# -- output ------------------------------------------------------------------

def _escape(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def report(findings: List[Finding], out=sys.stdout) -> int:
    problems = [f for f in findings if not f.allowed]
    allowed = [f for f in findings if f.allowed]
    for f in problems:
        props = f"title=Data boundary: {f.kind}"
        if not f.where.startswith(("commit ", "pull request ")):
            props = f"file={f.where}" + (f",line={f.line}" if f.line else "") + "," + props
        print(f"::{f.level} {_escape(props)}::{_escape(f'{f.kind} at {f.location()}. See docs/DATA-BOUNDARY.md.')}",
              file=out)
    for f in allowed:
        print(f"::notice title=Data boundary (allowed)::{_escape(f'{f.kind} at {f.location()} is marked kefil-boundary: allow.')}",
              file=out)
    errors = sum(1 for f in problems if f.level == ERROR)
    warnings = len(problems) - errors
    summary = ["### Data boundary", ""]
    if not findings:
        summary.append("Nothing that docs/DATA-BOUNDARY.md excludes was found in what this pull request adds.")
    for f in problems + allowed:
        tag = "allowed" if f.allowed else f.level
        summary.append(f"- {tag}: {f.kind} at `{f.location()}`")
    summary += ["", "Values are never printed: this log is public."]
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n".join(summary) + "\n")
    print(f"Data boundary: {errors} error(s), {warnings} warning(s), {len(allowed)} allowed.", file=out)
    return 1 if errors else 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--base", help="base commit of the pull request")
    p.add_argument("--head", help="head commit of the pull request")
    p.add_argument("--event", help="GitHub event JSON of a pull_request event (title and description)")
    p.add_argument("--all", action="store_true", help="scan every file tracked by git")
    p.add_argument("--warn-only", action="store_true", help="report errors but exit 0")
    p.add_argument("paths", nargs="*")
    args = p.parse_args(argv)
    if args.base or args.head:
        if not (args.base and args.head):
            p.error("--base and --head go together")
        findings = scan_pull_request(args.base, args.head, args.event)
    elif args.all:
        findings = scan_files(_git("ls-files").splitlines())
    elif args.paths:
        findings = scan_files(args.paths)
    else:
        p.error("give --base and --head, --all, or paths")
    status = report(findings)
    return 0 if args.warn_only else status


if __name__ == "__main__":
    sys.exit(main())
