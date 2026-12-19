# SPDX-License-Identifier: Apache-2.0
"""Research-only sample-size sensitivity on the published aggregate AIDev CSV.

This is exchangeable random partitioning of channel counts, NOT a temporal
backtest and NOT validation of true defects. It changes no risk-engine policy.
Run from any directory: python benchmarks/aidev/eligibility_resampling.py.
"""
from __future__ import annotations

import csv
import functools
import hashlib
import json
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from risk_engine import jeffreys  # noqa: E402

FIT_SIZES = (1, 3, 5, 10, 20, 30, 60)
HOLDOUT = 30
REPEATS = 20
SEED = 20261219
PROXIES = ("caught", "strict", "broad")


@functools.lru_cache(maxsize=None)
def posterior(n: int, k: int):
    est = jeffreys(k, n)
    # Posterior predictive quantile for a fresh HOLDOUT trials, including
    # their sampling variation; do not compare a noisy held-out rate to a
    # credible bound for the latent probability and call it coverage.
    a, b = k + .5, n - k + .5
    def lb(x, y):
        return math.lgamma(x) + math.lgamma(y) - math.lgamma(x + y)
    cumulative = 0.
    limit = HOLDOUT
    for j in range(HOLDOUT + 1):
        cumulative += math.comb(HOLDOUT, j) * math.exp(lb(a + j, b + HOLDOUT - j) - lb(a, b))
        if cumulative >= .95:
            limit = j
            break
    return est.mean, est.upper95, limit


def load_channels(path):
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    rows.sort(key=lambda r: r["channel"])
    if len({r["channel"] for r in rows}) != len(rows):
        raise ValueError("duplicate channel")
    for r in rows:
        for key in ("closed", "merged", "caught", "esc_strict", "esc_broad"):
            r[key] = int(r[key])
        if not (r["closed"] == r["merged"] + r["caught"] and
                0 <= r["esc_strict"] <= r["esc_broad"] <= r["merged"] and r["caught"] >= 0):
            raise ValueError(f"invalid channel counts: {r['channel']}")
    return rows


def resample(channels, max_fit):
    sizes = [n for n in FIT_SIZES if n <= max_fit]
    cohort = [r for r in channels if r["closed"] >= max_fit + HOLDOUT]
    if not cohort:
        raise ValueError("empty fixed cohort")
    records = {(proxy, n): [] for proxy in PROXIES for n in sizes}
    rng = random.Random(SEED)
    for r in cohort:
        totals = {"caught": r["caught"], "strict": r["caught"] + r["esc_strict"],
                  "broad": r["caught"] + r["esc_broad"]}
        for _ in range(REPEATS):
            # Random ranks encode exchangeable binary outcomes, nesting the
            # same partitions across sizes and proxies. No event ordering is
            # present in the source and none is inferred.
            order = rng.sample(range(r["closed"]), max_fit + HOLDOUT)
            for proxy, count in totals.items():
                observed = [i < count for i in order]
                f = sum(observed[max_fit:])
                for n in sizes:
                    k = sum(observed[:n])
                    p, upper, limit = posterior(n, k)
                    brier = (f * (1 - p)**2 + (HOLDOUT - f) * p**2) / HOLDOUT
                    logloss = -(f * math.log(p) + (HOLDOUT - f) * math.log1p(-p)) / HOLDOUT
                    records[proxy, n].append((brier, logloss, p, f/HOLDOUT, upper, f > limit))
    metrics = []
    for (proxy, n), outcomes in records.items():
        means = [statistics.fmean(col) for col in zip(*outcomes)]
        metrics.append({"proxy": proxy, "fit_prs": n, "channels": len(cohort),
                        "random_splits": len(outcomes), "brier": round(means[0], 6),
                        "log_loss": round(means[1], 6), "mean_prediction": round(means[2], 6),
                        "mean_holdout_rate": round(means[3], 6),
                        "median_pd_upper95": round(statistics.median(x[4] for x in outcomes), 6),
                        "predictive_upper95_exceeded": round(means[5], 6),
                        "upper95_at_most_10pct": round(statistics.fmean(x[4] <= .10 for x in outcomes), 6)})
    composition = {a: sum(r["agent"] == a for r in cohort) for a in sorted({r["agent"] for r in cohort})}
    return {"max_fit_prs": max_fit, "holdout_prs": HOLDOUT, "cohort_channels": len(cohort),
            "agent_composition": composition, "metrics": metrics}


def analyze(path):
    channels = load_channels(path)
    return {"research_only": True, "source_file": path.name,
            "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "channels": len(channels), "total_closed": sum(r["closed"] for r in channels),
            "seed": SEED, "repeats_per_channel": REPEATS,
            "volume_coverage": [{"fit_prs": n, "channels": sum(r["closed"] >= n for r in channels)} for n in FIT_SIZES],
            "zero_observed": [{"fit_prs": n, "jeffreys_upper95": round(posterior(n, 0)[1], 6),
                               "exact_one_sided_binomial_upper95": round(1 - .05**(1/n), 6)} for n in FIT_SIZES],
            "primary": resample(channels, 30), "sensitivity": resample(channels, 60)}


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("channels_2026Q1_anonymized.csv")
    print(json.dumps(analyze(path), indent=2, allow_nan=False))
