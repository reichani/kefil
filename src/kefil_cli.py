# SPDX-License-Identifier: Apache-2.0
"""Kefil command line: rate the agents of a GitHub repository.

    python src/kefil_cli.py channels --repo owner/name
    python src/kefil_cli.py pr --repo owner/name --number 42 [--post] [--format json]
    python src/kefil_cli.py map --repo owner/name
    python src/kefil_cli.py report --repo owner/name [--lang tr,en] [--post]
    python src/kefil_cli.py scan --owner NAME | --repos owner/a,owner/b
    python src/kefil_cli.py check --event "$GITHUB_EVENT_PATH" [--map FILE]

`channels` prints each agent channel's counts and PD over the lookback window.
`pr` rates one pull request and prints (or posts) Kefil's comment.
`map` lists the agents that worked and what the agent map is missing.
`report` writes the plain-language weekly report (docs/AGENT-MAP.md).
`scan` finds agent work across repositories and proposes a map for each.
`check` warns when a pull request's Agent or Cause line will not count as intended.

Set GITHUB_TOKEN for private repositories, for higher API limits and to post
comments. Standard library only; see docs/COLLECTOR.md.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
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
                       count_channels, parse_author)
import osv as osv_mod  # noqa: E402
from plain_language import MESSAGES, render_comment  # noqa: E402
import pr_json  # noqa: E402
import agent_map as amap  # noqa: E402
import report as report_mod  # noqa: E402
import scan as scan_mod  # noqa: E402
from progress import readiness, describe, describe_quality, quality_checks  # noqa: E402
from process_status import ProcessStatus  # noqa: E402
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


def _channel_rows(collection, hold_back=DEFAULT_HOLD_BACK, mapped=()) -> list[dict]:
    rows = []
    for name in sorted(set(collection.channels) | set(collection.observations) | set(mapped)):
        c = collection.channels.get(name, ChannelCounts())
        r = rate_channel(c.history(), collection.quality)
        rows.append({
            "channel": name, "closed": c.closed, "merged": c.closed - c.caught,
            "caught": c.caught, "escaped": c.escaped,
            "pd_defect_mean": round(r.pd_defect.mean, 4) if c.closed else None,
            "pd_escape_up95": None if r.pd_escape is None else round(r.pd_escape.upper95, 4),
            "pd_fail_mean": round(r.pd_fail.mean, 4) if c.closed else None,
            "pd_fail_up95": round(r.pd_fail.upper95, 4) if c.closed else None,
            "rated": r.rated,
            "gaps": ",".join(r.gaps),
            **readiness(collection, name, hold_back),
        })
    return rows


def _pct(x) -> str:
    return "-" if x is None else f"{x * 100:.1f}%"


def _window_text(w: Window) -> str:
    return f"{w.start.date()} to {w.end.date()} (end exclusive)"


def _load_map(args, gh_factory):
    """The agent map: --map FILE, else .github/kefil-map.json on the default branch
    (read through the API), else an empty map. --no-map ignores any map."""
    if getattr(args, "no_map", False):
        return amap.AgentMap()
    if getattr(args, "map", None):
        with open(args.map, encoding="utf-8") as f:
            return amap.load_map_text(f.read(), args.map)
    if args.input:
        return amap.AgentMap()
    text = gh_factory(args.repo).repo_file(amap.MAP_PATH)
    return amap.load_map_text(text, amap.MAP_PATH if text is not None else None)


def _collect(args, gh_factory):
    status = args.process
    status.start("read")
    window = Window.lookback(args.days, args.hold_back)
    prs = _load_input(args.input) if args.input else gh_factory(args.repo).closed_pulls_since(window.start)
    status.end("read")
    status.start("map")
    agent_map = _load_map(args, gh_factory)
    agent_keys = _keys(args.agent_keys, DEFAULT_AGENT_KEYS)
    analysis = amap.analyse(prs, agent_map, window=window, agent_keys=agent_keys)
    status.end("map")
    status.start("measure")
    col = count_channels(prs, window, agent_keys, _keys(args.cause_keys, DEFAULT_CAUSE_KEYS),
                         repo=args.repo, agent_map=agent_map)
    status.end("measure")
    return window, prs, agent_map, col, analysis


def cmd_map(args, gh_factory) -> int:
    window, _, agent_map, _, a = _collect(args, gh_factory)
    args.process.start("deliver")
    if args.format == "json":
        print(json.dumps({
            "map": agent_map.source,
            "agents": {n: {"recognised_by": sorted(v["how"]), "closed": v["closed"],
                           "last": v["last"].isoformat() if v["last"] else None, "owner": v["owner"]}
                       for n, v in a.agents.items()},
            "unmapped": [{"kind": s.kind, "source": s.key, "closed": s.closed} for s in a.unmapped],
            "idle": a.idle, "no_owner": a.no_owner, "unattributed": a.unattributed,
            "suggestion": a.suggestion}, indent=2, ensure_ascii=False))
        args.process.end("deliver")
        return 0
    print(f"Pull requests closed {_window_text(window)}: {a.total}")
    print(f"Map: {agent_map.source or 'none (' + amap.MAP_PATH + ' not found)'}")
    print("\n| Agent | Recognised by | Closed | Last | Owner |\n|---|---|---|---|---|")
    for n, v in a.agents.items():
        print(f"| `{n}` | {', '.join(sorted(v['how']))} | {v['closed']} | "
              f"{v['last'].date() if v['last'] else '-'} | {v['owner'] or '-'} |")
    for s in a.unmapped:
        print(f"Not mapped ({s.kind}): {s.key} - {s.closed} closed")
    if a.idle:
        print(f"In the map, no work in the period: {', '.join(a.idle)}")
    if a.no_owner:
        print(f"No owner in the map: {', '.join(a.no_owner)}")
    print(f"Tied to no one: {a.unattributed}")
    if a.suggestion:
        print(f"\nSuggested addition to {amap.MAP_PATH}:\n{json.dumps(a.suggestion, indent=2, ensure_ascii=False)}")
    args.process.end("deliver")
    return 0


def cmd_report(args, gh_factory) -> int:
    langs = _langs(args.lang)
    window, _, agent_map, col, a = _collect(args, gh_factory)
    args.process.start("deliver")
    text = report_mod.build_all(args.repo, col, a, agent_map, args.hold_back, langs)
    print(text)
    _write_summary(text)
    if args.post:
        title = report_mod.TEXT[langs[0]]["title"].format(date=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
        url = gh_factory(args.repo).upsert_issue(title, text, report_mod.MARKER)
        print(f"Kefil report written: {url}", file=sys.stderr)
    args.process.end("deliver")
    return 0


def cmd_scan(args, gh_factory) -> int:
    langs = _langs(args.lang)
    status = args.process
    status.start("discover")
    if bool(args.repos) == bool(args.owner):
        raise CollectorError("give either --repos owner/a,owner/b or --owner NAME")
    repos = ([r.strip() for r in args.repos.split(",") if r.strip()] if args.repos
             else scan_mod.list_repos(gh_factory, args.owner, args.include_archived, args.include_forks))
    window = Window.lookback(args.days, args.hold_back)
    agent_keys = _keys(args.agent_keys, DEFAULT_AGENT_KEYS)
    status.end("discover")
    status.start("scan")
    scans = []
    for i, r in enumerate(repos, 1):
        if not status.quiet:
            print(f"Kefil ({i}/{len(repos)}): {r}", file=sys.stderr, flush=True)
        scans.append(scan_mod.scan_repo(gh_factory(r), window, agent_keys))
    status.end("scan", "warning" if any(s.error for s in scans) else "done")
    status.start("deliver")
    if args.format == "json":
        print(json.dumps(scan_mod.as_json(scans), indent=2, ensure_ascii=False))
    else:
        text = "\n---\n\n".join(scan_mod.render(scans, args.days, lang) for lang in langs)
        print(text)
        _write_summary(text)
    status.end("deliver")
    return 0


def cmd_channels(args, gh_factory) -> int:
    status = args.process
    status.start("read")
    window = Window.lookback(args.days, args.hold_back)
    if args.input:
        prs = _load_input(args.input)
    else:
        prs = gh_factory(args.repo).closed_pulls_since(window.start)
    status.end("read")
    status.start("map")
    agent_map = _load_map(args, gh_factory) if (args.map or args.input is None) and not args.no_map else None
    status.end("map", "skipped" if args.no_map else "done")
    status.start("measure")
    col = count_channels(prs, window, _keys(args.agent_keys, DEFAULT_AGENT_KEYS),
                         _keys(args.cause_keys, DEFAULT_CAUSE_KEYS), repo=args.repo, agent_map=agent_map)
    rows = _channel_rows(col, args.hold_back, agent_map.agents() if agent_map else ())
    status.end("measure")
    status.start("deliver")
    if args.format == "json":
        print(json.dumps({"window": {"start": col.window.start.isoformat(), "end": col.window.end.isoformat()},
                          "channels": rows, "unattributed_closed": col.unattributed_closed,
                          "data_quality": vars(col.quality),
                          "data_quality_checks": quality_checks(col.quality),
                          "unmerged_fixes_ignored": col.unmerged_fixes_ignored}, indent=2))
        status.end("deliver")
        return 0
    if args.format == "csv":
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=list(rows[0]) if rows else ["channel"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        print(buf.getvalue(), end="")
        status.end("deliver")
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
                  f"| {'yes' if r['rated'] else 'no (NR)'} |")
        print("\nEarly evidence (includes held-back PRs; late fixes may not yet be visible):")
        for r in rows:
            print(f"- `{r['channel']}`: {describe(r, 'en')}")
    q = col.quality
    print(f"\nClosed without an agent line, label or bot account (unattributed): {col.unattributed_closed} of {q.units_total}")
    print(f"Fixes and reverts merged in the window linked to a cause: {q.fixes_linked} of {q.fixes_total}")
    print(describe_quality(q, 'en'))
    for g in data_gaps(q):
        print(f"Information insufficient, no channel is rated: {gap_reason(g, q)}")
    if col.unmerged_fixes_ignored:
        print(f"Fixes closed without merging that name a cause (not counted): {col.unmerged_fixes_ignored}")
    status.end("deliver")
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


def _wants_pr_json(args) -> bool:
    return args.command == "pr" and args.format == "json"


def _print_pr_json(args, document: dict) -> None:
    """`pr --format json` puts exactly one JSON object on stdout (docs/PR-JSON.md)."""
    if not getattr(args, "json_printed", False):
        args.json_printed = True
        print(json.dumps(document, indent=2), flush=True)


def _pr_error(args, code: str, message) -> None:
    """The error as JSON, for callers that asked for it; the text on stderr stays as it is."""
    if _wants_pr_json(args):
        _print_pr_json(args, pr_json.error_document(args.repo, args.number, code, str(message)))


def cmd_pr(args, gh_factory, osv_factory=None) -> int:
    osv_factory = osv_factory or osv_mod.OSV
    langs = _langs(args.lang)              # reject bad input before any network call
    status = args.process
    status.start("identify")
    gh = gh_factory(args.repo)
    agent_keys = _keys(args.agent_keys, DEFAULT_AGENT_KEYS)
    pr = gh.pull(args.number)
    labels = [l["name"] if isinstance(l, dict) else str(l) for l in pr.get("labels") or []]
    agent, human = parse_author(pr.get("body"), labels, agent_keys)
    agent_map = _load_map(args, gh_factory) if not human else amap.AgentMap()
    how = None
    if agent is None and not human:
        login = (pr.get("user") or {}).get("login") if (pr.get("user") or {}).get("type") == "Bot" else None
        agent, how = agent_map.resolve((pr.get("head") or {}).get("ref"), login)
    agent = agent_map.canonical(agent)
    head_sha = (pr.get("head") or {}).get("sha")
    status.end("identify")
    if agent is None:
        msg = (f"Pull request #{args.number} has no `{agent_keys[0]}: <name>` line, no `agent:<name>` label "
               f"and no entry in the agent map, so Kefil treats it as human work and does not rate it.")
        if _wants_pr_json(args):
            _print_pr_json(args, pr_json.skipped_document(
                args.repo, args.number, head_sha,
                "declared_human" if human else "not_agent_in_map" if how == "not-agent" else "no_agent_found"))
        else:
            print(msg)
        _write_summary(f"Kefil: {msg}")
        _write_outputs(decision="SKIPPED", rating="", agent="")
        status.outcome = "skipped"
        return 0

    # The separate run-specific status never replaces a completed review comment.
    # No new write permission is required. On read-only forks, stop trying after
    # the first refusal and retain live logs and the final job summary.
    status.set_head((pr.get("head") or {}).get("sha"))
    status.set_run_link(args.repo)
    if args.post and args.live_progress:
        def publish_progress(body):
            try:
                gh.upsert_comment(args.number, body, status.marker)
            except CollectorError:
                status.publish = None
                print("::warning::Kefil progress comment unavailable; read the Actions log and job summary.", file=sys.stderr)
        status.publish = publish_progress

    status.start("history")
    window = Window.lookback(args.days, args.hold_back)
    prs = _load_input(args.input) if args.input else gh.closed_pulls_since(window.start)
    col = count_channels([p for p in prs if int(p["number"]) != int(args.number)], window,
                         agent_keys, _keys(args.cause_keys, DEFAULT_CAUSE_KEYS), repo=args.repo,
                         agent_map=agent_map)
    counts = col.channels.get(agent, ChannelCounts())
    history = counts.history()
    detail = (f"{history.closed} mature PRs (policy floor: {MIN_RATED}).",
              f"{history.closed} olgun PR (politika alt sınırı: {MIN_RATED}).")
    status.end("history", "warning" if data_gaps(col.quality) else "done", detail)
    status.start("changes")
    files = gh.pull_files(args.number)
    change = change_from_files(files)
    status.end("changes")
    status.start("dependencies")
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
    if args.no_osv:
        status.end("dependencies", "skipped", ("Check disabled.", "Kontrol devre dışı."))
    elif deps.error:
        status.end("dependencies", "warning", ("Lookup unavailable; no verification claimed.",
                                               "Sorgu yapılamadı; doğrulama yapılmış sayılmaz."))
    else:
        status.end("dependencies", "done", (f"{deps.checked} new package versions checked.",
                                            f"{deps.checked} yeni paket sürümü kontrol edildi."))
    status.start("decision")
    result = evaluate_pr(history, change, quality=col.quality)
    status.end("decision")
    status.outcome = result.decision

    header = (f"{MARKER}\n<sub>Agent channel `{agent}` · {_window_text(window)} · "
              f"closed {history.closed}, caught {history.caught}, escaped {history.escaped}"
              f"{_deps_text(deps)}</sub>\n\n")
    progress = readiness(col, agent, args.hold_back)
    comment = header + "\n---\n\n".join(
        render_comment(history, change, (lang,), col.quality) + "\n" + describe(progress, lang) + "\n\n"
        + describe_quality(col.quality, lang) + "\n"
        for lang in langs)
    comment += "\n" + status.render(include_delivery=False)
    status.start("deliver")
    if _wants_pr_json(args):
        # status.outcome is the decision this run reports.
        _print_pr_json(args, pr_json.result_document(args.repo, args.number, head_sha, agent, agent_map, window,
                                                     history, change, result, status.outcome, col.quality, deps))
    else:
        print(comment)
    _write_summary(comment)
    _write_outputs(decision=result.decision, rating=result.rating, agent=agent)

    if args.post:
        try:
            how = gh.upsert_comment(args.number, comment, MARKER)
            print(f"Kefil comment {how} on #{args.number}.", file=sys.stderr)
            status.end("deliver")
        except CollectorError as e:
            # Advisory by design: a comment that cannot be written must not fail the check.
            print(f"::warning::{e}", file=sys.stderr)
            status.end("deliver", "warning")
    else:
        status.end("deliver")

    if result.decision in FAIL_ON[args.fail_on]:
        print(f"Decision {result.decision} is at or above --fail-on {args.fail_on}.", file=sys.stderr)
        return 1
    return 0


def cmd_check(args, gh_factory) -> int:
    """Advisory: print a GitHub warning for each problem, never fail (exit 0)."""
    args.process.start("check")
    if args.event:
        with open(args.event, encoding="utf-8") as f:
            pr = (json.load(f) or {}).get("pull_request")
        if not isinstance(pr, dict):
            raise CollectorError(f"{args.event} holds no pull_request; run check on pull_request events")
    elif args.repo and args.number:
        pr = gh_factory(args.repo).pull(args.number)
    else:
        raise CollectorError("check needs --event FILE, or --repo and --number")
    try:
        if args.no_map:
            agent_map = amap.AgentMap()
        elif args.map:
            text = None
            if os.path.exists(args.map):
                with open(args.map, encoding="utf-8") as f:
                    text = f.read()
            agent_map = amap.load_map_text(text, args.map if text is not None else None)
        elif args.repo:
            text = gh_factory(args.repo).repo_file(amap.MAP_PATH)
            agent_map = amap.load_map_text(text, amap.MAP_PATH if text is not None else None)
        else:
            agent_map = amap.AgentMap()
    except amap.MapError as e:
        print(f"::warning title=Kefil agent map::{e}")
        agent_map = amap.AgentMap()
    findings = amap.check_lines(pr, agent_map, _keys(args.agent_keys, DEFAULT_AGENT_KEYS),
                                _keys(args.cause_keys, DEFAULT_CAUSE_KEYS))
    for level, text in findings:
        print(f"::{level} title=Kefil lines::{text}")
    if not findings:
        print(f"Kefil lines: pull request #{pr.get('number')} will be counted as intended.")
    lines = [f"- {level}: {text}" for level, text in findings] or ["No problems found."]
    _write_summary("\n".join(["### Kefil lines", ""] + lines))
    args.process.end("check", "warning" if findings else "done")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="kefil", description="Credit-risk ratings for AI agents, from pull-request history.")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("--quiet-progress", action="store_true", help="do not print processing stages to stderr")
        sp.add_argument("--progress-lang", choices=["tr", "en"], help="language of live processing stages")
        sp.add_argument("--repo", required=True, help="owner/name of the GitHub repository")
        sp.add_argument("--days", type=int, default=DEFAULT_DAYS, help=f"lookback window in days (default {DEFAULT_DAYS})")
        sp.add_argument("--hold-back", type=int, default=DEFAULT_HOLD_BACK,
                        help=f"most recent days left out so late fixes can surface (default {DEFAULT_HOLD_BACK})")
        sp.add_argument("--agent-keys", default=",".join(DEFAULT_AGENT_KEYS),
                        help="comma-separated keywords of the agent line (default: Agent,Ajan)")
        sp.add_argument("--cause-keys", default=",".join(DEFAULT_CAUSE_KEYS),
                        help="comma-separated keywords of the cause line (default: Cause,Neden)")
        sp.add_argument("--input", help="read closed pull requests from this JSON file instead of the API")
        sp.add_argument("--map", help=f"agent map JSON file (default: {amap.MAP_PATH} on the default branch)")
        sp.add_argument("--no-map", action="store_true", help="ignore any agent map")

    ch = sub.add_parser("channels", help="counts and PD for every agent channel")
    common(ch)
    ch.add_argument("--format", choices=["table", "json", "csv"], default="table")

    mp = sub.add_parser("map", help="which agents worked, how they were recognised, and what the map is missing")
    common(mp)
    mp.add_argument("--format", choices=["table", "json"], default="table")

    rp = sub.add_parser("report", help="plain-language agent report: map, trust, decisions")
    common(rp)
    rp.add_argument("--lang", default="tr", help=f"report languages, comma-separated: {', '.join(LANGS)} (default tr)")
    rp.add_argument("--post", action="store_true", help="create or update the report issue in the repository")

    sc = sub.add_parser("scan", help="find agent work across repositories: pull requests, agent files, AI workflows")
    sc.add_argument("--repos", help="comma-separated owner/name list")
    sc.add_argument("--owner", help="scan every repository of this organization or user that the token can see")
    sc.add_argument("--include-archived", action="store_true")
    sc.add_argument("--include-forks", action="store_true")
    sc.add_argument("--days", type=int, default=DEFAULT_DAYS, help=f"pull-request lookback in days (default {DEFAULT_DAYS})")
    sc.add_argument("--hold-back", type=int, default=DEFAULT_HOLD_BACK)
    sc.add_argument("--agent-keys", default=",".join(DEFAULT_AGENT_KEYS))
    sc.add_argument("--lang", default="tr", help=f"languages, comma-separated: {', '.join(LANGS)} (default tr)")
    sc.add_argument("--format", choices=["markdown", "json"], default="markdown")
    sc.add_argument("--quiet-progress", action="store_true")
    sc.add_argument("--progress-lang", choices=["tr", "en"])

    ck = sub.add_parser("check", help="warn when a pull request's Agent or Cause line will not count as intended")
    ck.add_argument("--event", help="GitHub event JSON (GITHUB_EVENT_PATH) of a pull_request event")
    ck.add_argument("--repo", help="owner/name, with --number, to read the pull request through the API")
    ck.add_argument("--number", type=int)
    ck.add_argument("--map", help=f"agent map JSON file; a missing file means no map (default: {amap.MAP_PATH} "
                                  f"on the default branch when --repo is given)")
    ck.add_argument("--no-map", action="store_true")
    ck.add_argument("--agent-keys", default=",".join(DEFAULT_AGENT_KEYS))
    ck.add_argument("--cause-keys", default=",".join(DEFAULT_CAUSE_KEYS))
    ck.add_argument("--quiet-progress", action="store_true")
    ck.add_argument("--progress-lang", choices=["tr", "en"])

    pr = sub.add_parser("pr", help="rate one pull request")
    common(pr)
    pr.add_argument("--number", type=int, required=True, help="pull request number")
    pr.add_argument("--lang", default="en", help=f"comment languages, comma-separated: {', '.join(LANGS)} (default en)")
    pr.add_argument("--format", choices=["markdown", "json"], default="markdown",
                    help="what to print: the comment (default) or one JSON object with a fixed shape (docs/PR-JSON.md)")
    pr.add_argument("--post", action="store_true", help="create or update Kefil's comment on the pull request")
    pr.add_argument("--live-progress", action="store_true", help="with --post, publish a separate run status comment")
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
    # Keep structured stdout and existing decision exit codes unchanged.
    langs = tuple(l.strip() for l in getattr(args, "lang", "en").split(",") if l.strip() in LANGS) or ("en",)
    if args.progress_lang:
        langs = (args.progress_lang,) + tuple(l for l in langs if l != args.progress_lang)
    status = args.process = ProcessStatus(args.command, langs, args.quiet_progress)
    failed = False
    try:
        if args.command == "scan":
            return cmd_scan(args, gh_factory)
        if args.command == "check":
            return cmd_check(args, gh_factory)
        if args.input is None and args.command in ("channels", "map", "report"):
            GitHub(args.repo, token="")        # validates the repository name early
        if args.command == "pr":
            return cmd_pr(args, gh_factory, osv_factory)
        if args.command == "map":
            return cmd_map(args, gh_factory)
        if args.command == "report":
            return cmd_report(args, gh_factory)
        return cmd_channels(args, gh_factory)
    except APIError as e:
        failed = True
        _pr_error(args, "github_error", e)
        if getattr(args, "soft_errors", False):
            # Advisory mode: GitHub being unavailable must not block anyone's pull request.
            print(f"::warning::kefil could not rate this pull request: {e}", file=sys.stderr)
            _write_summary(f"Kefil could not rate this pull request: {e}")
            _write_outputs(decision="ERROR", rating="", agent="")
            return 0
        print(f"kefil: {e}", file=sys.stderr)
        return 2
    except (CollectorError, ValueError, OSError) as e:
        failed = True
        _pr_error(args, "io_error" if isinstance(e, OSError) else "invalid_input", e)
        print(f"kefil: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        failed = True
        return 130
    except Exception as e:
        failed = True
        _pr_error(args, "internal_error", type(e).__name__)
        raise
    finally:
        status.finalize(outcome=None if failed or status.outcome == "working" else status.outcome, failed=failed)
        try:
            _write_summary(status.render())
        except OSError:
            print("::warning::Kefil process summary could not be written.", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
