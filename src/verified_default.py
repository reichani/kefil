# SPDX-License-Identifier: Apache-2.0
"""Verified default: an evidence-based outcome for a merged pull request.

Kefil's escape count today rests on one declared signal: a later merged pull
request names the earlier one in a `Cause:` / `Neden:` line or GitHub's revert
line (docs/COLLECTOR.md). This module defines a stricter outcome, built like a
credit-risk default definition: an observation window after merge, objective
triggers, rules that need two independent pieces of evidence, explicit classes
for unclear cases, and point-in-time evaluation with no look-ahead.

The definition is specified in docs/VERIFIED-DEFAULT.md. If this module and that
document disagree, this module has a bug.

Nothing here changes the risk engine or the collector. The module is used by
scripts/verified_default_backtest.py, which writes only aggregate counts.

Standard library only.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from collector import (DEFAULT_CAUSE_KEYS, REF_RE, REVERT_RE, _key_pattern,
                       _without_code_blocks, parse_causes)
from risk_engine import jeffreys

DEFAULT_WINDOW_DAYS = 30        # observation window after merge (CAPTURE-QUALITY.md maturity)
DOMINANT_SHARE = 0.5            # share of a fix's traced lines a target must hold for undeclared line evidence
DEFAULT_DEFECT_LABELS = r"^(bug|defect|incident|regression|hata|kusur|s-?[0-9])$"
NAMED_FIX_RE = re.compile(r"^\s*(fix|hotfix|bugfix|düzelt|duzelt)\b|^\s*\w+\(?[\w-]*\)?!?:\s*(fix|düzelt)|"
                          r"^\s*(fix|hotfix|bugfix)(\([^)]*\))?!?:", re.I)
NAMED_FIX_BRANCH_RE = re.compile(r"^(fix|hotfix|bugfix)[/-]", re.I)
REVERT_SHA_RE = re.compile(r"^[ \t]*This reverts commit ([0-9a-f]{7,40})\b", re.M | re.I)

# Outcome classes, most to least severe.
VERIFIED, PROBABLE, AMBIGUOUS, LATE, CLEAN, CENSORED = (
    "verified", "probable", "ambiguous", "late", "clean", "censored")
_RANK = {VERIFIED: 3, PROBABLE: 2, AMBIGUOUS: 1}


# ---------------------------------------------------------------------------
# Signals read from one corrective pull request
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FixSignals:
    """What a merged pull request says about itself and about earlier ones."""
    declared: frozenset[int]          # numbers on a Cause / Neden line
    cause_line: bool                  # any cause line, also `Cause: unknown`
    reverts_pr: frozenset[int]        # "Reverts owner/repo#N"
    reverts_sha: tuple[str, ...]      # "This reverts commit <sha>"
    revert_title: bool                # title starts 'Revert "'
    named_fix: bool                   # fix / hotfix in the title or branch prefix
    defect_issue: bool                # references an issue labelled as a defect

    @property
    def is_revert(self) -> bool:
        return bool(self.reverts_pr or self.reverts_sha or self.revert_title)

    @property
    def corrective(self) -> bool:
        """Says, by itself, that it corrects something (strong fix-kind evidence)."""
        return self.cause_line or self.defect_issue or self.is_revert


def read_signals(pr: dict, defect_issues=frozenset(), repo: str | None = None,
                 cause_keys=DEFAULT_CAUSE_KEYS) -> FixSignals:
    title, body, branch = pr.get("title") or "", pr.get("body") or "", pr.get("branch") or ""
    plain = _without_code_blocks(body)

    def local(q: str | None) -> bool:
        return not q or (repo is not None and q.lower() == repo.lower())

    declared: set[int] = set()
    cause_line = False
    for m in re.finditer(rf"^[ \t>*_-]*(?:{_key_pattern(cause_keys)})[*_]*[ \t]*:([^\n\r]*)$",
                         plain, flags=re.I | re.M):
        value = m.group(1).strip().strip("`*_ \t").strip()
        if len(value) > 1 and value.startswith("<") and value.endswith(">"):
            continue                    # unfilled template placeholder
        cause_line = True
        declared.update(int(n) for q, n in REF_RE.findall(m.group(1)) if local(q))
    reverts_pr = {int(n) for q, n in REVERT_RE.findall(plain) if local(q)}
    refs = {int(n) for q, n in REF_RE.findall(plain) if local(q)}
    number = int(pr["number"])
    return FixSignals(
        declared=frozenset(declared - {number}),
        cause_line=cause_line,
        reverts_pr=frozenset(reverts_pr - {number}),
        reverts_sha=tuple(REVERT_SHA_RE.findall(plain)),
        revert_title=title.startswith('Revert "'),
        named_fix=bool(NAMED_FIX_RE.search(title) or NAMED_FIX_BRANCH_RE.search(branch)),
        defect_issue=bool(refs & set(defect_issues)),
    )


def defect_issue_numbers(issues, label_pattern: str = DEFAULT_DEFECT_LABELS) -> frozenset[int]:
    """Issues (not pull requests) carrying a defect label."""
    pat = re.compile(label_pattern, re.I)
    out = set()
    for i in issues:
        if "pull_request" in i:
            continue
        names = [l["name"] if isinstance(l, dict) else str(l) for l in i.get("labels") or []]
        if any(pat.search(n) for n in names):
            out.add(int(i["number"]))
    return frozenset(out)


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Evidence:
    fix: int
    grade: str            # verified / probable / ambiguous
    rule: str             # which rule matched
    days_after_merge: float


@dataclass
class Outcome:
    number: int
    status: str                       # VERIFIED, PROBABLE, AMBIGUOUS, LATE, CLEAN, CENSORED
    rule: str | None = None
    known_early: str | None = None    # grade already visible for a censored (immature) unit
    evidence: list[Evidence] = field(default_factory=list)

    @property
    def matured(self) -> bool:
        return self.status != CENSORED


def _pair_grade(sig: FixSignals, target: int, target_commits, traced: dict[int, int]) -> tuple[str, str] | None:
    """Grade of the evidence that one fix corrects one target (docs/VERIFIED-DEFAULT.md, rules).

    `traced` maps each earlier pull request to the number of lines the fix
    rewrites that it last wrote. A declared target needs one such line; an
    undeclared one must hold at least DOMINANT_SHARE of them."""
    revert = target in sig.reverts_pr or any(
        any(c.startswith(s) for c in target_commits) for s in sig.reverts_sha)
    declared = target in sig.declared
    total = sum(traced.values())
    touched = traced.get(target, 0) > 0
    lines = touched and traced[target] >= DOMINANT_SHARE * total
    diffuse = touched and not lines
    if revert:
        return VERIFIED, "V1 revert"
    if declared and touched:
        return VERIFIED, "V2 declared + lines"
    if declared and sig.defect_issue:
        return VERIFIED, "V3 declared + defect issue"
    if declared:
        return PROBABLE, "P1 declared only"
    if sig.declared and touched:
        # The fix names another target; its lines here are not evidence against this one.
        return AMBIGUOUS, "A3 lines, but the fix names another pull request"
    if lines and (sig.defect_issue or sig.cause_line):
        return VERIFIED, "V4 lines + corrective fix"
    if lines and sig.named_fix:
        return PROBABLE, "P2 lines + fix named in title or branch"
    if diffuse and (sig.corrective or sig.named_fix):
        return AMBIGUOUS, "A1 diffuse lines"
    return None


def classify(prs, blame=None, defect_issues=frozenset(), as_of: datetime | None = None,
             window_days: int = DEFAULT_WINDOW_DAYS, repo: str | None = None) -> dict[int, Outcome]:
    """Outcome of every merged pull request, using only what was known at `as_of`.

    `prs`: normalised pull requests: number, merged_at (datetime or None), title,
    body, branch, commits (shas of the commits the pull request put on the
    default branch). `blame`: for a fix's number, the pull requests that last
    changed the lines the fix deletes or rewrites, with line counts
    ({fix: {target: lines}}), computed at the fix's base commit. Only fixes
    merged at or before `as_of` are read, so nothing later can leak in.
    """
    blame = blame or {}
    merged = {int(p["number"]): p for p in prs if p.get("merged_at") is not None}
    if as_of is None:
        as_of = max(p["merged_at"] for p in merged.values())
    window = timedelta(days=window_days)
    signals = {n: read_signals(p, defect_issues, repo) for n, p in merged.items() if p["merged_at"] <= as_of}

    # A revert that is itself reverted within the window is a technical revert:
    # the change came back, so the first revert is not evidence of a defect.
    reverted_reverts: set[int] = set()
    for n, sig in signals.items():
        if not sig.is_revert:
            continue
        for m in sig.reverts_pr:
            if m in signals and signals[m].is_revert and \
                    merged[n]["merged_at"] - merged[m]["merged_at"] <= window:
                reverted_reverts.add(m)
        for s in sig.reverts_sha:
            for m, sm in signals.items():
                if sm.is_revert and m != n and any(c.startswith(s) for c in merged[m].get("commits") or ()) \
                        and merged[n]["merged_at"] - merged[m]["merged_at"] <= window:
                    reverted_reverts.add(m)

    found: dict[int, list[Evidence]] = {}
    late: dict[int, list[Evidence]] = {}
    for f, sig in signals.items():
        fix_at = merged[f]["merged_at"]
        traced = {int(t): int(k) for t, k in (blame.get(f) or {}).items() if k > 0 and int(t) != f}
        candidates = set(sig.declared) | set(sig.reverts_pr) | set(traced)
        if sig.reverts_sha:
            candidates |= {n for n, p in merged.items()
                           if any(any(c.startswith(s) for c in p.get("commits") or ()) for s in sig.reverts_sha)}
        for t in candidates:
            target = merged.get(t)
            if target is None or t == f or target["merged_at"] > fix_at:
                continue
            graded = _pair_grade(sig, t, target.get("commits") or (), traced)
            if graded is None:
                continue
            grade, rule = graded
            if rule.startswith("V1") and f in reverted_reverts:
                grade, rule = AMBIGUOUS, "A2 revert later reverted"
            days = (fix_at - target["merged_at"]).total_seconds() / 86400
            ev = Evidence(f, grade, rule, round(days, 2))
            (found if fix_at - target["merged_at"] <= window else late).setdefault(t, []).append(ev)

    out: dict[int, Outcome] = {}
    for n, p in merged.items():
        if p["merged_at"] > as_of:
            continue
        evs = sorted(found.get(n, []), key=lambda e: (-_RANK[e.grade], e.days_after_merge))
        best = evs[0] if evs else None
        matured = p["merged_at"] + window <= as_of
        if not matured:
            out[n] = Outcome(n, CENSORED, known_early=best.grade if best else None, evidence=evs)
        elif best:
            out[n] = Outcome(n, best.grade, best.rule, evidence=evs)
        elif any(e.grade in (VERIFIED, PROBABLE) for e in late.get(n, [])):
            out[n] = Outcome(n, LATE, evidence=late[n])
        else:
            out[n] = Outcome(n, CLEAN)
    return out


def proxy_escapes(prs, as_of: datetime, repo: str | None = None) -> set[int]:
    """Today's escape signal (docs/COLLECTOR.md), restricted to what was known at `as_of`."""
    merged = {int(p["number"]): p for p in prs if p.get("merged_at") is not None and p["merged_at"] <= as_of}
    out = set()
    for n, p in merged.items():
        for t in parse_causes(p.get("body"), repo=repo) - {n}:
            if t in merged and merged[t]["merged_at"] <= p["merged_at"]:
                out.add(t)
    return out


# ---------------------------------------------------------------------------
# Point-in-time backtest
# ---------------------------------------------------------------------------

def _brier(pairs) -> float | None:
    pairs = list(pairs)
    return round(sum((p - y) ** 2 for p, y in pairs) / len(pairs), 4) if pairs else None


def _logloss(pairs) -> float | None:
    import math
    pairs = list(pairs)
    if not pairs:
        return None
    eps = 1e-9
    return round(-sum(y * math.log(max(p, eps)) + (1 - y) * math.log(max(1 - p, eps))
                      for p, y in pairs) / len(pairs), 4)


def backtest(prs, blame=None, defect_issues=frozenset(), end: datetime | None = None,
             window_days: int = DEFAULT_WINDOW_DAYS, lookback_days: int = 90, step_days: int = 7,
             repo: str | None = None, by_channel: bool = False) -> dict:
    """Chronological replay: at each observation date t, estimate a PD from units
    that had matured by t (merged in [t - lookback, t - window]), labelled with
    what was known at t, once by today's proxy and once by the verified
    definition. Score both against the verified outcome of the units merged in
    the next `step_days`, read at `end` and only where those units have matured
    by `end`. Each unit is scored at most once. No information after t enters a
    prediction; outcomes are read later, as a lender reads a cohort's defaults.
    """
    merged = sorted((p for p in prs if p.get("merged_at") is not None), key=lambda p: p["merged_at"])
    if not merged:
        return {"observation_dates": 0, "scored_units": 0}
    end = end or merged[-1]["merged_at"]
    window = timedelta(days=window_days)
    final = classify(prs, blame, defect_issues, end, window_days, repo)
    final_proxy = proxy_escapes(prs, end, repo)
    t = merged[0]["merged_at"] + window
    rows = {"proxy": [], "verified": [], "verified_or_probable": []}
    rows_vs_proxy = {"proxy": [], "verified": []}
    dates = 0
    while t + timedelta(days=step_days) + window <= end:
        known = classify(prs, blame, defect_issues, t, window_days, repo)
        known_proxy = proxy_escapes(prs, t, repo)
        train = [p for p in merged if t - timedelta(days=lookback_days) <= p["merged_at"] <= t - window]
        test = [p for p in merged if t < p["merged_at"] <= t + timedelta(days=step_days)]
        if train and test:
            dates += 1
            groups: dict[str | None, list[dict]] = {}
            for p in train:
                groups.setdefault(p.get("agent") if by_channel else None, []).append(p)
            for q in test:
                g = groups.get(q.get("agent") if by_channel else None)
                if not g:
                    continue
                n = len(g)
                k_proxy = sum(int(p["number"]) in known_proxy for p in g)
                k_ver = sum(known[int(p["number"])].status == VERIFIED for p in g)
                k_vp = sum(known[int(p["number"])].status in (VERIFIED, PROBABLE) for p in g)
                y = int(final[int(q["number"])].status == VERIFIED)
                y_proxy = int(int(q["number"]) in final_proxy)
                rows["proxy"].append((jeffreys(k_proxy, n).mean, y))
                rows["verified"].append((jeffreys(k_ver, n).mean, y))
                rows["verified_or_probable"].append((jeffreys(k_vp, n).mean, y))
                rows_vs_proxy["proxy"].append((jeffreys(k_proxy, n).mean, y_proxy))
                rows_vs_proxy["verified"].append((jeffreys(k_ver, n).mean, y_proxy))
        t += timedelta(days=step_days)
    scored = len(rows["proxy"])
    base = sum(y for _, y in rows["verified"])
    return {
        "observation_dates": dates,
        "scored_units": scored,
        "scored_verified_defaults": base,
        "mean_prediction": {k: round(sum(p for p, _ in v) / len(v), 4) if v else None for k, v in rows.items()},
        "brier_vs_verified_outcome": {k: _brier(v) for k, v in rows.items()},
        "logloss_vs_verified_outcome": {k: _logloss(v) for k, v in rows.items()},
        "brier_vs_proxy_outcome": {k: _brier(v) for k, v in rows_vs_proxy.items()},
    }


def summary(prs, blame=None, defect_issues=frozenset(), as_of: datetime | None = None,
            window_days: int = DEFAULT_WINDOW_DAYS, repo: str | None = None) -> dict:
    """Aggregate counts only: outcome classes, rules, and agreement with the proxy."""
    out = classify(prs, blame, defect_issues, as_of, window_days, repo)
    as_of = as_of or max(p["merged_at"] for p in prs if p.get("merged_at") is not None)
    proxy = proxy_escapes(prs, as_of, repo)
    matured = [o for o in out.values() if o.matured]
    statuses: dict[str, int] = {}
    rules: dict[str, int] = {}
    for o in out.values():
        statuses[o.status] = statuses.get(o.status, 0) + 1
        if o.rule:
            rules[o.rule] = rules.get(o.rule, 0) + 1
    agree = {"proxy_and_verified": 0, "proxy_only": 0, "verified_only": 0, "neither": 0,
             "proxy_and_probable": 0, "probable_not_proxy": 0}
    for o in matured:
        p = o.number in proxy
        if o.status == VERIFIED:
            agree["proxy_and_verified" if p else "verified_only"] += 1
        elif o.status == PROBABLE:
            agree["proxy_and_probable" if p else "probable_not_proxy"] += 1
        elif p:
            agree["proxy_only"] += 1
        else:
            agree["neither"] += 1
    n = len(matured)
    k_proxy = sum(o.number in proxy for o in matured)
    k_ver = sum(o.status == VERIFIED for o in matured)
    k_vp = sum(o.status in (VERIFIED, PROBABLE) for o in matured)

    def est(k):
        if n == 0:
            return None
        r = jeffreys(k, n)
        return {"defaults": k, "mean": round(r.mean, 4), "upper95": round(r.upper95, 4)}

    return {
        "window_days": window_days,
        "merged_units": len(out),
        "matured_units": n,
        "censored_units": statuses.get(CENSORED, 0),
        "censored_with_early_evidence": sum(1 for o in out.values() if o.status == CENSORED and o.known_early),
        "status_counts": dict(sorted(statuses.items())),
        "rule_counts": dict(sorted(rules.items())),
        "agreement_with_proxy": agree,
        "pd_escape": {"proxy": est(k_proxy), "verified": est(k_ver), "verified_or_probable": est(k_vp)},
    }
