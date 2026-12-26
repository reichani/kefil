# Rating eligibility: research and calibration (19 December 2026)

**Status: exploratory evidence and proposed validation protocol, not an approved change to `MIN_RATED`, the PD model, rating bands, hold-back, or human review.** The user can receive a provisional signal from the first closed PR; a rating is a separate governance decision.

## Research basis

1. Brown, Cai & DasGupta (2001), [Interval Estimation for a Binomial Proportion](https://doi.org/10.1214/ss/1009213286), *Statistical Science* 16(2), 101–133: recommend Wilson or equal-tailed Jeffreys intervals for small binomial samples. This supports small-sample estimation, not a fixed n=30, not the specific one-sided 95% cutoff, and not independence or correct defect labels in software data.
2. NIST, [Exact binomial](https://www.itl.nist.gov/div898/software/dataplot/refman2/auxillar/exacbino.htm): an alternative one-sided frequentist bound offers a useful sensitivity check. For zero detected events, the exact 95% upper bound is `1 - 0.05 ** (1/n)`. At n=30 it is 9.50%, versus the engine's 6.15% Jeffreys bound; at n=60, 4.87% versus 3.14%. Neither covers missed labels or proves trustworthiness. A 5% exact zero-event bound needs 59 independent opportunities with no event; this is an illustration, not a recommended universal gate.
3. Li, Zhang & Hassan (2026), [AIDev: Studying AI Coding Agents on GitHub](https://arxiv.org/abs/2602.09185), provides a large public multi-agent PR dataset. The exact local data version and limitations are documented in [README.md](README.md).
4. Pinna et al. (2026), [Comparing AI Coding Agents: A Task-Stratified Analysis of Pull Request Acceptance](https://arxiv.org/abs/2602.08915), preprint: task mix influences acceptance substantially (documentation 82.1%, features 66.1% in their study). Compare like tasks and risk classes, not pooled agent rankings.
5. Peralta et al. (2026), [Why Are Agentic Pull Requests Merged or Rejected?](https://arxiv.org/abs/2605.22534), preprint: among inspected rejected PRs, only 35.7% reflected clear agent failure; 31.2% reflected workflow constraints and 33.1% lacked observable rationale. This supports Kefil's existing [capture quality](../../docs/CAPTURE-QUALITY.md) distinction between closure and defect, not transferring the paper's percentages as a correction factor.
6. Takerngsaksiri, Duong & Barnett (2026), [Who Finishes the Job?](https://arxiv.org/abs/2609.26847), preprint: 6,774 merged agent PRs and 5,044 human PRs, with verified follow-up fix odds 1.62 times those of human PRs in that study. Merge alone is not evidence of correctness. The effect is an odds ratio, not an absolute defect rate or a Kefil validation.

## Executed aggregate sensitivity study

- Source: `channels_2026Q1_anonymized.csv`, pinned repository commit [`441fc45`](https://github.com/reichani/kefil/tree/441fc45d75e25d0d5a88071008f4231be9a55f5c/benchmarks/aidev), SHA-256 recorded in the output JSON. Source attribution/license: Li et al., AIDev, CC BY 4.0.
- 2,154 agent/repository channels, 129,632 closed PRs. These are aggregate counts, not chronological observations or adjudicated defects. No original source content is duplicated.
- Fixed primary cohort: 549 channels with at least 60 closures. For each channel, 20 deterministic random partitions (seed 20261219) of 30 fitting and 30 disjoint held-out outcome positions. Compare nested fits of 1, 3, 5, 10, 20 and 30 observations on the same held-out positions. Labels are represented only as counts (exchangeable binary outcomes), not actual PRs or timestamp order.
- Sensitivity cohort: 344 channels with at least 90 closures, comparing through 60 fitting observations. Cohorts favor high-volume channels and are predominantly Claude Code; they are not representative of all adopters. Do not treat repeated random partitions as independent channels or claim a significance test.
- Three operational proxies: closed without merge alone, closed without merge or strict linked escape, and closed without merge or broad linked escape. The broad escape proxy is subject to the previously documented noisy attribution and missing human fixes. All results are about **observed proxy outcomes**, not true PD.
- Brier score and log loss for the Jeffreys posterior mean predict the binary held-out proxy outcomes (lower is better). The 95% beta-binomial *predictive* upper count includes future sampling variation; the proportion of 30-unit held-out groups exceeding it is descriptive, not a validated frequentist coverage probability for the latent PD. The median posterior upper bound is recorded separately. A threshold of 10% used in the JSON is only illustrative, not a proposed review boundary.

| Fit PRs | Channels meeting volume threshold (all 2,154) | Broad-proxy Brier (549-channel cohort) | Predictive upper count exceeded |
|---:|---:|---:|---:|
| 1 | 2,154 (100.0%) | 0.1930 | 0.35% |
| 3 | 1,773 (82.3%) | 0.1628 | 0.88% |
| 5 | 1,638 (76.0%) | 0.1525 | 1.52% |
| 10 | 1,474 (68.4%) | 0.1429 | 2.44% |
| 20 | 1,297 (60.2%) | 0.1370 | 3.62% |
| 30 | 1,126 (52.3%) | 0.1350 | 3.82% |

In this random-partition experiment the early estimates carry information, and the average predictive error decreases smoothly; there is no discontinuity at 30. At 10 PRs the Brier improvement from the one-observation result is about 86% of the improvement seen at 30; 20 gives about 97%. This is **not** a temporal prediction claim, proof of equivalence, or permission to reduce review. A wide interval can have few exceedances simply because it is conservative. The 60-observation sensitivity cohort shows the same broad direction (Brier 0.1942, 0.1424, 0.1351, 0.1330 at 1, 10, 30, 60). See all proxies, cohorts and log loss in [eligibility_resampling_2026Q1.json](eligibility_resampling_2026Q1.json).

Reproduce: `python benchmarks/aidev/eligibility_resampling.py > /tmp/kefil-eligibility.json`. It uses the production Jeffreys implementation and Python's standard library. Compare against the committed JSON; no new network request or API key is required. The code is Apache-2.0; derived aggregate JSON is CC BY 4.0 with the AIDev attribution above.

## Next-stage validation protocol (proposed, freeze before collecting labels)

1. **Reference outcomes.** Keep policy-block/quitting/stale/duplicate/withdrawn separate from adjudicated defects. Record review catches (including fix-before-merge), merged defects requiring correction, severity, human involvement, and explicit unknowns. Use the [30-day reference maturity definition](../../docs/CAPTURE-QUALITY.md) and independently adjudicate samples. Include human-authored corrections and outside-GitHub incident evidence where consent permits. Never turn unknown into clean.
2. **Point-in-time historical replay.** Use event-level time stamps (raw AIDev tables for exploratory proxy replication, full repo/incident history for truth). For each agent/repo channel, compute features as of each PR opening, excluding that PR and any later information. Compare 1/3/5/10/20/30/60 *mature* observations and 7/14/30-day diagnostic hold-backs; evaluate future closures after full 30-day outcome follow-up. Exclude or mark right-censored cases, record aged-out PRs and drift due to model or task changes. Do not use random splitting as a substitute for chronology.
3. **Baselines and stratification.** Current fixed-30 gate; human-review-all; advisory Jeffreys from the first closure; a candidate dynamic evidence/uncertainty gate (shadow mode only). Compare by risk class, task type, repo, agent/model version, reviewer involvement and maturity. For pooled or hierarchical priors, tune on a previous period and different repositories; freeze parameters before held-out evaluation. Do not infer the performance of individual agents from pooled data.
4. **Metrics.** Report coverage of users/channels, calibration curves, Brier and log loss for the independently adjudicated defect outcome, posterior predictive coverage and sharpness, capture precision and recall, escaped-defect rate and severity by proposed review decision, false reassurance, human review workload and time to first useful signal. Report confidence intervals clustered by repository, cohort selection and missing-label sensitivity. Time-to-first-signal is not time-to-trust.
5. **Acceptance gate.** Two consenting pilots and independent human adjudication/review as in capture-quality protocol. Agree harm/workload tolerances and non-inferiority margin *before* testing; review decision boundaries with the maintainer; forbid any relaxation for critical changes on volume alone. A PR with evidence and explicit human approval is required for any policy change. Until then, show early signals as advisory, retain the current 30-mature-PR floor and existing mandatory human/review blocks.

## Conclusion

The evidence supports measuring immediately and continuously, not calling the result a certified defect probability after the first merge or the thirtieth closure. The experiment justifies a later chronological validation of an adaptive, risk-specific gate; it does not validate 10, 20, 30 or any other fixed number of PRs as sufficient for reduced human review.

## Follow-up (21 December 2026)

A no-channel-data baseline (one pooled rate, Brier 0.1714 on the same cohort) is beaten from about 3 fitted pull requests, not from the first ([baseline_check.py](baseline_check.py)). The smooth curve above is expected from random partitions and is not evidence about any particular threshold. The two-tier proposal that follows from this study, and its pre-registered time-ordered test, are in [docs/decisions/0001-rating-eligibility.md](../../docs/decisions/0001-rating-eligibility.md) and [docs/PROVISIONAL-TIER.md](../../docs/PROVISIONAL-TIER.md).
