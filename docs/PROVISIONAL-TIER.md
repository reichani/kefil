# Provisional tier: a grade from 10 closed pull requests, decisions from 30

**Status: proposal under test, 21 December 2026. Off by default.** Nothing here changes what Kefil decides today: `MIN_RATED` stays 30, `evaluate_pr` is unchanged, and every channel below 30 mature closed pull requests still gets HUMAN_REVIEW_REQUIRED and no rating ([RISK-ENGINE.md](RISK-ENGINE.md)). The rule below is a hypothesis. It is tested with the pre-registered plan at the end of this document: a time-ordered replay from January 2027 and a sequential check that ends by 30 April 2027. It is switched on by default only if that plan supports it. Why it exists: [decisions/0001-rating-eligibility.md](decisions/0001-rating-eligibility.md). Türkçe özet: [PROVISIONAL-TIER.tr.md](PROVISIONAL-TIER.tr.md).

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

Written on 21 December 2026, before any time-ordered outcome has been computed; the sequential part was added the same day at the maintainer's request. What had been seen before: the aggregate AIDev counts per channel (no order, [ELIGIBILITY_RESEARCH.md](../benchmarks/aidev/ELIGIBILITY_RESEARCH.md)), the random-partition Brier scores of [#39](https://github.com/reichani/kefil/pull/39), the no-channel baseline in [decisions/0001](decisions/0001-rating-eligibility.md) and the two own-repository backtests of [#49](https://github.com/reichani/kefil/pull/49). No chronological replay of AIDev has been run. This section is frozen by the commit that merges it; a later change is a deviation and is reported as one, with its reason, next to the results.

**What is tested, and what is not.** Each agent's own figures already move with every closed pull request: the early signal, the provisional grade and, from 30, the rating are recomputed on every run. Nothing here slows that down. What is tested is the rule itself: whether a grade from 10 is informative enough to show, and whether escalating on a low grade points at riskier changes.

**Question.** For a channel with 10 to 29 mature closed pull requests: (E1) does the provisional estimate predict outcomes better than knowing nothing about the channel, and (E2) are pull requests graded BB or worse more likely to become verified defaults than the others?

**Unit and point in time.** Each agent pull request P of channel c (agent × repository), at its opening time t. History H(t): c's pull requests closed in [t − 90 days, t − 7 days], with an escape counted only if the correction was merged before t. n = number of pull requests in H(t). Strata: S0 n = 1 to 9; S1 n = 10 to 19; S2 n = 20 to 29; S3 n ≥ 30.

**Outcomes.**

- Fail (for E1): closed without merge, or merged and a verified default within 30 days.
- Verified default (for E2): the verified class of [VERIFIED-DEFAULT.md](VERIFIED-DEFAULT.md). On AIDev only rule V1 can be applied (GitHub's revert record, or a revert of P's commits), because the line-tracing rules need full clones; on Kefil's own repositories and pilots all verified rules apply.
- Sensitivity, reported but not used for decisions: the broad proxy of ELIGIBILITY_RESEARCH.md, and caught only.

**Data, named before freezing.** Three layers, in this order of authority. The long-term layer is a proposal; it does not exist yet.

| Layer | Source | Role in this test | Status |
|---|---|---|---|
| 1. Bridge | AIDev, current release (Li, Zhang and Hassan, MSR 2026; CC BY 4.0), event tables with timestamps, plus targeted human labels | Primary for E1. For E2, its events count only after a person confirms them (below) | Public data; labeller to be named by the maintainer |
| 2. Pool (proposed) | A federated pool of consenting pilot organizations, described under "Agent credit bureau" below | Adds E2 events as they are confirmed; becomes the primary source once it holds more confirmed defaults than layer 1 | Design only; needs its own pull request, consent terms and legal review |
| 3. Label check | [Merged While Red](https://github.com/bugrasitemkar/agent-pr-outcomes) (Sitemkar 2026; data CC BY 4.0): 2,211 merged agent pull requests in 571 repositories, 29 revert-or-fix events within 14 days, all audited by hand (label precision 62–76% by its README) | Not a source of events. Kefil's V1 rule is applied to it with the same 14-day window and compared with its audited labels; if V1's precision there is below 50%, every E2 result is reported as unreliable | Public data |

AIDev details: download date and SHA-256 of every table recorded before the first outcome is computed. Tuning period: opened 24 December 2024 to 30 September 2025 (baseline rate and code testing only). Evaluation period: opened 1 October 2025 to 28 February 2026; units whose 30-day follow-up runs past the data's end are censored. Merged While Red holds merged pull requests only, about 3.9 per repository on average, so few of its channels reach 10; that is why it checks labels and adds no events.

**What counts as a verified default in E2.** A unit counts toward the sequential test only when both hold: a verified rule of VERIFIED-DEFAULT.md matched (on AIDev, V1 only), and a person who did not write the rules confirmed it on the evidence, without seeing the unit's provisional grade. The source of each unit is recorded before it is reviewed. Unconfirmed V1 events are used only for the corrected rates below, never for the stopping rule.

**Targeted human labelling (layer 1).** A person does not review every case, only the ones where the proxy is most likely wrong: every V1 event in S1 (to confirm or reject it), and a stratified sample of S1 units without an event, sampled densely in the high-suspicion stratum H of [CAPTURE-QUALITY.md](CAPTURE-QUALITY.md) (Y2) and sparsely in the rest. Proxy rates on all of AIDev are then reported both raw and corrected with the precision and miss rate measured on that sample (Horvitz-Thompson weights, as in Y2). Corrected rates are reported next to raw ones, never in their place.

**E1: calibration, one fixed analysis.** All AIDev data exist at once, so E1 is computed once, after the code is tested on the tuning period. Metric M1: Brier skill score of the Jeffreys mean against B0 (the pooled fail rate of the tuning period, one number), 1 − Brier / Brier(B0), in S1 (decides), S0, S2, S3 (reported). Intervals: bootstrap over repositories, 2,000 resamples, seed 20270113, 95% percentile. Minimum sample: 200 pull requests in S1 from 30 repositories.

**E2: escalation, sequential.** Verified defaults are rare (2 in 238 mature pull requests in the second own repository, [#49](https://github.com/reichani/kefil/pull/49)), so E2 does not wait for a fixed count and does not look at the data whenever it likes. It follows a group-sequential design with a pre-written stopping rule, coded in [benchmarks/aidev/sequential_design.py](../benchmarks/aidev/sequential_design.py):

- Information: verified defaults (confirmed as above) among S1 pull requests, from layer 1 and, once it exists, layer 2, counted in the order they are confirmed. The source of each is recorded; results are also reported per source.
- Statistic at each look: z = log of the risk ratio of verified defaults, BB-or-worse against the rest, with 0.5 added to every cell, divided by its bootstrap standard error over repositories (2,000 resamples, seed 20270113).
- Looks after 5, 10, 15 and 20 verified defaults. Efficacy boundary (clearly better): z ≥ 4.333, 2.963, 2.359, 2.014. Futility (clearly worse, from the second look): z ≤ 0. Otherwise continue.
- Boundary method: Lan-DeMets alpha spending of O'Brien-Fleming type, one-sided false-positive rate 0.025 over the whole test (O'Brien and Fleming 1979; Lan and DeMets 1983). It was chosen because early looks with 5 or 10 events are very noisy: this spending keeps almost all of the error budget for the final look, so a stop after a few events needs overwhelming evidence, and stopping because the result "looks good" cannot inflate false positives. Futility is non-binding, so stopping for it cannot raise the false-positive rate. A Bayesian sequential rule was not chosen because it would need a prior for the risk ratio that cannot be justified from current data. `tests/test_sequential_design.py` checks by simulation that the boundaries spend 0.025.
- No stop for efficacy before 200 S1 pull requests from 30 repositories.
- Final decision at 20 verified defaults or on 30 April 2027, whichever comes first. With fewer than 10 verified defaults on that date the result is insufficient. With 10 or more, the boundary of the last completed look applies.

**Decision rule.**

1. Show the provisional grade by default from 10 only if, in S1, the lower bound of M1 is above 0.
2. If rule 1 fails in S1 but holds in S2, propose 20 instead of 10.
3. Switch escalation on by default only if rule 1 or 2 holds, E2 ends "clearly better", and pull requests graded BB or worse are at most 30% of S1 (M3).
4. If E2 ends "clearly worse" or "insufficient", escalation stays off. If neither rule 1 nor rule 2 holds, or E1 lacks its minimum sample, the tier stays off. Every result, including a null one, is published.
5. If the evidence is insufficient at the date cap, the 30-pull-request rule stays unchanged. Under no outcome does this test change `MIN_RATED`, lighten any review below 30 or change BLOCK. Lightening review needs its own pull request, human adjudication and two consenting pilots ([ELIGIBILITY_RESEARCH.md](../benchmarks/aidev/ELIGIBILITY_RESEARCH.md#next-stage-validation-protocol-proposed-freeze-before-collecting-labels)).

Also reported, not decisive: M4, the fail rate of provisional AAA/AA in S1 next to rated AAA/AA in S3.

**Owners.** Analysis: Claude (development agent). Thresholds, freeze and the decision to switch on: the maintainer. Results enter the repository as aggregate tables only.

## Agent credit bureau (proposal for the long term)

This is a proposed direction, not something Kefil does today. It turns validation from a one-time test into continuous monitoring, the way a credit bureau turns many lenders' repayment records into shared evidence.

- **How it would work.** Each pilot organization runs Kefil in its own repository, as today. Raw data never leaves it. With the explicit, written consent of its accountable person, it sends only an aggregate table per agent channel and window (closed, caught, verified, probable and proxy defaults, upper bounds) to a shared pool, as [DATA-BOUNDARY.md](DATA-BOUNDARY.md) already allows for approved aggregates. The data-boundary check proposed in [#48](https://github.com/reichani/kefil/pull/48) would run on every table before it is sent.
- **Champion and challenger.** On the pooled data the current rule (rating from 30) and the challenger (provisional grade from 10) are computed side by side, every quarter, as banks run a challenger model beside the production model before replacing it. A change of rule still needs a decision record; the pool supplies the evidence, it does not decide.
- **Why it lasts.** Every new installation adds evidence, so the method becomes more accurate as it spreads, and each pilot is both a user and a data partner.
- **Risks, stated plainly.** Who governs the pool and who may see what; personal data under KVKK and GDPR (an agent channel used by one person is that person's work record, see [#47](https://github.com/reichani/kefil/pull/47)); consent that can be withdrawn, with that organization's rows removed; small pools that let a member be recognized (no table is published until it combines enough organizations); and incentives to under-report defects. None of these is solved by this document.
- **What it needs before it exists.** Its own pull request with the pool's data schema and the data-boundary check, a consent template read by a lawyer, a governance note on who runs the pool, and at least two consenting pilots.
- **Decided 21 December 2026 (maintainer).** Who confirms defaults: on open data (AIDev and the 78 cases of #49), a paid independent labeller who did not write the rules and does not see the provisional grade; on a pilot's private data, the pilot's own reviewer, with the independent labeller re-checking a 20% sample inside the pilot. The labeller is not named yet. Where aggregates go: no new pool during pilot phase 3; only tables approved by each participant's responsible person enter this repository, as [DATA-BOUNDARY.md](DATA-BOUNDARY.md) already allows. A combined table is published only after at least three organizations consent in writing and a lawyer has read the consent terms; a third-party host is considered if volume grows. A private pool held by the maintainer is not planned, because it would make the maintainer the data controller. The kappa threshold for label agreement and the consent terms are still open.

## Decisions for the maintainer

| Decision | Owner | When |
|---|---|---|
| Accept the design and freeze the hypothesis by merging | Maintainer | before the January test starts (Faz 2 of the pilot plan, from 13 January 2027) |
| Approve the 30% escalation cap, the sample floor, the data layers and the sequential boundaries, or change them | Maintainer | same merge |
| Confirmation model for verified defaults: decided 21 December 2026 (independent labeller on open data; pilot reviewer plus a 20% independent re-check on private data). Name the labeller | Maintainer | labeller by 17 January 2027, before the first look |
| Agent credit bureau: pool policy decided 21 December 2026 (approved per-participant tables now; combined table after three consenting organizations and a legal reading). Consent terms and partner outreach still open | Maintainer decides; Claude drafts the pool schema, consent template and governance note; a lawyer reads the consent terms | consent terms by 10 January 2027; pool after two consenting pilots |
| Switch the tier on by default, at 10, 20, or not at all | Maintainer | after E1, and after E2 ends or on 30 April 2027, by the decision rule above |
| Action inputs and weekly report line | Claude, in a separate pull request | only if the tier is switched on |
