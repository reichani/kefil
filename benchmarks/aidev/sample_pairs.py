"""Draw the two samples of the broad-proxy precision check (see PRECISION_PROTOCOL.md).

Run after `python aidev_pd.py 2026-01-01 2026-04-01`, in the same folder, with
pull_request.parquet, repository.parquet and the resulting channels.csv present.
Writes pairs_raw.csv (unlabelled). The published labels are in
precision_check_2026Q1.csv.
"""
import pandas as pd, re, random
from aidev_pd import find_escapes, FIX_RE, FIX_WINDOW_DAYS
d = pd.read_csv("channels.csv")
pr = pd.read_parquet("pull_request.parquet", columns=["number","title","body","agent","created_at","merged_at","repo_id"])
for c in ["created_at","merged_at"]: pr[c] = pd.to_datetime(pr[c], utc=True, errors="coerce")
repo = pd.read_parquet("repository.parquet")[["id","full_name"]].set_index("id").full_name

def pair(g, n):
    m = g[g.number == n].iloc[0]
    f = g[(g.title.fillna("").str.match(FIX_RE)) & (g.created_at > m.merged_at) & (g.created_at <= m.merged_at + pd.Timedelta(days=FIX_WINDOW_DAYS))].sort_values("created_at")
    f = f[f.apply(lambda x: re.search(rf"#{n}\b", f"{x.title or ''} {x.body or ''}") is not None, axis=1)].iloc[0]
    txt = f"{f.title or ''} {f.body or ''}"; i = re.search(rf"#{n}\b", txt).start()
    return dict(orig=int(n), orig_title=m.title, fix=int(f.number), fix_title=f.title,
                excerpt=txt[max(0,i-300):i+200].replace("\n"," "), orig_body=(m.body or "")[:600].replace("\n"," "))

# 1. replication (exact original procedure)
r = d[d.rated & (d.esc_broad > d.esc_strict)]
random.seed(7); rids = random.sample(list(r.repo_id.unique()), 12)
rows = []; k = 0
sub = pr[pr.repo_id.isin(rids)]
for rid, g in sub.groupby("repo_id"):
    s, b = find_escapes(g)
    for n in sorted(b - s)[:2]:
        k += 1; rows.append(dict(sample="replication", repo=repo.get(rid), repo_id=rid, **pair(g, n)))
        if k >= 20: break
    if k >= 20: break

# 2. population of broad-only escapes in rated channels (merged in window, per channel agent)
rated = d[d.rated]
ws, we = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-04-01", tz="UTC")
pr2 = pd.read_parquet("pull_request.parquet", columns=["number","agent","closed_at","merged_at","repo_id"])
for c in ["closed_at","merged_at"]: pr2[c] = pd.to_datetime(pr2[c], utc=True, errors="coerce")
pop = []
for rid, g in pr[pr.repo_id.isin(set(rated.repo_id))].groupby("repo_id"):
    s, b = find_escapes(g)
    only = b - s
    if not only: continue
    agents = set(rated[rated.repo_id == rid].agent)
    w = pr2[(pr2.repo_id == rid) & (pr2.closed_at >= ws) & (pr2.closed_at < we) & pr2.merged_at.notna() & pr2.agent.isin(agents)]
    for n in sorted(only & set(w.number)): pop.append((rid, int(n)))
pop.sort()
print("population", len(pop))
random.seed(20261208); pick = random.sample(pop, 50)
for rid, n in pick:
    g = pr[pr.repo_id == rid]
    rows.append(dict(sample="new", repo=repo.get(rid), repo_id=rid, **pair(g, n)))
out = pd.DataFrame(rows); out.to_csv("pairs_raw.csv", index=False)
print(out.groupby("sample").size())
