"""Kefil external validation on AIDev (pull_request and repository tables).

Channel = (repository, agent). For each channel and a time window:
  closed   = PRs closed in the window
  merged   = closed PRs that were merged
  caught   = closed without merge (defect caught before main)
  escaped  = merged PRs later reverted (strict) or later fixed (broad)

PD defect = caught / closed, PD escape = escaped / merged.
Estimates use a Jeffreys prior Beta(0.5, 0.5); the escape rate also reports
its 95% upper bound. Channels with fewer than 30 closed PRs are not rated (NR).

Escape proxies (AIDev holds agent-authored PRs only, so human-authored
reverts and fixes are invisible and escapes are undercounted):
  strict: a later agent PR in the same repo whose title starts with "Revert"
          and names the earlier PR's number or quotes its title.
  broad:  strict, or a later agent PR within 30 days whose title starts with
          fix/hotfix/bugfix and whose title or body references "#<number>"
          of the earlier merged PR.
"""
import re
import sys
import pandas as pd
from scipy.stats import beta

MIN_RATED = 30
FIX_WINDOW_DAYS = 30
FIX_RE = re.compile(r"^\s*(fix|hotfix|bugfix)\b|^\s*(fix|hotfix)\(", re.I)
REVERT_RE = re.compile(r"^\s*revert\b", re.I)


def jeffreys(k, n):
    a, b = k + 0.5, n - k + 0.5
    return a / (a + b), beta.ppf(0.95, a, b)


def find_escapes(g):
    """g: one repository's agent PRs. Returns sets of escaped PR numbers."""
    g = g.sort_values("created_at")
    merged = g[g.merged_at.notna()]
    strict, broad = set(), set()
    reverts = g[g.title.fillna("").str.match(REVERT_RE)]
    fixes = g[g.title.fillna("").str.match(FIX_RE)]
    for _, m in merged.iterrows():
        num, title = m.number, (m.title or "").strip().lower()
        tag = f"#{num}"
        later_rev = reverts[reverts.created_at > m.merged_at]
        for _, r in later_rev.iterrows():
            rt = (r.title or "").lower()
            rb = (r.body or "").lower()
            if re.search(rf"#{num}\b", rt) or re.search(rf"#{num}\b", rb) or (len(title) >= 15 and title[:40] in rt):
                strict.add(num)
                break
        if num in strict:
            continue
        later_fix = fixes[(fixes.created_at > m.merged_at) &
                          (fixes.created_at <= m.merged_at + pd.Timedelta(days=FIX_WINDOW_DAYS))]
        for _, f in later_fix.iterrows():
            txt = f"{f.title or ''} {f.body or ''}"
            if re.search(rf"#{num}\b", txt):
                broad.add(num)
                break
    return strict, strict | broad


def main(window_start, window_end):
    cols = ["id", "number", "title", "body", "agent", "user", "state",
            "created_at", "closed_at", "merged_at", "repo_id"]
    pr = pd.read_parquet("pull_request.parquet", columns=cols)
    for c in ["created_at", "closed_at", "merged_at"]:
        pr[c] = pd.to_datetime(pr[c], utc=True, errors="coerce")
    repo = pd.read_parquet("repository.parquet")
    ws, we = pd.Timestamp(window_start, tz="UTC"), pd.Timestamp(window_end, tz="UTC")

    # Candidate repos: enough closed agent PRs in the window to possibly rate.
    inwin = pr[(pr.closed_at >= ws) & (pr.closed_at < we)]
    cand = inwin.groupby("repo_id").size()
    cand = set(cand[cand >= MIN_RATED].index)

    rows = []
    for rid, g in pr[pr.repo_id.isin(cand)].groupby("repo_id"):
        strict, broad = find_escapes(g)
        authors = g.user.nunique()
        w = g[(g.closed_at >= ws) & (g.closed_at < we)]
        for agent, c in w.groupby("agent"):
            closed = len(c)
            merged_nums = set(c[c.merged_at.notna()].number)
            merged = len(merged_nums)
            caught = closed - merged
            esc_s = len(merged_nums & strict)
            esc_b = len(merged_nums & broad)
            pdd, _ = jeffreys(caught, closed)
            pes, pes_up = jeffreys(esc_s, merged) if merged else (float("nan"), float("nan"))
            peb, peb_up = jeffreys(esc_b, merged) if merged else (float("nan"), float("nan"))
            rows.append(dict(repo_id=rid, agent=agent, authors=authors, closed=closed,
                             merged=merged, caught=caught, esc_strict=esc_s, esc_broad=esc_b,
                             pd_defect=pdd, pd_escape_strict=pes, pd_escape_strict_up95=pes_up,
                             pd_escape_broad=peb, pd_escape_broad_up95=peb_up,
                             rated=closed >= MIN_RATED))
    out = pd.DataFrame(rows).merge(repo, left_on="repo_id", right_on="id", how="left")
    out.to_csv("channels.csv", index=False)
    return out


if __name__ == "__main__":
    ws = sys.argv[1] if len(sys.argv) > 1 else "2026-01-01"
    we = sys.argv[2] if len(sys.argv) > 2 else "2026-04-01"
    out = main(ws, we)
    print(len(out), "channels;", out.rated.sum(), "rated")
