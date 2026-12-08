# SPDX-License-Identifier: Apache-2.0
"""Write the blind labelling sheet for the human rater.

Reads precision_check_2026Q1.csv, drops the AI rater's label and rationale,
shuffles the rows with a fixed seed and writes precision_check_2026Q1_blind.csv.
See PRECISION_PROTOCOL.md, "Addendum: human and AI comparison". Standard library only.
"""
from __future__ import annotations

import csv
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "precision_check_2026Q1.csv")
DST = os.path.join(HERE, "precision_check_2026Q1_blind.csv")
KEEP = ["sample", "repo", "earlier_pr", "earlier_title", "later_pr", "later_title", "excerpt"]
SEED = 20261209


def main() -> None:
    with open(SRC, newline="", encoding="utf-8") as f:
        rows = [{k: r[k] for k in KEEP} for r in csv.DictReader(f)]
    random.Random(SEED).shuffle(rows)
    with open(DST, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["item"] + KEEP + ["label_human", "rationale_human"])
        w.writeheader()
        for i, r in enumerate(rows, 1):
            w.writerow({"item": i, **r, "label_human": "", "rationale_human": ""})


if __name__ == "__main__":
    main()
