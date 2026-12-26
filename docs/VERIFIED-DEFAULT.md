# Verified default

**Status: proposal, 20 December 2026. Nothing here changes what Kefil computes.** The engine, the collector, the 30-PR floor and every published number stay as they are ([RISK-ENGINE.md](RISK-ENGINE.md), [COLLECTOR.md](COLLECTOR.md)). The definition below is implemented as a separate report (`src/verified_default.py`, `scripts/verified_default_backtest.py`). Whether it ever replaces `escaped` in the engine is the maintainer's decision.

## Why

Today a merged pull request counts as escaped when a later merged pull request names it on a `Cause:` / `Neden:` line or in GitHub's revert line. That is one declared signal. The research of 19 December ([ELIGIBILITY_RESEARCH.md](../benchmarks/aidev/ELIGIBILITY_RESEARCH.md)) says what follows from it: the results are about observed proxy outcomes, not true PD, and they come from random partitions, not from replaying history in time order. [CAPTURE-QUALITY.md](CAPTURE-QUALITY.md) defines what an escape is in principle and how to audit it by hand. What was missing is an operational outcome a machine can assign from the repository itself, with the same discipline as a credit default: a fixed observation window, objective triggers, evidence that must agree, named classes for the unclear cases, and an evaluation that uses nothing from the future.

## The unit and the window

- **Unit**: a pull request merged into the default branch. Pull requests into other branches (a release branch, for example) carry commits that were already counted and are not units.
- **Observation window W**: 30 days after merge, the maturity of [CAPTURE-QUALITY.md](CAPTURE-QUALITY.md#reference-standard-what-counts-as-an-escape). 7 and 14 days are reported as diagnostics only.
- **Matured**: a unit is matured at time *t* when merge + W ≤ *t*. Before that it is **censored**: it is left out of every rate, even if a correction is already visible (that is kept as early evidence).
- **Point in time**: an outcome at time *t* uses only corrections merged at or before *t*, and traced lines are read at the correction's own base commit. Nothing later can change it.

## Evidence

A later merged pull request **F** is evidence against an earlier unit **T** only if F was merged after T. Two kinds of evidence are read from F.

That F is a correction:

| Signal | Read from |
|---|---|
| Revert | GitHub's `Reverts owner/repo#N`, `This reverts commit <sha>`, or a title starting `Revert "` |
| Corrective line | any `Cause:` / `Neden:` line, also `Cause: unknown` |
| Defect issue | F references an issue labelled as a defect (default labels: bug, defect, incident, regression, hata, kusur, S-0 … S-9; configurable) |
| Fix named | title starts with fix, hotfix or bugfix (also `fix(scope):`), or the branch starts with `fix/`, `hotfix/`, `bugfix/`. Weak on its own |

That F corrects T in particular:

| Signal | Read from |
|---|---|
| Revert target | the revert line names T, or the reverted commit is one of T's commits |
| Declared | T's number is on F's cause line |
| Traced lines | `git blame -w` at F's base commit, over the lines F deletes or rewrites, ignoring blank lines and lock files: the lines T last wrote. Undeclared line evidence must reach a **dominant share**: T last wrote at least half of the lines F rewrites that can be traced to a pull request |

Line tracing follows Śliwerski, Zimmermann and Zeller (2005), the method behind stratum H of [CAPTURE-QUALITY.md](CAPTURE-QUALITY.md#methods).

## Rules

The first rule that matches a pair (F, T) gives its grade. A unit's outcome is the most severe grade among its corrections inside W.

| Rule | Evidence | Grade |
|---|---|---|
| V1 | F reverts T | verified |
| V2 | F declares T and traced lines include T | verified |
| V3 | F declares T and references a defect issue | verified |
| P1 | F declares T, nothing else agrees | probable |
| A3 | F declares another pull request; T appears only in traced lines | ambiguous |
| V4 | F declares no pull request, is corrective (cause line or defect issue), and T holds the dominant share of traced lines | verified |
| P2 | T holds the dominant share of traced lines; F is only named a fix | probable |
| A1 | T appears in traced lines without the dominant share; F is corrective or named a fix | ambiguous |
| A2 | V1 would match, but the revert is itself reverted within W (the change came back) | ambiguous |

Every verified rule needs two independent sources: the author's declaration, the code history, the issue tracker, or GitHub's own revert record. A revert is both a correction and a link at once, made by a tool rather than typed.

## Outcome classes

| Class | Meaning | Counts as default |
|---|---|---|
| verified | a verified rule matched inside W | yes |
| probable | only a probable rule matched inside W | no; reported as the upper bound |
| ambiguous | evidence exists but points nowhere clearly | no; reported |
| late | the first verified or probable correction came after W | no; reported, like claims incurred but reported late (Y4 of CAPTURE-QUALITY.md) |
| clean | matured, no evidence | no |
| censored | not matured | left out |

The PD escape is reported three ways for the same matured units: today's proxy, **verified** (a lower bound) and **verified or probable** (an upper bound). The truth is not known; the two bounds say how far apart the possibilities are.

## Correspondence with the credit-risk default definition

| Credit risk (CRR Article 178; EBA/GL/2016/07) | Verified default |
|---|---|
| Days-past-due trigger: objective, counted by the system | V1 revert: recorded by GitHub, not typed |
| Unlikeliness-to-pay indicators, which need evidence | V2 to V4: a declaration or a trace, each confirmed by a second source |
| Materiality threshold | dominant share of traced lines |
| Return to non-defaulted status after a probation period | A2: a revert that is undone within W is not a default |
| Observation of the obligor over a fixed horizon | W = 30 days after merge; censored before that |
| Defaults found late (incurred but not reported) | late class, kept out of the window's rate and counted separately |

The analogy is for structure only. No regulatory text applies to software changes.

## False positives and false negatives

| Risk | Direction | How the definition limits it |
|---|---|---|
| A declared cause is wrong (a mistyped number, a follow-up called a fix) | too many defaults | declaration alone is only probable |
| A large data or content rewrite touches lines of many earlier pull requests | too many defaults | dominant share; a fix that names another pull request downgrades the rest to ambiguous (A3) |
| A revert for a non-defect reason (a decision changed) | too many defaults | A2 for reverts that are undone; other cases remain, so V1 should be sampled in the first audit |
| A fix that only adds lines (a missing check) | too few | nothing to trace; counted only if declared or reverted |
| A fix made outside the repository, or never declared and never named a fix | too few | invisible here; this is what Y2 and Y3 of CAPTURE-QUALITY.md measure |
| History rewritten or squashed elsewhere, commits not linked to a pull request | too few | reported as `blamed_lines_without_pr`; rebase merges are traced through the final commit only |
| Conventions change over time (cause lines became common only in December 2026 in the repositories below) | both | outcomes are compared within a period; a change of convention is drift, not a change in the agents |

## Point-in-time backtest

At each observation date *t*, weekly from the first merge + W:

1. **Fit**: units merged in [*t* − 90 days, *t* − W], labelled with what was known at *t*, once by today's proxy and once by the verified rule. The prediction is the Jeffreys posterior mean of the PD escape, per repository (pooled) and per channel.
2. **Score**: units merged in (*t*, *t* + 7 days], against their verified outcome read at the end of the data, only where they have matured by then. Each unit is scored once. Brier score and log loss.

This is the chronological replay that [ELIGIBILITY_RESEARCH.md](../benchmarks/aidev/ELIGIBILITY_RESEARCH.md) proposed as the next stage, on real event timestamps instead of random partitions. `tests/test_verified_default.py` checks that later corrections cannot change an earlier snapshot, in the spirit of `tests/test_point_in_time_validation.py`.

## First results (20 December 2026)

Two repositories of the maintainer, read-only. Full output: [benchmarks/own-repos/verified_default_2026-12-20.json](../benchmarks/own-repos/verified_default_2026-12-20.json). Counts only.

**This repository.** First merge 6 December 2026: no unit has completed a 30-day window, so there is no verified-default rate yet. With the 7-day diagnostic window, 28 units matured, with no verified default and one probable.

**A second repository** (anonymised; July to December 2026, 418 units, 238 matured at W = 30):

| PD escape, W = 30 | Defaults | Mean | 95% upper |
|---|---:|---:|---:|
| Today's proxy | 6 | 2.72% | 4.64% |
| Verified (lower bound) | 2 | 1.05% | 2.31% |
| Verified or probable (upper bound) | 16 | 6.90% | 9.79% |

Agreement on the 238 matured units: proxy and verified 2; proxy and probable 2; proxy only 2 (both corrected after 30 days, so late); probable without proxy 12 (undeclared fixes traced to one pull request, mostly from before cause lines were common); ambiguous 36; late 6. The proxy is neither a lower nor an upper bound: it counts some uncorroborated declarations and late corrections, and misses undeclared fixes.

Backtest at W = 30: 9 observation dates, 203 scored units, 2 verified defaults among them. The proxy-trained and verified-trained predictions were identical (Brier 0.0132 both): at every observation date (the last is 12 November, since later units have not matured) neither label set had a default among the fitting units, so both predictions were the Jeffreys mean for zero events. **The data cannot tell which outcome predicts better.** With 2 events, any difference in Brier score would be noise. What the run does show is the size of the gap between the bounds, and that the method runs end to end on real history without look-ahead.

## Limits

- Two repositories, one maintainer, one period. The verified count is 2; this is a feasibility result, not a calibration.
- No label in this run was checked by a person. The first audit (Y1 of CAPTURE-QUALITY.md) should sample every V1 and V4 case and a sample of P2 and A1.
- Line tracing needs a full local clone and reads diffs inside the organization. When it moves into the collector, COLLECTOR.md and DATA-BOUNDARY.md change in the same pull request.

## Run it

```text
python scripts/verified_default_backtest.py --repo owner/name --git-dir PATH_TO_FULL_CLONE --window 30 --window 7 --label repo-1
```

It prints aggregate JSON only. `--from-dir` reads saved API responses instead of calling GitHub.

## Decisions for the maintainer

| Decision | Owner | Suggested timing |
|---|---|---|
| Accept the definition as a shadow report (this pull request) | Maintainer | now |
| Audit V1/V4 and a sample of P2/A1 by a person who did not write the rules | Maintainer, with a second labeller | before any engine change |
| Re-run when this repository's units mature (from 5 January 2027) and after the second repository gains three more months | Maintainer | Q1 2027 |
| Replace `escaped` with verified default, or report both, in the engine | Maintainer | only after the audit and two pilots, as stage A1 to A3 of CAPTURE-QUALITY.md |

## References

- Regulation (EU) No 575/2013 (CRR), Article 178, definition of default.
- European Banking Authority, Guidelines on the application of the definition of default under Article 178 of Regulation (EU) No 575/2013, EBA/GL/2016/07.
- Śliwerski, Zimmermann and Zeller, "When do changes induce fixes?", MSR 2005 (cited in CAPTURE-QUALITY.md).
