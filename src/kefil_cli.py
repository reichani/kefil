# SPDX-License-Identifier: Apache-2.0
"""Kefil command line: rate the agents of a GitHub repository.

    python src/kefil_cli.py channels --repo owner/name
    python src/kefil_cli.py pr --repo owner/name --number 42 [--post]

`channels` prints each agent channel's counts and PD over the lookback window.
`pr` rates one pull request and prints (or posts) Kefil's comment.

Set GITHUB_TOKEN for private repositories, for higher API limits and to post
comments. Standard library only; see docs/COLLECTOR.md.
"""
from __future__ import annotations

import argparse
import dataclasses
import re
import csv
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from collector import (DEFAULT_AGENT_KEYS, DEFAULT_CAUSE_KEYS, DEFAULT_DAYS, DEFAULT_HOLD_BACK,  # noqa: E402
                       APIError, ChannelCounts, CollectorError, GitHub, Window, change_from_files,
                       count_channels, parse_agent)
import osv as osv_mod  # noqa: E402
from plain_language import MESSAGES, render_comment  # noqa: E402
from risk_engine import MIN_RATED, data_gaps, evaluate_pr, gap_reason, rate_channel  # noqa: E402

MARKER = "<!-- kefil:pr-comment -->"
FAIL_ON = {
    "never": set(),
    "block": {"BLOCK"},
    "strict": {"BLOCK", "STRICT_HUMAN_GATE"},
}
LANGS = tuple(MESSAGES)


def _keys(value: str, default) -> tuple[str, ...]:
    keys = tuple(k.strip() for k in (value or "").split(",") if k.strip())
    return keys or tuple(default)


def _langs(value: str) -> tuple[str, ...]:
    langs = tuple(l.strip() for l in value.split(",") if l.strip())
    bad = [l for l in langs if l not in LANGS]
    if not langs or bad:
        raise CollectorError(f"--lang must be a comma-separated list of {', '.join(LANGS)}")
    return langs


def _load_input(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise CollectorError(f"{path} must hold a JSON list of pull requests")
    return data


def _channel_rows(collection) -> list[dict]:
    rows = []
    for name, c in collection.channels.items():
        r = rate_channel(c.history(), collection.quality)
        rows.append({
            "channel": name, "closed": c.closed, "merged": c.closed - c.caught,
            "caught": c.caught, "escaped": c.escaped,
            "pd_defect_mean": round(r.pd_defect.mean, 4),
            "pd_escape_up95": None if r.pd_escape is None else round(r.pd_escape.upper95, 4),
            "pd_fail_mean": round(r.pd_fail.mean, 4),
            "pd_fail_up95": round(r.pd_fail.upper95, 4),
            "rated": r.rated,
            "gaps": ",".join(r.gaps),
        })
    return rows


def _pct(x) -> str:
    return "-" if x is None else f"{x * 100:.1f}%"


def _window_text(w: Window) -> str:
    return f"{w.start.date()} to {w.end.date()} (end exclusive)"


def cmd_channels(args, gh_factory) -> int:
    window = Window.lookback(args.days, args.hold_back)
    if args.input:
        prs = _load_input(args.input)
    else:
        prs = gh_factory(args.repo).closed_pulls_since(window.start)
    col = count_channels(prs, window, _keys(args.agent_keys, DEFAULT_AGENT_KEYS),
                         _keys(args.cause_keys, DEFAULT_CAUSE_KEYS), repo=args.repo)
    rows = _channel_rows(col)
    if args.format == "json":
        print(json.dumps({"window": {"start": col.window.start.isoformat(), "end": col.window.end.isoformat()},
                          "channels": rows, "unattributed_closed": col.unattributed_closed,
                          "data_quality": vars(col.quality),
                          "unmerged_fixes_ignored": col.unmerged_fixes_ignored}, indent=2))
        return 0
    if args.format == "csv":
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=list(rows[0]) if rows else ["channel"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        print(buf.getvalue(), end="")
        return 0
    print(f"Window: {_window_text(col.window)}")
    if not rows:
        print("No agent pull requests were closed in this window.")
    else:
        print("| Channel | Closed | Caught | Escaped | PD defect | PD escape (95% up) | PD fail | PD fail (95% up) | Rated |")
        print("|---|---|---|---|---|---|---|---|---|")
        for r in rows:
            print(f"| `{r['channel']}` | {r['closed']} | {r['caught']} | {r['escaped']} | {_pct(r['pd_defect_mean'])} "
                  f"| {_pct(r['pd_escape_up95'])} | {_pct(r['pd_fail_mean'])} | {_pct(r['pd_fail_up95'])} "
                  f"| {'yes' if r['rated'] else f'no (NR, < {MIN_RATED})'} |")
    q = col.quality
    print(f"\nClosed without an agent line, label or bot account (unattributed): {col.unattributed_closed} of {q.units_total}")
    print(f"Fixes and reverts merged in the window linked to a cause: {q.fixes_linked} of {q.fixes_total}")
    for g in data_gaps(q):
        print(f"Information insufficient, no channel is rated: {gap_reason(g, q)}")
    if col.unmerged_fixes_ignored:
        print(f"Fixes closed without merging that name a cause (not counted): {col.unmerged_fixes_ignored}")
    return 0


def _write_summary(text: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def _write_outputs(**values) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            for k, v in values.items():
                f.write(f"{k}={v}\n")


def _safe(text: str) -> str:
    """Package names come from the pull request; keep them inert in Markdown."""
    return re.sub(r"[^A-Za-z0-9@/._+-]+", "-", text)[:80]


def _deps_text(deps) -> str:
    if deps is None:
        return ""
    if deps.error:
        return " · dependencies not checked (OSV.dev unavailable)"
    if not deps.checked:
        return ""
    text = f" · {deps.checked} new dependency version{'s' if deps.checked != 1 else ''} checked with OSV.dev"
    if deps.vulnerable:
        worst = sorted(deps.vulnerable, key=lambda v: -(v[1] or 0))[0]
        (eco, name, ver), score, ids = worst
        text += (f", {len(deps.vulnerable)} with known vulnerabilities (worst: `{_safe(name)}@{_safe(ver)}`"
                 f" {ids[0]}{f', CVSS {score:.1f}' if score is not None else ''})")
    return text


def cmd_pr(args, gh_factory, osv_factory=None) -> int:
    osv_factory = osv_factory or osv_mod.OSV
    langs = _langs(args.lang)              # reject bad input before any network call
    gh = gh_factory(args.repo)
    agent_keys = _keys(args.agent_keys, DEFAULT_AGENT_KEYS)
    pr = gh.pull(args.number)
    labels = [l["name"] if isinstance(l, dict) else str(l) for l in pr.get("labels") or []]
    agent = parse_agent(pr.get("body"), labels, agent_keys)
    if agent is None:
        msg = (f"Pull request #{args.number} has no `{agent_keys[0]}: <name>` line and no `agent:<name>` label, "
               "so Kefil treats it as human work and does not rate it.")
        print(msg)
        _write_summary(f"Kefil: {msg}")
        _write_outputs(decision="SKIPPED", rating="", agent="")
        return 0

    window = Window.lookback(args.days, args.hold_back)
    prs = _load_input(args.input) if args.input else gh.closed_pulls_since(window.start)
    col = count_channels([p for p in prs if int(p["number"]) != int(args.number)], window,
                         agent_keys, _keys(args.cause_keys, DEFAULT_CAUSE_KEYS), repo=args.repo)
    counts = col.channels.get(agent, ChannelCounts())
    history = counts.history()
    files = gh.pull_files(args.number)
    change = change_from_files(files)
    deps = None
    if not args.no_osv:
        refs = {"base": (pr.get("base") or {}).get("sha"), "head": (pr.get("head") or {}).get("sha")}

        def read_file(path, side):
            return gh.file_text(path, refs[side]) if refs[side] else None
        deps = osv_mod.check(files, read_file, osv_factory())
        if deps.error:
            # Advisory by design: an unreachable OSV.dev must not block a pull request.
            print(f"::warning::dependency vulnerabilities not checked: {deps.error}", file=sys.stderr)
        change = dataclasses.replace(change, new_dependency_cvss=deps.cvss)
    result = evaluate_pr(history, change, quality=col.quality)

    header = (f"{MARKER}\n<sub>Agent channel `{agent}` · {_window_text(window)} · "
              f"closed {history.closed}, caught {history.caught}, escaped {history.escaped}"
              f"{_deps_text(deps)}</sub>\n\n")
    comment = header + render_comment(history, change, langs, col.quality)
    print(comment)
    _write_summary(comment)
    _write_outputs(decision=result.decision, rating=result.rating, agent=agent)

    if args.post:
        try:
            how = gh.upsert_comment(args.number, comment, MARKER)
            print(f"Kefil comment {how} on #{args.number}.", file=sys.stderr)
        except CollectorError as e:
            # Advisory by design: a comment that cannot be written must not fail the check.
            print(f"::warning::{e}", file=sys.stderr)

    if result.decision in FAIL_ON[args.fail_on]:
        print(f"Decision {result.decision} is at or above --fail-on {args.fail_on}.", file=sys.stderr)
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="kefil", description="Credit-risk ratings for AI agents, from pull-request history.")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("--repo", required=True, help="owner/name of the GitHub repository")
        sp.add_argument("--days", type=int, default=DEFAULT_DAYS, help=f"lookback window in days (default {DEFAULT_DAYS})")
        sp.add_argument("--hold-back", type=int, default=DEFAULT_HOLD_BACK,
                        help=f"most recent days left out so late fixes can surface (default {DEFAULT_HOLD_BACK})")
        sp.add_argument("--agent-keys", default=",".join(DEFAULT_AGENT_KEYS),
                        help="comma-separated keywords of the agent line (default: Agent,Ajan)")
        sp.add_argument("--cause-keys", default=",".join(DEFAULT_CAUSE_KEYS),
                        help="comma-separated keywords of the cause line (default: Cause,Neden)")
        sp.add_argument("--input", help="read closed pull requests from this JSON file instead of the API")

    ch = sub.add_parser("channels", help="counts and PD for every agent channel")
    common(ch)
    ch.add_argument("--format", choices=["table", "json", "csv"], default="table")

    pr = sub.add_parser("pr", help="rate one pull request")
    common(pr)
    pr.add_argument("--number", type=int, required=True, help="pull request number")
    pr.add_argument("--lang", default="en", help=f"comment languages, comma-separated: {', '.join(LANGS)} (default en)")
    pr.add_argument("--post", action="store_true", help="create or update Kefil's comment on the pull request")
    pr.add_argument("--fail-on", choices=list(FAIL_ON), default="never",
                    help="exit 1 at this decision or above (default never: advisory)")
    pr.add_argument("--no-osv", action="store_true",
                    help="do not look up vulnerabilities of new dependencies on OSV.dev")
    pr.add_argument("--soft-errors", action="store_true",
                    help="if GitHub cannot be read (rate limit, outage), warn and exit 0 instead of 2")
    return p


def main(argv=None, gh_factory=None, osv_factory=None) -> int:
    args = build_parser().parse_args(argv)
    gh_factory = gh_factory or (lambda repo: GitHub(repo))
    try:
        if args.input is None and args.command == "channels":
            GitHub(args.repo, token="")        # validates the repository name early
        if args.command == "pr":
            return cmd_pr(args, gh_factory, osv_factory)
        return cmd_channels(args, gh_factory)
    except APIError as e:
        if getattr(args, "soft_errors", False):
            # Advisory mode: GitHub being unavailable must not block anyone's pull request.
            print(f"::warning::kefil could not rate this pull request: {e}", file=sys.stderr)
            _write_summary(f"Kefil could not rate this pull request: {e}")
            _write_outputs(decision="ERROR", rating="", agent="")
            return 0
        print(f"kefil: {e}", file=sys.stderr)
        return 2
    except (CollectorError, ValueError) as e:
        print(f"kefil: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
