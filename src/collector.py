# SPDX-License-Identifier: Apache-2.0
"""Kefil collector: turns a repository's pull-request history into channel counts.

The risk engine (risk_engine.py) needs, for each agent channel, three counts in a
lookback window: closed, caught and escaped. This module computes them from pull
requests, read either from the GitHub REST API or from a JSON file. The counting
rules are specified in docs/COLLECTOR.md; if this module and that document
disagree, this module has a bug.

Only counts leave this module. Pull-request titles, bodies and diffs are read to
attribute and link work, and are never written anywhere (docs/DATA-BOUNDARY.md).

Standard library only.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from risk_engine import ChannelHistory, DataQuality
from trailers import HUMAN_VALUES

DEFAULT_AGENT_KEYS = ("Agent", "Ajan")   # same defaults as src/trailers.py
DEFAULT_CAUSE_KEYS = ("Cause", "Neden")
AGENT_LABEL_PREFIX = "agent:"
DEFAULT_DAYS = 90
DEFAULT_HOLD_BACK = 7
API = "https://api.github.com"
MAX_PAGES = 100                # 100 pages x 100 pull requests = 10,000 closed PRs
REVERT_RE = re.compile(r"\breverts\s+(?:([\w.-]+/[\w.-]+))?#(\d+)", re.I)
REVERT_COMMIT_RE = re.compile(r"^[ \t]*This reverts commit [0-9a-f]{7,40}\b", re.M | re.I)
REF_RE = re.compile(r"(?:\b([\w.-]+/[\w.-]+))?#(\d+)\b")
FENCE_RE = re.compile(r"^[ \t]*(```|~~~).*?^[ \t]*\1[ \t]*$", re.M | re.S)
NAME_MAX = 64
# How a pull request says that it closed for another reason than a defect, or that
# it replaces an earlier one (docs/COLLECTOR.md, Shown beside the counts).
DUPLICATE_KEYS = r"duplicate of\b|kopyası[ \t]*:"
SUPERSEDED_KEYS = r"(?:superseded|replaced) by\b|yerine geçen[ \t]*:"
SUPERSEDES_KEYS = r"(?:supersedes|replaces)\b|yerini aldığı[ \t]*:"
CLOSE_LABELS = {"duplicate": "duplicate", "kopya": "duplicate", "superseded": "superseded"}


# ---------------------------------------------------------------------------
# Parsing: who wrote a pull request, and which earlier pull requests it fixes
# ---------------------------------------------------------------------------

def _key_pattern(keys) -> str:
    return "|".join(re.escape(k) for k in keys)


def _without_code_blocks(body: str) -> str:
    """Fenced code blocks hold examples, not declarations; they are ignored."""
    return FENCE_RE.sub("", body)


def is_placeholder(value: str) -> bool:
    """An unfilled template value such as `<name>` or `<#number>`: not a declaration."""
    value = value.strip().strip("`*_ \t").strip()
    return len(value) > 1 and value.startswith("<") and value.endswith(">")


def clean_name(raw: str) -> str | None:
    """Channel name as Kefil uses and prints it: lower case, letters, digits and
    `. _ / -` only, at most 64 characters. Anything else becomes `-`, so a name
    can never close a code span, mention a person or team, or break an output
    line. An unfilled template placeholder such as `<name>` is no name."""
    name = raw.strip().strip("`*_ \t").strip()
    if not name or is_placeholder(name):
        return None
    name = re.sub(r"[^a-z0-9._/-]+", "-", name.lower()).strip("-./_")
    name = name[:NAME_MAX].rstrip("-./_")
    return name or None


def parse_author(body: str | None, labels=(), agent_keys=DEFAULT_AGENT_KEYS) -> tuple[str | None, bool]:
    """(agent channel, declared human) of a pull request.

    The first `Agent: <name>` line of its body outside code blocks, otherwise a
    label `agent:<name>`. `Agent: none` (or human, yok, insan; src/trailers.py)
    declares that a person made the change: no channel, but attributed."""
    if body:
        m = re.search(rf"^[ \t>*_-]*(?:{_key_pattern(agent_keys)})[*_]*[ \t]*:[*_]*[ \t]*([^\n\r]+?)[ \t*_]*$",
                      _without_code_blocks(body), flags=re.I | re.M)
        if m:
            value = m.group(1).strip().strip("`*_ \t").strip()
            if value.lower() in HUMAN_VALUES:
                return None, True
            name = clean_name(value)
            if name:
                return name, False
    for label in labels:
        if label.lower().startswith(AGENT_LABEL_PREFIX):
            name = clean_name(label[len(AGENT_LABEL_PREFIX):])
            if name:
                return name, False
    return None, False


def parse_agent(body: str | None, labels=(), agent_keys=DEFAULT_AGENT_KEYS) -> str | None:
    """Agent channel of a pull request, or None. See parse_author and clean_name."""
    return parse_author(body, labels, agent_keys)[0]


def is_fix(title: str | None, body: str | None, cause_keys=DEFAULT_CAUSE_KEYS) -> bool:
    """A fix or revert, linked or not: any cause line (also `Cause: unknown`),
    GitHub's revert lines, or a title starting 'Revert "' (src/trailers.py). A
    cause line left as an unfilled template placeholder, such as
    `Cause: <#number>`, is not a fix."""
    if (title or "").startswith('Revert "'):
        return True
    body = _without_code_blocks(body or "")
    for m in re.finditer(rf"^[ \t>*_-]*(?:{_key_pattern(cause_keys)})[*_]*[ \t]*:[*_]*[ \t]*([^\n\r]*)$", body,
                         flags=re.I | re.M):
        if not is_placeholder(m.group(1)):
            return True
    return bool(REVERT_RE.search(body) or REVERT_COMMIT_RE.search(body))


def parse_causes(body: str | None, cause_keys=DEFAULT_CAUSE_KEYS, repo: str | None = None) -> set[int]:
    """Pull-request numbers this one fixes: every `#NNN` on a `Cause:` line, plus
    the `Reverts owner/repo#NNN` line GitHub writes into revert pull requests.
    A reference qualified with another repository (`other/repo#12`) is not a
    cause in this one; with `repo` unknown, only unqualified references count."""
    if not body:
        return set()
    body = _without_code_blocks(body)

    def local(qualifier: str | None) -> bool:
        return not qualifier or (repo is not None and qualifier.lower() == repo.lower())

    found: set[int] = set()
    for m in re.finditer(rf"^[ \t>*_-]*(?:{_key_pattern(cause_keys)})[*_]*[ \t]*:([^\n\r]*)$",
                         body, flags=re.I | re.M):
        found.update(int(n) for q, n in REF_RE.findall(m.group(1)) if local(q))
    found.update(int(n) for q, n in REVERT_RE.findall(body) if local(q))
    return found


def _line_refs(body: str, keys: str, repo: str | None) -> set[int]:
    """Pull requests of this repository named right after `keys` at the start of a line."""
    found: set[int] = set()
    for m in re.finditer(rf"^[ \t>*_-]*(?:{keys})[*_:]*[ \t]*((?:[\w.-]+/[\w.-]+)?#\d+)",
                         _without_code_blocks(body), flags=re.I | re.M):
        qualifier, number = REF_RE.search(m.group(1)).groups()
        if not qualifier or (repo is not None and qualifier.lower() == repo.lower()):
            found.add(int(number))
    return found


def close_reason(p: dict, replaced: set[int], repo: str | None = None) -> str | None:
    """"duplicate", "superseded" or None (no reason recorded) for a pull request
    closed without merging: its own label or line, or a merged pull request that
    says it replaces this one. Declared, not verified."""
    declared = {CLOSE_LABELS.get(re.split(r"[:/]", l)[-1].strip().lower()) for l in p["labels"]}
    if "duplicate" in declared or _line_refs(p["body"], DUPLICATE_KEYS, repo) - {p["number"]}:
        return "duplicate"
    if ("superseded" in declared or p["number"] in replaced
            or _line_refs(p["body"], SUPERSEDED_KEYS, repo) - {p["number"]}):
        return "superseded"
    return None


def reached_default(p: dict, merged_from: dict[str, list[dict]]) -> bool | None:
    """Whether a merged pull request reached the default branch: directly, or because
    the branch it was merged into was itself merged later, over any number of steps.
    None if its target branch is not in the data. `merged_from` lists the merged
    pull requests by head branch."""
    if not p["base"] or not p["default"]:
        return None
    todo, seen = [p], {p["number"]}
    while todo:
        q = todo.pop()
        if q["base"] == q["default"]:
            return True
        for later in merged_from.get(q["base"], ()):
            if later["number"] not in seen and later["merged_at"] >= q["merged_at"]:
                seen.add(later["number"])
                todo.append(later)
    return False


# ---------------------------------------------------------------------------
# Counting
# ---------------------------------------------------------------------------

def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    # Python 3.10's fromisoformat does not accept a trailing "Z".
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


@dataclass(frozen=True)
class Window:
    start: datetime          # inclusive
    end: datetime            # exclusive

    @classmethod
    def lookback(cls, days: int = DEFAULT_DAYS, hold_back: int = DEFAULT_HOLD_BACK,
                 now: datetime | None = None) -> "Window":
        if days <= 0 or hold_back < 0 or hold_back >= days:
            raise ValueError("need days > 0 and 0 <= hold-back < days")
        now = now or datetime.now(timezone.utc)
        return cls(now - timedelta(days=days), now - timedelta(days=hold_back))

    def contains(self, t: datetime | None) -> bool:
        return t is not None and self.start <= t < self.end


@dataclass
class ChannelCounts:
    closed: int = 0
    caught: int = 0
    escaped: int = 0
    escaped_numbers: list[int] = field(default_factory=list)
    # Shown beside the counts, never an input to the engine (docs/COLLECTOR.md).
    caught_duplicate: int = 0         # part of caught
    caught_superseded: int = 0        # part of caught
    merged_target_unknown: int = 0    # part of merged: the data does not name the target branch
    off_default_numbers: list[int] = field(default_factory=list)  # merged, not seen on the default branch

    def history(self) -> ChannelHistory:
        return ChannelHistory(self.closed, self.caught, self.escaped)


@dataclass
class Collection:
    window: Window
    channels: dict[str, ChannelCounts]
    unattributed_closed: int          # closed in the window with no agent line or label
    unmerged_fixes_ignored: int       # read pull requests closed without merging that name a cause
    quality: DataQuality | None = None  # data sufficiency inputs (RISK-ENGINE.md, Data sufficiency)
    # Observed closures, including the hold-back, for advisory progress only.
    observations: dict[str, list[tuple[datetime, bool, bool]]] = field(default_factory=dict)


def _norm(pr: dict) -> dict:
    labels = [l["name"] if isinstance(l, dict) else str(l) for l in pr.get("labels") or []]
    user = pr.get("user") or {}
    head, base = pr.get("head") or {}, pr.get("base") or {}
    base_repo = base.get("repo") or {}
    return {
        "number": int(pr["number"]),
        "title": pr.get("title") or "",
        "body": pr.get("body") or "",
        "bot": user.get("type") == "Bot",
        "login": user.get("login") if user.get("type") == "Bot" else None,
        "branch": head.get("ref") or "",
        "base": base.get("ref"),
        "default": base_repo.get("default_branch"),
        # A fork's branch can carry the same name as one in this repository.
        "same_repo": (head.get("repo") or {}).get("full_name") == base_repo.get("full_name"),
        "labels": labels,
        "closed_at": parse_time(pr.get("closed_at")),
        "merged_at": parse_time(pr.get("merged_at")),
    }


def count_channels(prs, window: Window, agent_keys=DEFAULT_AGENT_KEYS,
                   cause_keys=DEFAULT_CAUSE_KEYS, repo: str | None = None, agent_map=None) -> Collection:
    """Channel counts for closed pull requests in `window` (docs/COLLECTOR.md).

    `prs` is any iterable of GitHub pull-request objects (REST API shape). Fix
    pull requests are looked for in all of `prs`, including those closed after
    the window, because escapes surface after the work they belong to.
    `agent_map` (agent_map.AgentMap) ties pull requests without an agent line or
    label to an agent by bot account or branch prefix, and counts a name listed
    under its aliases as the agent it points to (docs/AGENT-MAP.md).
    """
    # A pull request can appear twice when the listing shifts between pages;
    # each number is counted once.
    by_number = {}
    for p in map(_norm, prs):
        by_number.setdefault(p["number"], p)
    items = list(by_number.values())

    # Merged pull requests that a later merged fix or revert points to.
    escaped_numbers: set[int] = set()
    unmerged_fixes = 0
    for p in items:
        causes = parse_causes(p["body"], cause_keys, repo) - {p["number"]}
        if not causes:
            continue
        if p["merged_at"] is None:
            unmerged_fixes += 1
            continue
        for n in causes:
            target = by_number.get(n)
            if target and target["merged_at"] is not None and target["merged_at"] <= p["merged_at"]:
                escaped_numbers.add(n)

    # Data sufficiency: fixes and reverts merged in the window, and how many name
    # what they fix (RISK-ENGINE.md, Data sufficiency).
    fixes_total = fixes_linked = 0
    for p in items:
        if window.contains(p["merged_at"]) and is_fix(p["title"], p["body"], cause_keys):
            fixes_total += 1
            if parse_causes(p["body"], cause_keys, repo) - {p["number"]}:
                fixes_linked += 1

    # Shown beside the counts only (close_reason, reached_default).
    merged = [p for p in items if p["merged_at"] is not None]
    replaced = {n for p in merged for n in _line_refs(p["body"], SUPERSEDES_KEYS, repo) - {p["number"]}}
    merged_from: dict[str, list[dict]] = {}
    for p in merged:
        if p["same_repo"] and p["branch"]:
            merged_from.setdefault(p["branch"], []).append(p)

    channels: dict[str, ChannelCounts] = {}
    observations: dict[str, list[tuple[datetime, bool, bool]]] = {}
    unattributed = units_total = 0
    for p in sorted(items, key=lambda x: x["number"]):
        closed_at = p["closed_at"]
        if closed_at is None or closed_at < window.start:
            continue
        mature = window.contains(closed_at)
        units_total += int(mature)
        agent, human = parse_author(p["body"], p["labels"], agent_keys)
        if agent is None and not human and agent_map is not None:
            agent, how = agent_map.resolve(p["branch"], p["login"])
            human = how == "not-agent"
        if agent is not None and agent_map is not None:
            agent = agent_map.canonical(agent)
        if agent is None:
            # A bot account, `Agent: none` or a mapped non-agent source is attributed
            # but has no channel name.
            if mature and not (human or p["bot"]):
                unattributed += 1
            continue
        caught = p["merged_at"] is None
        escaped = not caught and p["number"] in escaped_numbers
        observations.setdefault(agent, []).append((closed_at, caught, escaped))
        if not mature:
            continue
        c = channels.setdefault(agent, ChannelCounts())
        c.closed += 1
        if p["merged_at"] is None:
            c.caught += 1
        elif p["number"] in escaped_numbers:
            c.escaped += 1
            c.escaped_numbers.append(p["number"])
        if caught:
            reason = close_reason(p, replaced, repo)
            c.caught_duplicate += reason == "duplicate"
            c.caught_superseded += reason == "superseded"
        else:
            reached = reached_default(p, merged_from)
            c.merged_target_unknown += reached is None
            if reached is False:
                c.off_default_numbers.append(p["number"])
    quality = DataQuality(
        window_days=(window.end - window.start).days,
        units_total=units_total, units_attributed=units_total - unattributed,
        fixes_total=fixes_total, fixes_linked=fixes_linked)
    return Collection(window, dict(sorted(channels.items())), unattributed, unmerged_fixes, quality, observations)


# ---------------------------------------------------------------------------
# GitHub REST API (read, and one comment write)
# ---------------------------------------------------------------------------

class CollectorError(RuntimeError):
    """A problem the user can fix; the message says how."""


class APIError(CollectorError):
    """GitHub could not be read or written (network, rate limit, permissions, size)."""


class GitHub:
    def __init__(self, repo: str, token: str | None = None, api: str | None = None, opener=None):
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo or ""):
            raise CollectorError(f"--repo must look like owner/name, got {repo!r}")
        self.repo = repo
        self.token = token if token is not None else (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"))
        # GITHUB_API_URL is set by GitHub Actions, also on GitHub Enterprise Server.
        self.api = (api or os.environ.get("GITHUB_API_URL") or API).rstrip("/")
        self._open = opener or urllib.request.urlopen

    def _request(self, method: str, path: str, params=None, payload=None, raw=False):
        url = f"{self.api}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Accept", "application/vnd.github.raw+json" if raw else "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        req.add_header("User-Agent", "kefil-collector")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with self._open(req, timeout=30) as resp:
                body = resp.read().decode("utf-8")
                if raw:
                    return body
                return json.loads(body) if body else None
        except urllib.error.HTTPError as e:
            raise APIError(self._explain(e.code, method, path)) from None
        except urllib.error.URLError as e:
            raise APIError(f"could not reach {self.api}: {e.reason}") from None

    def _explain(self, code: int, method: str, path: str) -> str:
        if code == 401:
            return "GitHub rejected the token (401). Check GITHUB_TOKEN."
        if code == 404:
            hint = "" if self.token else " For a private repository, set GITHUB_TOKEN."
            return f"{self.repo} or {path} was not found (404).{hint}"
        if code == 403 and method != "GET":
            return ("GitHub refused to write the comment (403). The workflow needs "
                    "`permissions: pull-requests: write`; pull requests from forks get a "
                    "read-only token, so Kefil writes the result to the job summary instead.")
        if code in (403, 429):
            hint = " Set GITHUB_TOKEN to raise the limit." if not self.token else ""
            return f"GitHub refused the request ({code}), usually a rate limit.{hint}"
        return f"GitHub returned {code} for {method} {path}."

    def closed_pulls_since(self, since: datetime) -> list[dict]:
        """Closed pull requests updated at or after `since`, newest update first.
        Every pull request closed after `since` was also updated after it."""
        out: list[dict] = []
        for page in range(1, MAX_PAGES + 1):
            batch = self._request("GET", f"/repos/{self.repo}/pulls", {
                "state": "closed", "sort": "updated", "direction": "desc",
                "per_page": 100, "page": page})
            if not batch:
                return out
            for pr in batch:
                updated = parse_time(pr.get("updated_at"))
                if updated is not None and updated < since:
                    return out
                out.append(pr)
            if len(batch) < 100:
                return out
        raise APIError(f"more than {MAX_PAGES * 100} closed pull requests since "
                       f"{since.date()}; use a shorter --days window")

    def pull(self, number: int) -> dict:
        return self._request("GET", f"/repos/{self.repo}/pulls/{int(number)}")

    def pull_files(self, number: int) -> list[dict]:
        files: list[dict] = []
        for page in range(1, 31):          # GitHub lists at most 3,000 files
            batch = self._request("GET", f"/repos/{self.repo}/pulls/{int(number)}/files",
                                  {"per_page": 100, "page": page})
            if not batch:
                break
            files.extend(batch)
            if len(batch) < 100:
                break
        return files

    def file_text(self, path: str, ref: str) -> str | None:
        """A file's text at a commit, or None if it does not exist there."""
        try:
            return self._request("GET", f"/repos/{self.repo}/contents/{urllib.parse.quote(path)}",
                                 {"ref": ref}, raw=True)
        except APIError as e:
            if "(404)" in str(e):
                return None
            raise

    def repo_file(self, path: str) -> str | None:
        """A file's text on the default branch, or None if it does not exist."""
        try:
            return self._request("GET", f"/repos/{self.repo}/contents/{urllib.parse.quote(path)}", raw=True)
        except APIError as e:
            if "(404)" in str(e):
                return None
            raise

    def upsert_issue(self, title: str, body: str, marker: str) -> str:
        """Edit the open issue that carries `marker`, or create one. Returns its URL."""
        for page in range(1, 6):
            batch = self._request("GET", f"/repos/{self.repo}/issues",
                                  {"state": "open", "per_page": 100, "page": page})
            if not batch:
                break
            for i in batch:
                if "pull_request" not in i and marker in (i.get("body") or ""):
                    done = self._request("PATCH", f"/repos/{self.repo}/issues/{int(i['number'])}",
                                         payload={"title": title, "body": body})
                    return (done or {}).get("html_url", f"#{i['number']}")
            if len(batch) < 100:
                break
        done = self._request("POST", f"/repos/{self.repo}/issues", payload={"title": title, "body": body})
        return (done or {}).get("html_url", "")

    def upsert_comment(self, number: int, body: str, marker: str) -> str:
        """Edit Kefil's earlier comment on the pull request, or create one."""
        for page in range(1, 31):
            batch = self._request("GET", f"/repos/{self.repo}/issues/{int(number)}/comments",
                                  {"per_page": 100, "page": page})
            if not batch:
                break
            for c in batch:
                if marker in (c.get("body") or ""):
                    self._request("PATCH", f"/repos/{self.repo}/issues/comments/{int(c['id'])}",
                                  payload={"body": body})
                    return "updated"
            if len(batch) < 100:
                break
        self._request("POST", f"/repos/{self.repo}/issues/{int(number)}/comments", payload={"body": body})
        return "created"


def change_from_files(files: list[dict]):
    """Changed paths and lines changed, from the API's file list.

    A renamed file counts once. When its old path is in a more severe class than
    its new one (a key file moved out of `.github/workflows/`, say), the old path
    is used instead, so a rename cannot lower the severity of a change."""
    from risk_engine import PullRequestChange, path_class
    paths: list[str] = []
    lines = 0
    for f in files:
        new, old = f["filename"], f.get("previous_filename")
        if old and path_class([old])[1] > path_class([new])[1]:
            paths.append(old)
        else:
            paths.append(new)
        lines += int(f.get("additions", 0)) + int(f.get("deletions", 0))
    return PullRequestChange(files=paths, lines_changed=lines)
