# SPDX-License-Identifier: Apache-2.0
"""Provisional grade between PROVISIONAL_FROM and MIN_RATED closed pull requests.

Proposal under test, off by default (docs/PROVISIONAL-TIER.md). Nothing here
changes evaluate_pr: the engine's decision, rating ("NR"), thresholds, blocks
and data-sufficiency gates stay as they are. With the tier switched on, a
channel with at least `from_closed` and fewer than MIN_RATED mature closed pull
requests gets a provisional grade, computed with the same formula as a rating
(PD fail 95% upper bound x EAD x LGD). The grade can only tighten review:

  - it never turns HUMAN_REVIEW_REQUIRED into a lighter decision;
  - with `escalate`, a provisional BB, B, C or D turns HUMAN_REVIEW_REQUIRED
    into STRICT_HUMAN_GATE; BLOCK is never changed.

Standard library only.
"""
from __future__ import annotations

from dataclasses import dataclass

from risk_engine import (DEFAULT_PATH_CLASSES, MIN_RATED, ChannelHistory, DataQuality, PullRequestChange,
                         PullRequestRating, data_gaps, exposure, jeffreys, path_class, rating_for)

OFF = 0                         # default: no provisional grade anywhere
PROPOSED_FROM = 10              # the value under test (docs/PROVISIONAL-TIER.md)
ESCALATING_GRADES = ("BB", "B", "C", "D")


@dataclass(frozen=True)
class ProvisionalGrade:
    grade: str                  # AAA to D, always shown with the word provisional
    closed: int                 # mature closed pull requests behind it
    failures: int               # caught + escaped
    pd_fail_upper95: float
    expected_loss: float
    escalates: bool             # BB or worse
    needed_for_final: int       # more mature closed pull requests until MIN_RATED


def provisional_grade(history: ChannelHistory, change: PullRequestChange, from_closed: int = OFF,
                      quality: DataQuality | None = None, classes=DEFAULT_PATH_CLASSES) -> ProvisionalGrade | None:
    """The provisional grade, or None when the tier is off or does not apply.

    It does not apply when the tier is off (from_closed <= 0), below from_closed,
    at or above MIN_RATED (the engine rates), or when a measured data-sufficiency
    check fails: missing information makes an agent look safer, so a gap that
    stops a rating also stops a provisional grade.
    """
    if from_closed <= 0 or from_closed >= MIN_RATED:
        return None
    if not from_closed <= history.closed < MIN_RATED or data_gaps(quality):
        return None
    failures = history.caught + history.escaped
    upper = jeffreys(failures, history.closed).upper95
    _, lgd = path_class(change.files, classes)
    el = upper * exposure(change) * lgd
    grade = rating_for(el)
    return ProvisionalGrade(grade, history.closed, failures, upper, el, grade in ESCALATING_GRADES,
                            MIN_RATED - history.closed)


def effective_decision(result: PullRequestRating, grade: ProvisionalGrade | None, escalate: bool) -> str:
    """The engine's decision, tightened (never loosened) by an escalating provisional grade."""
    if escalate and grade is not None and grade.escalates and result.decision == "HUMAN_REVIEW_REQUIRED":
        return "STRICT_HUMAN_GATE"
    return result.decision


def describe(grade: ProvisionalGrade | None, lang: str, escalated: bool = False) -> str:
    """One line for the PR comment and the job summary; empty when there is no grade."""
    if grade is None:
        return ""
    up, el = grade.pd_fail_upper95, grade.expected_loss
    if lang == "tr":
        text = (f"Geçici derece (deneme, derece değildir): **{grade.grade}**. {grade.closed} olgun PR, "
                f"hata sayısı {grade.failures}; hata oranı %95 üst sınırı %{up*100:.1f}, beklenen kayıp %{el*100:.2f}. "
                f"Kesin derece ve inceleme kararı için {grade.needed_for_final} olgun PR daha gerekiyor; "
                f"o zamana kadar her değişikliği bir kişi okur.")
        if escalated:
            text += " Geçici derece düşük olduğu için karar sıkı insan kontrolüne yükseltildi."
        return text
    text = (f"Provisional grade (trial, not a rating): **{grade.grade}**. {grade.closed} mature PRs, "
            f"failures: {grade.failures}; 95% upper bound of the failure rate {up:.1%}, expected loss {el:.2%}. "
            f"{grade.needed_for_final} more mature PRs are needed for a final rating and review decision; "
            f"until then a person reads every change.")
    if escalated:
        text += " Because the provisional grade is low, the decision is raised to a strict human gate."
    return text
