# SPDX-License-Identifier: Apache-2.0
"""Vulnerability scores of the dependencies a pull request adds, from OSV.dev.

The engine blocks a change that brings in a dependency with a known critical
vulnerability (CRITICAL_CVSS in risk_engine.py). This module finds the
dependencies a pull request adds or moves to another version, asks OSV.dev
which known vulnerabilities affect them, and returns the highest CVSS base
score for each. The rules are specified in docs/COLLECTOR.md ("Dependency
vulnerabilities").

What is sent to OSV.dev: package names, ecosystems and versions of public
packages, never source code, file contents or the repository name. Packages
that do not come from the public registry are not sent (docs/DATA-BOUNDARY.md).

Standard library only.
"""
from __future__ import annotations

import json
import math
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field

OSV_API = "https://api.osv.dev"
BATCH = 1000                  # queries per querybatch request
MAX_VULNS = 200               # vulnerability records fetched per pull request
NPM_REGISTRY = "https://registry.npmjs.org/"

# Severity labels some databases give instead of a CVSS v3 vector. Each maps to
# the lowest score of its CVSS v3 band, so a label never makes a vulnerability
# look worse than its band (CRITICAL is 9.0-10.0, HIGH 7.0-8.9, ...).
LABEL_SCORE = {"CRITICAL": 9.0, "HIGH": 7.0, "MODERATE": 4.0, "MEDIUM": 4.0, "LOW": 0.1}


# ---------------------------------------------------------------------------
# Manifests: which public packages, at which exact versions
# ---------------------------------------------------------------------------

Package = tuple  # (ecosystem, name, version)


def _norm_pypi(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_package_lock(text: str) -> set[Package]:
    """npm package-lock.json, lockfile versions 1 to 3. Only packages resolved from
    the public npm registry (or with no resolved URL) are kept."""
    data = json.loads(text)
    out: set[Package] = set()

    def public(entry: dict) -> bool:
        resolved = entry.get("resolved")
        return not entry.get("link") and (not resolved or resolved.startswith(NPM_REGISTRY))

    if isinstance(data.get("packages"), dict):
        for key, entry in data["packages"].items():
            if not key or "node_modules/" not in key or not isinstance(entry, dict):
                continue
            name = key.rsplit("node_modules/", 1)[1]
            if entry.get("version") and public(entry):
                out.add(("npm", name, entry["version"]))
        return out

    def walk(deps: dict):
        for name, entry in (deps or {}).items():
            if isinstance(entry, dict):
                if entry.get("version") and public(entry) and not entry["version"].startswith(("file:", "git")):
                    out.add(("npm", name, entry["version"]))
                walk(entry.get("dependencies"))
    walk(data.get("dependencies"))
    return out


_EXACT = re.compile(r"^=?v?(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)$")


def parse_package_json(text: str) -> tuple[set[Package], int]:
    """npm package.json: dependencies pinned to an exact version. Ranges (^1.2.0,
    ~1.2, *) name no single version; they are counted and left to the lock file."""
    data = json.loads(text)
    out: set[Package] = set()
    ranges = 0
    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        for name, spec in (data.get(section) or {}).items():
            m = _EXACT.match(str(spec).strip())
            if m:
                out.add(("npm", name, m.group(1)))
            else:
                ranges += 1
    return out, ranges


_REQ = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]*\])?\s*==\s*([^\s;,#]+)\s*(?:;.*)?$")


def parse_requirements(text: str) -> tuple[set[Package], int]:
    """pip requirements file: `name==version` lines. Lines with another operator,
    a URL or a local path name no single public version; they are counted."""
    out: set[Package] = set()
    other = 0
    for raw in text.splitlines():
        line = raw.split(" #", 1)[0].strip()
        if not line or line.startswith(("#", "-")):
            continue
        m = _REQ.match(line)
        if m and "*" not in m.group(2):
            out.add(("PyPI", _norm_pypi(m.group(1)), m.group(2)))
        else:
            other += 1
    return out, other


def manifest_kind(path: str) -> str | None:
    base = path.replace("\\", "/").rsplit("/", 1)[-1].lower()
    if base == "package-lock.json":
        return "package-lock"
    if base == "package.json":
        return "package-json"
    if re.fullmatch(r"requirements[\w.-]*\.txt", base):
        return "requirements"
    return None


def parse_manifest(kind: str, text: str | None) -> tuple[set[Package], int]:
    if not text:
        return set(), 0
    try:
        if kind == "package-lock":
            return parse_package_lock(text), 0
        if kind == "package-json":
            return parse_package_json(text)
        return parse_requirements(text)
    except (ValueError, AttributeError, TypeError):
        raise ManifestError(f"could not read a {kind} file") from None


class ManifestError(ValueError):
    pass


# ---------------------------------------------------------------------------
# CVSS v3 base score (FIRST CVSS v3.1 specification, section 7)
# ---------------------------------------------------------------------------

_W = {
    "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2},
    "AC": {"L": 0.77, "H": 0.44},
    "UI": {"N": 0.85, "R": 0.62},
    "CIA": {"H": 0.56, "L": 0.22, "N": 0.0},
}


def _roundup(x: float) -> float:
    i = round(x * 100000)
    return i / 100000.0 if i % 10000 == 0 else (math.floor(i / 10000) + 1) / 10.0


def cvss3_base_score(vector: str) -> float | None:
    """Base score of a CVSS:3.0 or CVSS:3.1 vector, or None if it is not one."""
    if not re.match(r"^CVSS:3\.[01]/", vector or ""):
        return None
    m = dict(part.split(":", 1) for part in vector.split("/")[1:] if ":" in part)
    try:
        scope_changed = m["S"] == "C"
        pr = {"N": 0.85, "L": 0.68 if scope_changed else 0.62, "H": 0.5 if scope_changed else 0.27}[m["PR"]]
        c, i, a = (_W["CIA"][m[k]] for k in ("C", "I", "A"))
        iss = 1 - (1 - c) * (1 - i) * (1 - a)
        impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15 if scope_changed else 6.42 * iss
        exploit = 8.22 * _W["AV"][m["AV"]] * _W["AC"][m["AC"]] * pr * _W["UI"][m["UI"]]
    except KeyError:
        return None
    if impact <= 0:
        return 0.0
    return _roundup(min((1.08 if scope_changed else 1.0) * (impact + exploit), 10.0))


def vuln_score(record: dict) -> float | None:
    """Highest CVSS v3 base score in an OSV record; otherwise the lower bound of a
    severity label (GitHub advisories: database_specific.severity); otherwise None."""
    scores = []
    for sev in list(record.get("severity") or []) + [s for a in record.get("affected") or []
                                                    for s in a.get("severity") or []]:
        if str(sev.get("type", "")).startswith("CVSS_V3"):
            s = cvss3_base_score(str(sev.get("score", "")))
            if s is not None:
                scores.append(s)
    if scores:
        return max(scores)
    label = str((record.get("database_specific") or {}).get("severity", "")).upper()
    return LABEL_SCORE.get(label)


# ---------------------------------------------------------------------------
# OSV.dev client
# ---------------------------------------------------------------------------

class OSVError(RuntimeError):
    pass


class OSV:
    def __init__(self, api: str | None = None, opener=None):
        self.api = (api or os.environ.get("KEFIL_OSV_API") or OSV_API).rstrip("/")
        self._open = opener or urllib.request.urlopen

    def _call(self, method: str, path: str, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(f"{self.api}{path}", data=data, method=method)
        req.add_header("User-Agent", "kefil-collector")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with self._open(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8") or "null")
        except urllib.error.HTTPError as e:
            raise OSVError(f"OSV.dev returned {e.code} for {path}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            raise OSVError(f"could not reach {self.api}: {getattr(e, 'reason', e)}") from None

    def vulnerability_ids(self, packages: list[Package]) -> dict[Package, list[str]]:
        out: dict[Package, list[str]] = {}
        for start in range(0, len(packages), BATCH):
            chunk = packages[start:start + BATCH]
            queries = [{"package": {"ecosystem": e, "name": n}, "version": v} for e, n, v in chunk]
            pending = list(range(len(chunk)))
            tokens: dict[int, str] = {}
            while pending:
                body = {"queries": [dict(queries[i], **({"page_token": tokens[i]} if i in tokens else {}))
                                    for i in pending]}
                results = (self._call("POST", "/v1/querybatch", body) or {}).get("results") or []
                nxt = []
                for i, res in zip(pending, results):
                    out.setdefault(chunk[i], []).extend(v["id"] for v in res.get("vulns") or [])
                    if res.get("next_page_token"):
                        tokens[i] = res["next_page_token"]
                        nxt.append(i)
                pending = nxt
        return out

    def record(self, vuln_id: str) -> dict:
        if not re.fullmatch(r"[A-Za-z0-9._:-]+", vuln_id):
            raise OSVError(f"unexpected vulnerability id {vuln_id!r}")
        return self._call("GET", f"/v1/vulns/{vuln_id}") or {}


# ---------------------------------------------------------------------------
# What a pull request adds
# ---------------------------------------------------------------------------

@dataclass
class DependencyReport:
    checked: int = 0                                   # new or changed public package versions
    vulnerable: list[tuple[Package, float | None, list[str]]] = field(default_factory=list)
    not_checked: int = 0                               # ranges, URLs, unreadable manifests
    unscored: int = 0                                  # vulnerabilities with no usable severity
    error: str | None = None                           # OSV.dev could not be read

    @property
    def cvss(self) -> list[float]:
        """Highest score per vulnerable package: PullRequestChange.new_dependency_cvss."""
        return [s for _, s, _ in self.vulnerable if s is not None]


def new_packages(files: list[dict], read_file) -> tuple[set[Package], int]:
    """Packages at head that are not at base with the same version.

    `files` is the pull request's file list (GitHub API); `read_file(path, side)`
    returns a file's text at "base" or "head", or None if it does not exist."""
    added: set[Package] = set()
    not_checked = 0
    for f in files:
        path = f["filename"]
        kind = manifest_kind(path)
        if kind is None or f.get("status") == "removed":
            continue
        try:
            head, unpinned = parse_manifest(kind, read_file(path, "head"))
            base, _ = parse_manifest(kind, read_file(f.get("previous_filename") or path, "base")
                                     if f.get("status") != "added" else None)
        except ManifestError:
            not_checked += 1
            continue
        added |= head - base
        not_checked += unpinned
    return added, not_checked


def check(files: list[dict], read_file, osv: OSV) -> DependencyReport:
    report = DependencyReport()
    packages, report.not_checked = new_packages(files, read_file)
    report.checked = len(packages)
    if not packages:
        return report
    try:
        ids = osv.vulnerability_ids(sorted(packages))
        cache: dict[str, float | None] = {}
        for pkg in sorted(packages):
            vids = ids.get(pkg) or []
            if not vids:
                continue
            scores = []
            for vid in vids:
                if vid not in cache:
                    if len(cache) >= MAX_VULNS:
                        raise OSVError(f"more than {MAX_VULNS} known vulnerabilities in new dependencies")
                    cache[vid] = vuln_score(osv.record(vid))
                scores.append(cache[vid])
            known = [s for s in scores if s is not None]
            report.unscored += len(scores) - len(known)
            report.vulnerable.append((pkg, max(known) if known else None, vids))
    except OSVError as e:
        report.error = str(e)
    return report
