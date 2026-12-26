# SPDX-License-Identifier: Apache-2.0
"""Research only: compare Jeffreys fits with a no-channel-data baseline.

Reads the same published aggregate CSV and the committed resampling JSON
(eligibility_resampling.py). For the fixed 549-channel cohort (at least 60
closures) the baseline predicts every held-out outcome with one pooled rate:
all failures (caught or broad escape) over all closures of the cohort. Under the
exchangeable random partition of eligibility_resampling.py, its expected Brier
score for a channel with observed rate r is r(1-p)^2 + (1-r)p^2, so no sampling
is needed. The pooled rate uses the same channels it is scored on, which favours
the baseline; this is an in-sample check, not a temporal test.

Run: python benchmarks/aidev/baseline_check.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COHORT_MIN = 60


def baseline(rows):
    cohort = [r for r in rows if int(r["closed"]) >= COHORT_MIN]
    closed = sum(int(r["closed"]) for r in cohort)
    events = sum(int(r["caught"]) + int(r["esc_broad"]) for r in cohort)
    pooled = events / closed
    rates = [(int(r["caught"]) + int(r["esc_broad"])) / int(r["closed"]) for r in cohort]
    brier = sum(r * (1 - pooled) ** 2 + (1 - r) * pooled ** 2 for r in rates) / len(rates)
    return len(cohort), pooled, brier


def main() -> int:
    with (HERE / "channels_2026Q1_anonymized.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    n, pooled, brier = baseline(rows)
    data = json.loads((HERE / "eligibility_resampling_2026Q1.json").read_text(encoding="utf-8"))
    fits = {m["fit_prs"]: m["brier"] for m in data["primary"]["metrics"] if m["proxy"] == "broad"}
    out = {"research_only": True, "cohort_channels": n, "pooled_rate": round(pooled, 4),
           "baseline_brier": round(brier, 4),
           "jeffreys_brier": {str(k): round(v, 4) for k, v in sorted(fits.items())},
           "first_fit_better_than_baseline": min((k for k, v in fits.items() if v < brier), default=None)}
    json.dump(out, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
