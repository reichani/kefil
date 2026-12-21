# Provisional tier: a grade from 10 closed pull requests, decisions from 30

**Status: proposal under test, 21 December 2026. Off by default.** Nothing here changes what Kefil decides today: `MIN_RATED` stays 30, `evaluate_pr` is unchanged, and every channel below 30 mature closed pull requests still gets HUMAN_REVIEW_REQUIRED and no rating ([RISK-ENGINE.md](RISK-ENGINE.md)). The rule below is a hypothesis. It is tested in the January 2027 time-ordered test with the pre-registered plan at the end of this document, and is switched on by default only if that test supports it. Why it exists: [decisions/0001-rating-eligibility.md](decisions/0001-rating-eligibility.md). Türkçe özet: [PROVISIONAL-TIER.tr.md](PROVISIONAL-TIER.tr.md).

## The rule

| Mature closed pull requests of the channel | What Kefil shows | Decision |
|---|---|---|
| 0 to 9 | Early signal from the first closure ([#38](https://github.com/reichani/kefil/pull/38)), unchanged | HUMAN_REVIEW_REQUIRED |
| 10 to 29, tier on | Early signal, plus a **provisional grade** (AAA to D) with the 95% upper bound behind it | HUMAN_REVIEW_REQUIRED; with escalation on, STRICT_HUMAN_GATE when the provisional grade is BB, B, C or D |
| 30 and more | Rating, as today | By rating, as today |

The provisional grade uses the same formula as a rating ([RISK-ENGINE.md](RISK-ENGINE.md#pull-request-layer)): PD fail 95% upper bound × EAD × LGD, on the same mature counts (hold-back excluded, the pull request under review excluded from its own history). Only the minimum count differs. A channel that fails a measured data-sufficiency check gets no provisional grade, for the same reason it gets no rating: missing information makes an agent look safer than it is.

## What it never does

- It never lightens review. A provisional AAA or AA still means a person reads every change; LIGHT_REVIEW and STANDARD_REVIEW exist only from 30.
- It never changes BLOCK. R4 paths and critical vulnerabilities (CVSS 9.0 and above) block exactly as today.
- It never changes the rating, the `rating` output (`NR` below 30), the rating bands or the data-sufficiency gates.
- It can only tighten: with escalation on, a low provisional grade raises HUMAN_REVIEW_REQUIRED to STRICT_HUMAN_GATE. With `fail-on: strict`, that can fail a check that would otherwise pass. With `fail-on: never` (the advisory default) it only changes the words of the comment.

## How wide the uncertainty is

The 95% upper bound of PD fail (Jeffreys, from `src/risk_engine.py`; locked in `tests/test_provisional.py`):

| Failures observed | 10 closed | 20 closed | 30 closed |
|---:|---:|---:|---:|
| 0 | 17.1% | 9.0% | 6.2% |
| 1 | 33.1% | 18.0% | 12.3% |
| 2 | 45.2% | 25.0% | 17.3% |

At 10 a single failure almost doubles the bound. What that does to the grade depends on the change, because the bound is multiplied by size and path severity. Grades the engine formula gives (failures 0, 1, 2 at each count; at 30 this is the rating):

| Change | 10 closed | 20 closed | 30 closed |
|---|---|---|---|
| 1 documentation file, 20 lines | AAA, AAA, AA | AAA, AAA, AAA | AAA, AAA, AAA |
| 3 files in `src/` with a test, 80 lines | AA, A, BBB | AAA, AA, A | AAA, AA, AA |
| 6 files in `src/`, no test, 300 lines | A, BBB, BB | AA, A, BBB | AAA, AA, A |
| 10 files in `auth/`, no test, 600 lines | BBB, BB, B | A, BBB, BB | AA, A, BBB |

So at 10 small changes mostly get good provisional grades and large, sensitive changes after one or two failures get escalated. That is the intended reading: the tier is a way to aim attention, not to save it.

## Wording

Every place says "provisional" and says that it is not a rating.

- **PR comment and CI job summary** (implemented, same text in both): one line under the early signal.
  - en (12 mature PRs with one failure, a change of 3 files in `src/` with a test, 80 lines): `Provisional grade (trial, not a rating): **A**. 12 mature PRs, failures: 1; 95% upper bound of the failure rate 28.3%, expected loss 4.64%. 18 more mature PRs are needed for a final rating and review decision; until then a person reads every change.`
  - tr: `Geçici derece (deneme, derece değildir): **A**. 12 olgun PR, hata sayısı 1; hata oranı %95 üst sınırı %28.3, beklenen kayıp %4.64. Kesin derece ve inceleme kararı için 18 olgun PR daha gerekiyor; o zamana kadar her değişikliği bir kişi okur.`
  - with escalation: one more sentence, "Because the provisional grade is low, the decision is raised to a strict human gate." / "Geçici derece düşük olduğu için karar sıkı insan kontrolüne yükseltildi."
- **Weekly report** (designed, not implemented in this pull request): the provisional grade is per pull request, so the channel table gets no grade column. It gets one line per channel in the tier: "N pull requests escalated by the provisional grade this week" and the bound at the channel's current count.
- **Calculator**: unchanged until the tier is switched on by default.

## Alert fatigue

The tier adds no comment, no mention and no notification: the line is part of Kefil's existing comment, which is edited in place. A change of provisional grade between two runs is not announced. Escalation changes the decision word in the same comment and, under `fail-on: strict`, the check status. Kefil has no quiet comment mode today; if one is added, the provisional line follows it like the rest of the comment, and an escalation is the only part that should still show. The January test measures how many pull requests escalation would raise (M3 below); if the share is too high the escalation stays off.

## Configuration

| CLI | Default | Effect |
|---|---|---|
| `pr --provisional-from N` | `0` (off) | Provisional grade from N mature closed pull requests; N must be 1 to 29 |
| `pr --provisional-escalate` | off | Needs `--provisional-from`; raises HUMAN_REVIEW_REQUIRED to STRICT_HUMAN_GATE on a provisional BB or worse |

With both off the output is the same as before (`tests/test_provisional.py`). The GitHub Action gets matching inputs only if the test supports the tier; until then the tier is available from the CLI for the January replay and for trials.

## Consistency with what has been said outside the repository

The 30-pull-request rule has been described in external material (the Mozilla letter of intent, the IAPP pitch, posts). Those texts stay correct while this proposal is off: Kefil rates and decides from 30. They are not edited here. If the tier is later switched on, the accurate sentence is: "Kefil rates and sets review decisions from 30 closed pull requests. From 10 it shows a provisional grade that can only make review stricter." Until the test, the accurate sentence about the tier is: "A provisional grade from 10 closed pull requests is being tested against a pre-registered plan."

## Pre-registered hypothesis (January 2027 time-ordered test)

Written on 21 December 2026, before any time-ordered outcome has been computed. What had been seen before: the aggregate AIDev counts per channel (no order, [ELIGIBILITY_RESEARCH.md](../benchmarks/aidev/ELIGIBILITY_RESEARCH.md)), the random-partition Brier scores of [#39](https://github.com/reichani/kefil/pull/39), the no-channel baseline in [decisions/0001](decisions/0001-rating-eligibility.md) and the two own-repository backtests of [#49](https://github.com/reichani/kefil/pull/49). No chronological replay of AIDev has been run. This section is frozen by the commit that merges it; a later change is a deviation and is reported as one, with its reason, next to the results.

**Question.** For a channel with 10 to 29 mature closed pull requests, does the provisional grade carry enough information to be shown, and does escalation point at riskier pull requests without raising most of them?

**Data.**

- Primary, D1: the current AIDev release (Li, Zhang and Hassan, MSR 2026; CC BY 4.0), event tables with timestamps (pull requests, timeline, commits). The download date and SHA-256 of every table are recorded before the first outcome is computed. Tuning period: pull requests opened 24 December 2024 to 30 September 2025, used only for the baseline rate and to test the code. Evaluation period: opened 1 October 2025 to 28 February 2026. Units whose 30-day follow-up after merge ends after the data's last day are censored and left out.
- Descriptive, D2: this repository and the second own repository, with the full verified-default rules of [VERIFIED-DEFAULT.md](VERIFIED-DEFAULT.md). Too few events for a decision; reported only.

**Unit and point in time.** Each agent pull request P of channel c (agent × repository), at its opening time t. History H(t): c's pull requests closed in [t − 90 days, t − 7 days], with an escape counted only if the correction was merged before t. n = number of pull requests in H(t). Strata: S0 n = 1 to 9; S1 n = 10 to 19; S2 n = 20 to 29; S3 n ≥ 30.

**Outcome.** Fail = closed without merge, or merged and reverted within 30 days (rule V1 of VERIFIED-DEFAULT.md: GitHub's revert record or a revert of P's commits). Sensitivity outcomes, reported but not used for the decision: the broad proxy of ELIGIBILITY_RESEARCH.md, and caught only.

**Predictions.** Jeffreys posterior mean of PD fail from H(t) (for calibration); the provisional grade of P from H(t) and P's own files (for escalation). Baseline B0: the pooled fail rate of all channels in the tuning period, one number, fixed before evaluation.

**Metrics.**

| ID | Metric | Stratum |
|---|---|---|
| M1 | Brier skill score of the Jeffreys mean against B0: 1 − Brier / Brier(B0) | S1 (decides), S0, S2, S3 (reported) |
| M2 | Escalation lift: fail rate of pull requests graded BB to D, divided by the fail rate of the rest | S1 (decides), S2 (reported) |
| M3 | Escalation share: pull requests graded BB to D, over all | S1 |
| M4 | Fail rate of provisional AAA/AA in S1 next to rated AAA/AA in S3 | reported only |

Intervals: bootstrap over repositories (whole repositories resampled), 2,000 resamples, seed 20270113, 95% percentile intervals. Minimum sample: at least 200 pull requests in S1 from at least 30 repositories, with at least 20 fails. Below that the result is inconclusive.

**Decision rule.**

1. Show the provisional grade by default from 10 only if, in S1, the lower bound of M1 is above 0.
2. If rule 1 fails in S1 but holds in S2, propose 20 instead of 10.
3. Switch escalation on by default only if rule 1 or 2 holds, the lower bound of M2 is above 1, and M3 is at most 30%.
4. If neither 1 nor 2 holds, or the sample is inconclusive, the tier stays off and the null result is published.
5. Under no outcome does this test change `MIN_RATED`, lighten any review below 30 or change BLOCK. M4 is input for any later proposal to lighten review, which needs its own pull request, human adjudication and two consenting pilots ([ELIGIBILITY_RESEARCH.md](../benchmarks/aidev/ELIGIBILITY_RESEARCH.md#next-stage-validation-protocol-proposed-freeze-before-collecting-labels)).

The 30% workload cap and the minimum sample are proposals; the maintainer approves or changes them by merging this pull request, before any data is read.

**Owners.** Analysis: Claude (development agent). Thresholds, freeze and the decision to switch on: the maintainer. Results enter the repository as aggregate tables only.

## Decisions for the maintainer

| Decision | Owner | When |
|---|---|---|
| Accept the design and freeze the hypothesis by merging | Maintainer | before the January test starts (Faz 2 of the pilot plan, from 13 January 2027) |
| Approve the 30% escalation cap and the minimum sample, or change them | Maintainer | same merge |
| Switch the tier on by default, at 10, 20, or not at all | Maintainer | after the test, by the decision rule above |
| Action inputs and weekly report line | Claude, in a separate pull request | only if the tier is switched on |
