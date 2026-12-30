# SPDX-License-Identifier: Apache-2.0
"""The result of `kefil pr` as one JSON object with a fixed shape.

The format is specified in docs/PR-JSON.md; if this module and that document
disagree, this module has a bug. Every key is present in every result, whatever
the status, and holds null when it does not apply, so a caller never has to
guess or to read text. Nothing is computed here: the numbers come from the
engine (risk_engine.py) and the collector (collector.py).

This module only builds the object. kefil_cli.py prints it on the machine that
runs Kefil and sends it nowhere (docs/DATA-BOUNDARY.md). Standard library only.
"""
from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone

from risk_engine import (BLOCKING_CLASSES, CRITICAL_CVSS, MIN_RATED, ChannelHistory, DataQuality,
                         PullRequestChange, PullRequestRating, rate_channel)

SCHEMA = "kefil.pr-rating"
SCHEMA_VERSION = "1.0"      # of the format, not of the engine; rules in docs/PR-JSON.md

STATUSES = ("rated", "not_rated", "skipped", "error")
SKIP_REASONS = ("declared_human", "not_agent_in_map", "no_agent_found")
ERROR_CODES = ("github_error", "invalid_input", "io_error", "internal_error")


def _r(x):
    """Six decimals: enough to reproduce the result, without float noise."""
    return None if x is None else round(x, 6)


def _time(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _source_sha256(name: str) -> str | None:
    """SHA-256 of a source file with LF line ends, as in the repository."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name), "rb") as f:
            return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()
    except OSError:
        return None


def _document(status: str, repo: str, number: int, head_sha=None, now: datetime | None = None, **values) -> dict:
    """The full shape with null everywhere, then what this status knows."""
    doc = {
        "schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "generated_at": _time(now or datetime.now(timezone.utc)),
        "pull_request": {"repo": repo, "number": number, "head_sha": head_sha},
        "agent": None,
        "decision": None,
        "rating": None,
        "reasons": [],
        "expected_loss": None,
        "pd_fail": None,
        "history": None,
        "change": None,
        "dependencies": None,
        # Kefil has no rule yet for how long a rating stays valid. The keys are here so that
        # a caller can see that, instead of assuming a duration.
        "validity": {"status": "not_set", "valid_until": None},
        # Kefil has no numbered release yet; the checksums say which rules gave the result.
        "engine": {"release": None, "risk_engine_sha256": _source_sha256("risk_engine.py"),
                   "collector_sha256": _source_sha256("collector.py")},
        "error": None,
    }
    unknown = set(values) - set(doc)
    if unknown:
        raise TypeError(f"not in the format: {', '.join(sorted(unknown))}")
    doc.update(values)
    return doc


def reason_codes(history: ChannelHistory, change: PullRequestChange, result: PullRequestRating,
                 gaps: tuple[str, ...]) -> list[str]:
    """One code for each entry of the engine's `reasons`, in the same order."""
    if result.decision == "BLOCK":
        codes = ["critical_vulnerability"] if any(c >= CRITICAL_CVSS for c in change.new_dependency_cvss) else []
        return codes + (["blocked_path"] if result.path_class in BLOCKING_CLASSES else [])
    if result.rating != "NR":
        return []
    return (["short_history"] if history.closed < MIN_RATED else []) + [f"data_gap_{g}" for g in gaps]


def _dependencies(deps) -> dict:
    if deps is None:
        return {"status": "disabled", "checked": None, "not_checked": None, "vulnerable": None}
    if deps.error:
        return {"status": "unavailable", "checked": None, "not_checked": None, "vulnerable": None}
    return {"status": "checked", "checked": deps.checked, "not_checked": deps.not_checked,
            "vulnerable": [{"ecosystem": eco, "name": name, "version": version, "cvss": score, "ids": list(ids)}
                           for (eco, name, version), score, ids in deps.vulnerable]}


def result_document(repo: str, number: int, head_sha, agent: str, agent_map, window, history: ChannelHistory,
                    change: PullRequestChange, result: PullRequestRating, decision: str,
                    quality: DataQuality | None = None, deps=None, now: datetime | None = None) -> dict:
    """An evaluated agent pull request. `deps` is None when the OSV.dev lookup is off."""
    channel = rate_channel(history, quality)
    return _document(
        "not_rated" if result.rating == "NR" else "rated", repo, number, head_sha, now,
        agent={"name": agent, "owner": agent_map.owner(agent),
               "owner_source": ("agent" if agent_map.owners.get(agent) else
                                "default" if agent_map.default_owner else None)},
        decision=decision,
        rating=result.rating,
        reasons=reason_codes(history, change, result, channel.gaps),
        expected_loss=_r(result.expected_loss),
        # With no closed pull request there is only the prior, which is not evidence about the agent.
        pd_fail={"mean": _r(channel.pd_fail.mean), "upper95": _r(channel.pd_fail.upper95)} if history.closed else None,
        history={"window_start": _time(window.start), "window_end": _time(window.end),
                 "closed": history.closed, "merged": history.merged,
                 "caught": history.caught, "escaped": history.escaped,
                 "closed_needed_for_rating": MIN_RATED, "data_gaps": list(channel.gaps)},
        change={"files": len(change.files), "lines": change.lines_changed, "path_class": result.path_class,
                "ead": _r(result.ead), "lgd": _r(result.lgd)},
        dependencies=_dependencies(deps),
    )


def skipped_document(repo: str, number: int, head_sha, reason: str, now: datetime | None = None) -> dict:
    """Not agent work as far as Kefil can tell, so nothing was rated."""
    if reason not in SKIP_REASONS:
        raise ValueError(f"unknown skip reason {reason!r}")
    return _document("skipped", repo, number, head_sha, now, reasons=[reason])


def error_document(repo: str, number: int, code: str, message: str, now: datetime | None = None) -> dict:
    """The run could not finish. There is no decision; this is never an approval."""
    if code not in ERROR_CODES:
        raise ValueError(f"unknown error code {code!r}")
    return _document("error", repo, number, None, now, error={"code": code, "message": message})
