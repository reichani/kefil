# SPDX-License-Identifier: Apache-2.0
"""Point-in-time backtest of the verified default definition on one repository.

Reads a repository's pull requests and defect-labelled issues (GitHub REST API,
or files saved earlier), traces the lines each corrective pull request deletes
or rewrites back to the pull requests that wrote them (`git blame` in a local
clone), and prints aggregate counts and scores as JSON. Titles, descriptions,
diffs and pull-request numbers stay in memory and are never printed
(docs/DATA-BOUNDARY.md).

    python scripts/verified_default_backtest.py --repo owner/name --git-dir PATH
    python scripts/verified_default_backtest.py --repo owner/name --git-dir PATH --from-dir DIR

`--git-dir` must hold the full history of the default branch. `--from-dir`
reads pulls.jsonl, issues.jsonl and commits/<number>.txt (one sha per line)
instead of calling the API. The definition is in docs/VERIFIED-DEFAULT.md.
Nothing here changes how Kefil rates a channel.

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from agent_map import load_map_text                         # noqa: E402
from collector import GitHub, parse_author, parse_time      # noqa: E402
import verified_default as vd                               # noqa: E402

SKIP_PATHS = re.compile(r"(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|Cargo\.lock)$"
                        r"|\.min\.(js|css)$")
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@")


def _git(git_dir: str, *args: str) -> str:
    return subprocess.run(["git", "-C", git_dir, *args], check=True, capture_output=True,
                          text=True, errors="replace").stdout


def changed_old_lines(git_dir: str, base: str, head: str) -> dict[str, list[tuple[int, int]]]:
    """Line ranges of the base version that the change deletes or rewrites."""
    diff = _git(git_dir, "diff", "-U0", "--no-color", "--no-ext-diff", "-M", base, head)
    out: dict[str, list[tuple[int, int]]] = {}
    path = None
    for line in diff.splitlines():
        if line.startswith("--- "):
            path = None if line == "--- /dev/null" else line[6:] if line.startswith("--- a/") else None
        elif line.startswith("@@") and path and not SKIP_PATHS.search(path):
            m = HUNK.match(line)
            if m:
                start, count = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
                if count > 0:
                    out.setdefault(path, []).append((start, count))
    return out


def blamed_commits(git_dir: str, base: str, ranges: dict[str, list[tuple[int, int]]]) -> dict[str, int]:
    """Commit sha -> number of non-blank lines it last wrote, among the ranges (whitespace ignored)."""
    counts: dict[str, int] = {}
    for path, spans in ranges.items():
        args = ["blame", "-w", "--line-porcelain"]
        for start, count in spans:
            args += ["-L", f"{start},+{count}"]
        try:
            text = _git(git_dir, *args, base, "--", path)
        except subprocess.CalledProcessError:
            continue                     # file absent or binary at the base
        sha = None
        for line in text.splitlines():
            if re.match(r"^[0-9a-f]{40} ", line):
                sha = line[:40]
            elif line.startswith("\t") and sha:
                if line[1:].strip():
                    counts[sha] = counts.get(sha, 0) + 1
                sha = None
    return counts


def blame_for_fix(git_dir: str, merge_sha: str, sha_to_pr: dict[str, int], self_number: int,
                  stats: dict) -> dict[int, int]:
    try:
        parents = _git(git_dir, "rev-list", "--parents", "-n", "1", merge_sha).split()
    except subprocess.CalledProcessError:
        stats["fix_commit_missing"] += 1
        return {}
    if len(parents) < 2:
        stats["fix_commit_root"] += 1
        return {}
    base = parents[1]
    counts = blamed_commits(git_dir, base, changed_old_lines(git_dir, base, merge_sha))
    if not counts:
        stats["fixes_without_rewritten_lines"] += 1
        return {}
    by_pr: dict[int, int] = {}
    for sha, k in counts.items():
        n = sha_to_pr.get(sha)
        if n is None:
            stats["blamed_lines_without_pr"] += k
            continue
        stats["blamed_lines_with_pr"] += k
        if n != self_number:
            by_pr[n] = by_pr.get(n, 0) + k
    return by_pr


def load(args) -> tuple[list[dict], list[dict], dict[int, list[str]], str | None]:
    if args.from_dir:
        with open(os.path.join(args.from_dir, "pulls.jsonl"), encoding="utf-8") as f:
            pulls = [json.loads(l) for l in f if l.strip()]
        issues_path = os.path.join(args.from_dir, "issues.jsonl")
        issues = []
        if os.path.exists(issues_path):
            with open(issues_path, encoding="utf-8") as f:
                issues = [json.loads(l) for l in f if l.strip()]
        commits = {}
        cdir = os.path.join(args.from_dir, "commits")
        for p in pulls:
            fn = os.path.join(cdir, f"{p['number']}.txt")
            if os.path.exists(fn):
                with open(fn, encoding="utf-8") as f:
                    commits[int(p["number"])] = [l.strip() for l in f if l.strip()]
        map_text = None
        mp = os.path.join(args.git_dir, ".github", "kefil-map.json")
        if os.path.exists(mp):
            with open(mp, encoding="utf-8") as f:
                map_text = f.read()
        return pulls, issues, commits, map_text
    gh = GitHub(args.repo)
    pulls = []
    for state in ("closed",):
        for page in range(1, 101):
            batch = gh._request("GET", f"/repos/{args.repo}/pulls",
                                {"state": state, "per_page": 100, "page": page})
            pulls += batch or []
            if not batch or len(batch) < 100:
                break
    issues = []
    for page in range(1, 51):
        batch = gh._request("GET", f"/repos/{args.repo}/issues", {"state": "all", "per_page": 100, "page": page})
        issues += [i for i in batch or [] if not i.get("pull_request")]
        if not batch or len(batch) < 100:
            break
    commits = {}
    for p in pulls:
        if p.get("merged_at"):
            shas = []
            for page in range(1, 4):
                batch = gh._request("GET", f"/repos/{args.repo}/pulls/{int(p['number'])}/commits",
                                    {"per_page": 100, "page": page})
                shas += [c["sha"] for c in batch or []]
                if not batch or len(batch) < 100:
                    break
            commits[int(p["number"])] = shas
    return pulls, issues, commits, gh.repo_file(".github/kefil-map.json")


def build(args):
    """Normalised pull requests, traced lines, defect issues and tracing statistics."""
    pulls, issues, commits, map_text = load(args)
    agent_map = load_map_text(map_text) if map_text else None
    # Units are pull requests into the default branch. Pull requests into other
    # branches (a release branch, say) re-carry commits already counted and are
    # left out; their number is reported.
    other_base = [p for p in pulls if ((p.get("base") or {}).get("ref") or args.default_branch) != args.default_branch]
    pulls = [p for p in pulls if p not in other_base]
    # A commit belongs to the earliest merged pull request that carried it.
    pulls.sort(key=lambda p: (p.get("merged_at") is None, p.get("merged_at") or "", int(p["number"])))
    sha_to_pr: dict[str, int] = {}
    prs = []
    for p in pulls:
        n = int(p["number"])
        merge_sha = p.get("merge_commit_sha") if p.get("merged_at") else None
        shas = list(commits.get(n, []))
        if merge_sha:
            shas.append(merge_sha)
        for s in shas:
            sha_to_pr.setdefault(s, n)
        branch = (p.get("head") or {}).get("ref") or ""
        user = p.get("user") or {}
        labels = [l["name"] if isinstance(l, dict) else str(l) for l in p.get("labels") or []]
        agent, human = parse_author(p.get("body"), labels)
        if agent is None and not human and agent_map is not None:
            agent, how = agent_map.resolve(branch, user.get("login") if user.get("type") == "Bot" else None)
        if agent is not None and agent_map is not None:
            agent = agent_map.canonical(agent)
        prs.append({"number": n, "merged_at": parse_time(p.get("merged_at")), "title": p.get("title") or "",
                    "body": p.get("body") or "", "branch": branch, "commits": tuple(shas),
                    "merge_sha": merge_sha, "agent": agent})

    defect_issues = vd.defect_issue_numbers(issues, args.defect_labels)
    stats = {"fix_candidates": 0, "fix_commit_missing": 0, "fix_commit_root": 0,
             "fixes_without_rewritten_lines": 0, "blamed_lines_with_pr": 0, "blamed_lines_without_pr": 0}
    blame: dict[int, dict[int, int]] = {}
    for p in prs:
        if p["merged_at"] is None or not p["merge_sha"]:
            continue
        sig = vd.read_signals(p, defect_issues, args.repo)
        if not (sig.corrective or sig.named_fix):
            continue
        stats["fix_candidates"] += 1
        blame[p["number"]] = blame_for_fix(args.git_dir, p["merge_sha"], sha_to_pr, p["number"], stats)

    return prs, blame, defect_issues, stats, len(other_base)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", required=True, help="owner/name")
    ap.add_argument("--git-dir", required=True, help="local clone with full default-branch history")
    ap.add_argument("--from-dir", help="read saved pulls.jsonl, issues.jsonl, commits/ instead of the API")
    ap.add_argument("--window", type=int, action="append", help="observation window in days (repeatable)")
    ap.add_argument("--defect-labels", default=vd.DEFAULT_DEFECT_LABELS, help="regex for defect issue labels")
    ap.add_argument("--label", default=None, help="neutral label printed instead of the repository name")
    ap.add_argument("--as-of", help="ISO time; default: the last merge")
    ap.add_argument("--default-branch", default="main", help="branch whose pull requests are the units")
    args = ap.parse_args(argv)
    windows = args.window or [vd.DEFAULT_WINDOW_DAYS]

    prs, blame, defect_issues, stats, other_base = build(args)
    merged = [p for p in prs if p["merged_at"]]
    as_of = parse_time(args.as_of) if args.as_of else max(p["merged_at"] for p in merged)
    channels = sorted({p["agent"] for p in merged if p["agent"]},
                      key=lambda a: -sum(p["agent"] == a for p in merged))
    neutral = {a: f"channel-{i + 1}" for i, a in enumerate(channels)}
    result = {
        "repository": args.label or args.repo,
        "as_of": as_of.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "merged_pull_requests": len(merged),
        "first_merge": min(p["merged_at"] for p in merged).strftime("%Y-%m-%d"),
        "pull_requests_into_other_branches_left_out": other_base,
        "defect_labelled_issues": len(defect_issues),
        "line_tracing": stats,
        "windows": {},
    }
    for w in windows:
        res = {"all": vd.summary(prs, blame, defect_issues, as_of, w, args.repo),
               "backtest_pooled": vd.backtest(prs, blame, defect_issues, as_of, w, repo=args.repo),
               "backtest_by_channel": vd.backtest(prs, blame, defect_issues, as_of, w, repo=args.repo,
                                                  by_channel=True),
               "channels": {}}
        out = vd.classify(prs, blame, defect_issues, as_of, w, args.repo)
        proxy = vd.proxy_escapes(prs, as_of, args.repo)
        for a in channels:
            # Evidence may come from any pull request; the counts are of this channel's units.
            mat = [out[p["number"]] for p in merged if p["agent"] == a and out[p["number"]].matured]
            res["channels"][neutral[a]] = {
                "merged": sum(p["agent"] == a for p in merged), "matured": len(mat),
                "proxy_defaults": sum(o.number in proxy for o in mat),
                "verified_defaults": sum(o.status == vd.VERIFIED for o in mat),
                "probable_defaults": sum(o.status == vd.PROBABLE for o in mat),
            }
        result["windows"][str(w)] = res
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
