# SPDX-License-Identifier: Apache-2.0
"""Pre-registered stopping rule for the provisional-tier validation (docs/PROVISIONAL-TIER.md).

Research only; nothing in the engine reads this. Group-sequential test with a
Lan-DeMets alpha-spending function of O'Brien-Fleming type, one-sided alpha 0.025,
looks after every 5 verified defaults, final look at 20 (information fraction
events / 20). The efficacy boundaries for the four planned looks were computed by
numerical recursion on the joint normal distribution of the look statistics and
agree with the published values for this design (4.333, 2.963, 2.359, 2.014);
tests/test_sequential_design.py checks by simulation that they spend 0.025.

References: O'Brien and Fleming (1979), Biometrics 35(3), 549-556;
Lan and DeMets (1983), Biometrika 70(3), 659-663.
"""
from __future__ import annotations

import math
from statistics import NormalDist

ALPHA = 0.025                 # one-sided false-positive rate, whole test
EVENTS_PER_LOOK = 5
EVENTS_FINAL = 20
EFFICACY_Z = (4.333, 2.963, 2.359, 2.014)   # looks at 5, 10, 15, 20 verified defaults
FUTILITY_Z = 0.0              # non-binding; checked from the second look on
MIN_UNITS = 200               # stratum-S1 pull requests before any stop for efficacy
MIN_REPOS = 30
MIN_EVENTS_AT_CAP = 10        # fewer verified defaults by the date cap: insufficient
DATE_CAP = "2027-04-30"


def spent(fraction: float) -> float:
    """Alpha spent up to an information fraction in (0, 1]."""
    f = min(max(fraction, 1e-12), 1.0)
    z = NormalDist().inv_cdf(1 - ALPHA / 2)
    return 2 - 2 * NormalDist().cdf(z / math.sqrt(f))


def decide(look: int, z: float, units: int, repos: int, at_cap: bool = False, events: int | None = None) -> str:
    """'better', 'worse', 'continue' or 'insufficient' at a planned look (1 to 4).

    better: z reaches the efficacy boundary and the sample floor is met.
    worse: from look 2 on, z at or below 0 (non-binding: stopping here cannot
    raise the false-positive rate). At the date cap with fewer than 10 events the
    result is insufficient. At the cap with 10 or more, the last planned boundary
    reached is used, which spends no more than the planned alpha.
    """
    if not 1 <= look <= len(EFFICACY_Z):
        raise ValueError("look must be 1 to 4")
    if at_cap and (events or 0) < MIN_EVENTS_AT_CAP:
        return "insufficient"
    if z >= EFFICACY_Z[look - 1] and units >= MIN_UNITS and repos >= MIN_REPOS:
        return "better"
    if look >= 2 and z <= FUTILITY_Z:
        return "worse"
    if look == len(EFFICACY_Z) or at_cap:
        return "insufficient"
    return "continue"
