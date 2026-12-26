# 0001. Rating eligibility: 30 closed pull requests, and a provisional tier from 10 under test

- **Status:** Proposed, 21 December 2026. Accepted when the maintainer merges the pull request that adds this file; the provisional tier itself stays off until the January 2027 test, whatever that merge decides.
- **Decision owner:** the maintainer. Analysis and drafting: Claude (development agent).
- **Applies to:** `MIN_RATED` in [`src/risk_engine.py`](../../src/risk_engine.py), the proposed `src/provisional.py`, and every document that states the 30 rule.

## Decision

1. The rating floor stays at 30 mature closed pull requests per agent channel. Ratings and review decisions (LIGHT_REVIEW to STRICT_HUMAN_GATE) are given only from 30.
2. A second tier is proposed and built switched off: from 10 to 29 mature closed pull requests, a **provisional grade** with its 95% upper bound, which can only make review stricter. Specification: [PROVISIONAL-TIER.md](../PROVISIONAL-TIER.md).
3. Whether the tier is switched on, at 10, at 20 or not at all, is decided by a time-ordered test whose hypothesis, metrics and decision rule were written down before the test ([PROVISIONAL-TIER.md, pre-registered hypothesis](../PROVISIONAL-TIER.md#pre-registered-hypothesis-january-2027-time-ordered-test)).
4. Each agent's own figures keep updating with every closed pull request. Only the validation of the rule is sequential: looks after every 5 verified defaults with a pre-written stopping rule (Lan-DeMets alpha spending of O'Brien-Fleming type, one-sided false-positive rate 0.025), a final decision at 20 verified defaults or on 30 April 2027, and the 30 rule unchanged if the evidence is insufficient by then. Data in three layers: AIDev with targeted human labels as a bridge, a proposed federated pool of consenting pilots (an "agent credit bureau") as the long-term source, and Merged While Red as a label check only. A default counts toward the stopping rule only after a person who did not write the rules confirms it ([PROVISIONAL-TIER.md](../PROVISIONAL-TIER.md#pre-registered-hypothesis-january-2027-time-ordered-test), [sequential_design.py](../../benchmarks/aidev/sequential_design.py)).

## History

### 6 December 2026: 30 as a starting value

The first engine commit set `MIN_RATED = 30`: "channels below 30 closed PRs are not rated" ([43ea9d6](https://github.com/reichani/kefil/commit/43ea9d61a00da59965ad6319ac832d88978e722f)). The same day the AIDev benchmark used the same floor ([81eeca4](https://github.com/reichani/kefil/commit/81eeca4daf56d97234b87a58d45c91f5493768d6), `benchmarks/aidev/aidev_pd.py`). No reason for the number was written down then. It was chosen as a conservative governance value, in the spirit of the low-default-portfolio practice of credit risk the engine follows: decide on the 95% upper bound, and do not rate an obligor without enough history. It was never derived from data.

### 19 December 2026: the reason written down, and an early signal from the first pull request

[#38](https://github.com/reichani/kefil/pull/38) ([6c017e1](https://github.com/reichani/kefil/commit/6c017e1af6d686fbb67126818fddfe59ab101cfd)) added the "Why 30?" paragraph to [RISK-ENGINE.md](../RISK-ENGINE.md#channel-layer): 30 is "a conservative starting governance threshold, not a mathematically necessary sample size or an empirically validated cutoff", to be reviewed after the first pilots. The same pull request made Kefil show an advisory early signal from the first closed pull request, without changing the floor or any decision.

### 19 December 2026: sample-size sensitivity on AIDev

[#39](https://github.com/reichani/kefil/pull/39) ([e171e5d](https://github.com/reichani/kefil/commit/e171e5d211bd5ec64268a2ca0b9d18118f9d1a41)) tested, on 549 AIDev channels with at least 60 closures, how well the Jeffreys mean from n fitted pull requests predicts 30 held-out outcomes ([ELIGIBILITY_RESEARCH.md](../../benchmarks/aidev/ELIGIBILITY_RESEARCH.md), broad proxy, Brier score, lower is better):

| Fitted pull requests | 1 | 3 | 5 | 10 | 20 | 30 |
|---|---:|---:|---:|---:|---:|---:|
| Brier score | 0.1930 | 0.1628 | 0.1525 | 0.1429 | 0.1370 | 0.1350 |

About 86% of the improvement from 1 to 30 is reached at 10, and about 97% at 20. The research states its own limits: a proxy outcome, random partitions, not a temporal test, and no permission to reduce review.

### 21 December 2026: what a review of that evidence added

A review of the evidence (three independent model reviewers, not people) added two findings that narrow what #39 can say.

- **A no-channel-data baseline.** Predicting every held-out outcome with one pooled rate (0.2428) gives a Brier score of 0.1714. The Jeffreys estimate from one pull request (0.1930) is worse than that; from three (0.1628) it is better. So channel data starts to pay at about 3 pull requests, not from the first one. Reproduce: `python benchmarks/aidev/baseline_check.py` ([baseline_check.py](../../benchmarks/aidev/baseline_check.py), checked by `tests/test_baseline_check.py`). The pooled rate is computed on the same channels it is scored on, which favours the baseline.
- **"No break at 30" is not a finding.** With exchangeable random partitions, the expected Brier score is a smooth function of the number of fitted pull requests by construction, so no break at 30, or anywhere, could have appeared. The smooth curve says nothing for or against 30.

The same review confirmed that no time-ordered test has been run, so a sentence that one is "under way" in outside material would be wrong.

### 21 December 2026: why a second tier, and why not a lower floor

The maintainer asked what lowering the floor to 10 would cost. The answer that led to this record:

- The uncertainty at 10 is wide. The 95% upper bound of PD fail with no failure is 17.1% at 10, 9.0% at 20 and 6.2% at 30; with one failure 33.1%, 18.0% and 12.3%; with two 45.2%, 25.0% and 17.3% (`jeffreys` in `src/risk_engine.py`; locked in `tests/test_provisional.py`). A rating at 10 would move a band with a single failure.
- Lowering `MIN_RATED` changes the code, the golden outputs, the documents and the test in [#45](https://github.com/reichani/kefil/pull/45) that asserts the floor is 30 (`tests/test_point_in_time_validation.py`).
- External material already describes the 30 rule.
- Most important: changing the threshold before a time-ordered test would read as tuning a threshold after looking at results, and would weaken the evidence chain.

A provisional grade gives the practical benefit at 10 (attention aimed at risky changes earlier) without changing any decision that relies on a rating: below 30 everything is still read by a person, and the grade can only make review stricter. The question whether 10 is enough is moved to a test that can answer it.

The maintainer then asked whether every defect should count as it comes, rather than waiting for a fixed number. For each agent it already does. For the validation of the rule, a fixed count of 20 verified defaults was replaced the same day with a sequential design, so that a clear answer can stop the test early and an unclear one cannot be read as success.

The maintainer then asked for a direction that lasts beyond one test. The proposal recorded the same day, as a proposal: an agent credit bureau, in which each pilot runs Kefil in its own repository, sends only consented aggregate counts to a shared pool, and the current and the candidate rule are compared side by side on that pool every quarter. Until the pool exists, AIDev with targeted human labels is the bridge. The governance, privacy and consent work this needs is listed in [PROVISIONAL-TIER.md](../PROVISIONAL-TIER.md#agent-credit-bureau-proposal-for-the-long-term); none of it is done yet.

### 21 December 2026: who confirms a default, and where aggregates go

Two questions the sequential design left open were decided by the maintainer the same day, after a comparison of options. A default counts as verified on open data (AIDev and the 78 cases of [#49](https://github.com/reichani/kefil/pull/49)) when a paid independent labeller, who did not write the rules and does not see the provisional grade, confirms it; on a pilot's private data the pilot's own reviewer confirms it and the independent labeller re-checks a 20% sample inside the pilot, because that data does not leave the organization. Other options weighed were model review only (today's state, which does not meet the human-labelling requirement of [CAPTURE-QUALITY.md](../CAPTURE-QUALITY.md)), the pilot's reviewer alone, cross-checks between pilots (ruled out by [DATA-BOUNDARY.md](../DATA-BOUNDARY.md) for private repositories) and an open call to the AIDev authors (kept as a side path). For aggregates, no new pool is built during pilot phase 3: only tables approved by each participant's responsible person enter this repository, as today; a combined table is published only after at least three organizations consent in writing and a lawyer has read the consent terms; a private pool held by the maintainer is not planned, because it would make the maintainer the data controller. The labeller is not named yet, the kappa threshold for agreement is not yet approved, and the consent terms are a skeleton awaiting a lawyer's reading.


## Evidence still missing

- A time-ordered replay on event timestamps (planned from January 2027 on AIDev, [PROVISIONAL-TIER.md](../PROVISIONAL-TIER.md#pre-registered-hypothesis-january-2027-time-ordered-test)).
- An outcome better than the proxy: the verified default definition of [#49](https://github.com/reichani/kefil/pull/49) (merged on 26 December 2026 as a shadow report; the engine still uses the proxy), with a human audit of its labels (the audit in [#50](https://github.com/reichani/kefil/pull/50), open, is by models, not people).
- Two consenting external pilots, required before any review is lightened ([ELIGIBILITY_RESEARCH.md](../../benchmarks/aidev/ELIGIBILITY_RESEARCH.md)).

## What would change this decision

- The pre-registered decision rule switches the tier on at 10 or 20, or leaves it off. If the evidence is insufficient on 30 April 2027, the tier stays off and the 30 rule stays as it is.
- Lowering `MIN_RATED` itself, or lightening review below 30, needs a new decision record with human-adjudicated outcomes and two pilots. This record does not authorize it.

## Consistency with external statements

Statements that Kefil rates from 30 closed pull requests stay true under this record. The accurate sentence about the tier, until the test, is: "A provisional grade from 10 closed pull requests is being tested against a pre-registered plan."
