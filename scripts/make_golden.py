# SPDX-License-Identifier: Apache-2.0
"""Regenerate tests/golden/engine_outputs.json from the current risk engine.

Run this only when you intend to change what the engine computes, in the same
pull request that updates docs/RISK-ENGINE.md, and explain the change:

    python scripts/make_golden.py

tests/test_golden.py fails whenever the engine's constants or outputs drift
from the committed fixture, so every change to a number is visible in review.
Standard library only.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

import risk_engine as re_  # noqa: E402
from risk_engine import ChannelHistory, PullRequestChange  # noqa: E402

GOLDEN = os.path.join(ROOT, "tests", "golden", "engine_outputs.json")
DIGITS = 10

# Channel histories: (closed, caught, escaped). Covers the NR boundary,
# zero-event channels, weak and strong channels, and a large sample.
CHANNELS = [
    (0, 0, 0), (1, 0, 0), (29, 0, 0), (30, 0, 0), (30, 3, 1), (40, 1, 0),
    (40, 8, 4), (60, 6, 1), (100, 0, 0), (139, 13, 2), (200, 10, 1),
    (500, 0, 0), (1000, 250, 20),
]

# Changes: (label, files, lines changed, new dependency CVSS scores).
CHANGES = [
    ("docs_only", ["README.md"], 5, []),
    ("small_tested_src", ["src/utils/format.py", "tests/test_format.py"], 28, []),
    ("untested_src", ["src/core/engine.py"], 120, []),
    ("api_route", ["src/api/routes.py", "tests/test_routes.py"], 140, []),
    ("billing_refactor", ["billing/invoice.py"] + [f"src/core/c{i}.py" for i in range(11)], 480, []),
    ("auth_change", ["auth/oauth.py"] + [f"src/s{i}.py" for i in range(9)], 390, []),
    ("lockfile_only", ["package-lock.json"], 2000, []),
    ("huge_change", [f"app/m{i}.py" for i in range(30)], 9000, []),
    ("high_cvss_dependency", ["package.json"], 10, [8.9]),
    ("critical_cvss_dependency", ["package.json", "migrations/004_users.sql"], 110, [9.8]),
    ("workflow_edit", [".github/workflows/deploy.yml"], 12, []),
    ("env_file", ["config/.env"], 3, []),
    ("secret_path", ["deploy/secrets.yaml"], 3, []),
    ("codeowners_edit", [".github/CODEOWNERS"], 4, []),
    ("dependabot_edit", [".github/dependabot.yml"], 6, []),
    ("env_variant", ["config/.env.production"], 3, []),
    ("other_ci_config", [".gitlab-ci.yml"], 20, []),
    ("private_key", ["deploy/id_rsa"], 30, []),
    ("disguised_workflow_path", ["src/../.github//workflows/x.yml"], 5, []),
    ("turkish_password_file", ["config/\u015eIFRE.json"], 3, []),
    ("turkish_payment_folder", ["src/\u00f6deme/tahsilat.py"], 40, []),
    ("plain_password_file", ["config/passwords.txt"], 3, []),
    ("password_reset_code", ["src/sifre_sifirla.py"], 40, []),
]


# Data sufficiency: (label, history, quality fields). Fields left out are not measured.
QUALITY_CHANGE = (["src/utils/format.py", "tests/test_format.py"], 28, [])
QUALITY_CASES = [
    ("not_measured", (139, 13, 2), {}),
    ("all_sufficient", (139, 13, 2), {"window_days": 83, "units_total": 150, "units_attributed": 141,
                                      "fixes_total": 4, "fixes_linked": 3}),
    ("thresholds_exactly_met", (139, 13, 2), {"window_days": 60, "units_total": 15, "units_attributed": 12,
                                              "fixes_total": 2, "fixes_linked": 1}),
    ("short_window", (139, 13, 2), {"window_days": 45}),
    ("attribution_low", (139, 13, 2), {"units_total": 15, "units_attributed": 11}),
    ("causes_low", (139, 13, 2), {"fixes_total": 5, "fixes_linked": 2}),
    ("no_fixes_to_link", (139, 13, 2), {"fixes_total": 0, "fixes_linked": 0}),
    ("every_gap", (139, 13, 2), {"window_days": 30, "units_total": 100, "units_attributed": 62,
                                 "fixes_total": 4, "fixes_linked": 1}),
    ("too_few_and_a_gap", (20, 2, 0), {"units_total": 40, "units_attributed": 20}),
    ("gap_still_blocks_on_r4", (139, 13, 2), {"window_days": 30}),
]


def _r(x):
    return None if x is None else round(x, DIGITS)


def _estimate(e):
    if e is None:
        return None
    return {"events": e.events, "trials": e.trials, "mean": _r(e.mean), "upper95": _r(e.upper95)}


def constants() -> dict:
    return {
        "JEFFREYS_A": re_.JEFFREYS_A,
        "JEFFREYS_B": re_.JEFFREYS_B,
        "UPPER_QUANTILE": re_.UPPER_QUANTILE,
        "MIN_RATED": re_.MIN_RATED,
        "SIZE_REF_LINES": re_.SIZE_REF_LINES,
        "FILES_REF": re_.FILES_REF,
        "NO_TEST_PENALTY": re_.NO_TEST_PENALTY,
        "CRITICAL_CVSS": re_.CRITICAL_CVSS,
        "MIN_WINDOW_DAYS": re_.MIN_WINDOW_DAYS,
        "MIN_ATTRIBUTION_PCT": re_.MIN_ATTRIBUTION_PCT,
        "MIN_CAUSE_LINKED_PCT": re_.MIN_CAUSE_LINKED_PCT,
        "RATING_BANDS": [[None if u == float("inf") else u, r] for u, r in re_.RATING_BANDS],
        "DECISION_BY_RATING": dict(re_.DECISION_BY_RATING),
        "DEFAULT_PATH_CLASSES": [[n, lgd, list(p)] for n, lgd, p in re_.DEFAULT_PATH_CLASSES],
        "BLOCKING_CLASSES": sorted(re_.BLOCKING_CLASSES),
        "TEST_PATTERNS": list(re_.TEST_PATTERNS),
        "DOC_PATTERNS": list(re_.DOC_PATTERNS),
    }


def channel_outputs() -> list:
    out = []
    for closed, caught, escaped in CHANNELS:
        c = re_.rate_channel(ChannelHistory(closed, caught, escaped))
        out.append({
            "history": [closed, caught, escaped],
            "rated": c.rated,
            "pd_defect": _estimate(c.pd_defect),
            "pd_escape": _estimate(c.pd_escape),
            "pd_fail": _estimate(c.pd_fail),
        })
    return out


def pr_outputs() -> list:
    out = []
    for closed, caught, escaped in CHANNELS:
        for label, files, lines, cvss in CHANGES:
            r = re_.evaluate_pr(ChannelHistory(closed, caught, escaped),
                                PullRequestChange(files, lines, cvss))
            out.append({
                "history": [closed, caught, escaped],
                "change": label,
                "decision": r.decision,
                "rating": r.rating,
                "pd_fail_upper95": _r(r.pd_fail_upper95),
                "ead": _r(r.ead),
                "lgd": _r(r.lgd),
                "path_class": r.path_class,
                "expected_loss": _r(r.expected_loss),
                "reasons": list(r.reasons),
            })
    return out


def quality_change(label):
    if label == "gap_still_blocks_on_r4":
        return PullRequestChange([".github/workflows/deploy.yml"], 12, [])
    return PullRequestChange(*QUALITY_CHANGE)


def quality_outputs() -> list:
    out = []
    for label, (closed, caught, escaped), fields in QUALITY_CASES:
        h = ChannelHistory(closed, caught, escaped)
        q = re_.DataQuality(**fields)
        c = re_.rate_channel(h, q)
        r = re_.evaluate_pr(h, quality_change(label), quality=q)
        out.append({
            "case": label, "history": [closed, caught, escaped], "quality": fields,
            "rated": c.rated, "gaps": list(c.gaps),
            "decision": r.decision, "rating": r.rating,
            "expected_loss": _r(r.expected_loss), "reasons": list(r.reasons),
        })
    return out


def build() -> dict:
    return {
        "_comment": "Generated by scripts/make_golden.py. Do not edit by hand.",
        "digits": DIGITS,
        "constants": constants(),
        "channels": channel_outputs(),
        "pull_requests": pr_outputs(),
        "quality": quality_outputs(),
    }


def main() -> None:
    os.makedirs(os.path.dirname(GOLDEN), exist_ok=True)
    with open(GOLDEN, "w", encoding="utf-8", newline="\n") as f:
        json.dump(build(), f, indent=1, sort_keys=True)
        f.write("\n")
    print(f"wrote {os.path.relpath(GOLDEN, ROOT)}")


if __name__ == "__main__":
    main()
