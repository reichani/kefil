# Capture quality

Kefil's counts miss some defects and include some non-defects. This document defines how both errors are measured, how they are reported, and how they may later enter the PD. It changes nothing that Kefil computes today: the engine, its thresholds and every published number stay as they are ([RISK-ENGINE.md](RISK-ENGINE.md)).

Status: proposal, written 11 December 2026. Stages A1 to A3 below need the maintainer's decision, two pilots and an independent review before any of them changes a decision.

## Why it is needed

- **Escapes are undercounted.** A fix that names nothing is invisible ([COLLECTOR.md](COLLECTOR.md#not-yet-collected)). In participant 01, four of the six escapes the organization knew about left no reference a pull-request scan could find ([data/participants/p01](../data/participants/p01/README.md)).
- **Escape signals can be wrong.** On AIDev, a precision check of the broad title-matching proxy found 44% to 66% precision on a uniform sample ([benchmarks/aidev](../benchmarks/aidev/README.md)).
- **Caught is overcounted.** Every pull request closed without merging counts as caught, including duplicates and superseded work. Those that declare it are shown separately, without changing the count ([COLLECTOR.md](COLLECTOR.md#shown-beside-the-counts)); ψ below measures the rest.
- **The 95% upper bound covers sampling error only.** It does not cover the errors above, so it can look safer than it is.

## Three questions, kept apart

| Layer | Question | Unit | Reference (truth) | Signal |
|---|---|---|---|---|
| A. Gate | Does the review gate stop defective work before merge? | Closed unit | Defective or not (adjudicated) | Closed without merge |
| B. Counter | Does Kefil count escapes and catches correctly? | Merged unit (escape); closed-unmerged unit (caught) | Escape by the reference standard below; closure reason | `escaped`; `caught` |
| C. Labeller | Is the labeller who produces the reference reliable? | Labelled item | Resolved label | AI or human label |

A gate that misses a defect and a counter that misses an escape are different failures. Reports keep them in separate sections.

## Reference standard: what counts as an escape

An **escape** is a merged unit for which all of the following hold:

1. After merge, a defect was found that the unit introduced. A defect is behaviour that differs from what the unit intended or from what worked before it: wrong output, broken function, security or privacy exposure, data loss or corruption, or wrong published content.
2. The defect required a corrective change (a fix, a revert, a correction of content or data), wherever that change was made: in the same repository, in another one, by hand, or outside version control.
3. It was found within the maturity window: 30 days after the merge. Escapes found later are recorded separately (Y4 below), not added silently.

Not escapes: follow-up features, refactoring, style changes, requirement changes made after the merge, and defects that existed before the unit unless the unit claimed to fix them.

An automatic, evidence-based version of this standard for corrections that leave a trace in the repository (reverts, cause lines, traced lines, defect issues) is proposed in [VERIFIED-DEFAULT.md](VERIFIED-DEFAULT.md). It does not replace the audits below.

Each confirmed escape records:

- **Severity**: S1 reaches users, data or security; S2 internal only (build, tests, tooling); S3 cosmetic. All three count for the PD; severity is recorded so that rates can later be split.
- **Detection path**: person, check (test, CI, monitor) or user report, matching the optional `Detected-by:` line ([AGENT-INSTRUCTIONS.md](AGENT-INSTRUCTIONS.md)).
- **Evidence source**: repository (a pull request or commit) or outside it (incident log, support ticket, monitoring alert, a reviewer's own list). Evidence from outside the repository stays inside the organization; only counts leave ([DATA-BOUNDARY.md](DATA-BOUNDARY.md)).

A **catch** with a defect reason is a unit closed without merge because the change was wrong: failing checks, a reviewer finding a defect, or a replacement made because the first attempt was wrong. Other closure reasons are duplicate, superseded (replaced for reasons other than a defect), not wanted (correct but out of scope) and stale (closed without review).

## Measures

### Escape signal (layer B, primary)

| | Escape by the reference | Clean by the reference |
|---|---|---|
| Kefil counts an escape | TP | FP |
| Kefil counts none | FN | TN |

With `m` merged units and `k` counted escapes:

- precision π = TP / (TP + FP), estimated from a sample of counted escapes;
- false omission rate φ = FN / (FN + TN), estimated from a sample of uncounted merged units; with rare escapes this is the informative measure of what is missed;
- recall r = π·k / (π·k + φ·(m − k));
- true PD escape = (TP + FN) / m = [π·k + φ·(m − k)] / m.

Specificity is reported but not used: with rare escapes it is always above 99%.

### Caught signal (layer B)

ψ = units closed for a defect reason / units closed without merge. Adjusted PD defect = ψ × caught / closed.

A unit sent back in review, fixed on its branch and merged counts as merged by definition ([COLLECTOR.md](COLLECTOR.md)). This understates the gate's real catches; it is tracked separately as review rounds, not changed.

### Gate (layer A)

Gate detection rate = seeded defects stopped / seeded defects submitted (Y5). Its complement anchors φ independently.

### Labeller (layer C)

As in the human and AI comparison of [PRECISION_PROTOCOL.md](../benchmarks/aidev/PRECISION_PROTOCOL.md#addendum-human-and-ai-comparison): a 3 × 3 table, Cohen's kappa, resolved labels. Layer B measures are always computed on resolved labels; AI-only results appear only as a comparison row.

## Methods

With rare escapes, a purely random audit of uncounted units is expensive. Finding no escape in `n` audited units still leaves this 95% upper bound on φ (Jeffreys):

| n audited | 0 found | 1 found |
|---|---|---|
| 30 | 6.2% | 12.3% |
| 60 | 3.1% | 6.3% |
| 100 | 1.9% | 3.8% |
| 200 | 0.95% | 1.9% |
| 400 | 0.48% | 0.97% |

So φ is estimated for the portfolio, per channel type, not per channel, and five methods are combined:

| Code | Method | Measures | How |
|---|---|---|---|
| Y1 | Sample of flagged units | π, ψ | Uniform random sample of counted escapes and of units closed without merge; labels as above |
| Y2 | Stratified sample of unflagged units | φ | Uncounted merged units split into high suspicion (H: a fix changed the same lines within 30 days, or touched files of a fix that names no cause) and low suspicion (L: the rest). H is sampled densely, L sparsely; results are combined with Horvitz-Thompson weights |
| Y3 | Two-source capture-recapture | total escapes N, hence r | Source 1: Kefil's count. Source 2: an independent list, preferably from outside the repository (incident log, user reports, a reviewer's list, shadow reviewers). Chapman estimate N = (n1 + 1)(n2 + 1) / (m12 + 1) − 1. It assumes the sources are independent; if both find the same obvious defects, N is underestimated, so Y3 is reported next to Y2, never alone |
| Y4 | Maturity recount | late escapes | The same window is counted again 90 days later. Escapes found late play the role of incurred-but-not-reported claims in insurance; after several windows a development factor can be estimated |
| Y5 | Seeded defects | gate detection rate | Someone who did not write Kefil submits deliberately flawed changes from a sealed list, with the organization's prior consent. A seed never reaches production; if one is merged, it is reverted within 24 hours with a `Cause:` line. Results are shared with the team |

### φ by channel type

Detectability depends on what a channel produces. φ is estimated separately for at least these types: code, content (text, media, translations), configuration and infrastructure. A type with fewer than 30 audited units uses the pooled φ and is flagged. Once enough types are measured, a hierarchical beta-binomial model can replace the split.

### Agents that do not open pull requests

Scheduled tasks, sub-agents and agents working on mail or shared drives produce no pull request. For them the unit is one completed run with an observable output (a message sent, a document changed, a record written). Caught means a control stopped the output before it took effect (a human declined it, a guard blocked it); escaped means it took effect and was later corrected or withdrawn. The same matrices apply. The collector does not count these units; they come from run logs or by hand. For gate tests, an injection test kit replaces seeded pull requests. Every report opens with coverage: agents in the organization's agent map, agents measured through pull requests, through run logs, and not measured.

### Labelling rules

- The protocol is published in its own commit before any sample is drawn.
- Two blind labellers; at least one is a person who did not write Kefil. Disagreements are resolved by a third person; kappa is reported.
- For an organization's own data, sampling and labelling happen inside the organization. Only counts leave: sample sizes, TP, FP, FN, stratum weights, kappa. No titles, descriptions or rationales. In capture-quality tables of an organization, counts below 5 are shown as "<5". Public datasets keep the existing practice (titles and a short excerpt).

## Effect on the PD

π and φ enter through their own Jeffreys posteriors:

```
K* = π·k + φ·(m − k)
π ~ Beta(c_π + 0.5, n_π − c_π + 0.5)
φ ~ Beta(c_φ + 0.5, n_φ − c_φ + 0.5)
PD_adj | K* ~ Beta(K* + 0.5, m − K* + 0.5); report the mean and the 95% quantile of the mixture
```

Computed by Monte Carlo with the standard library. Because precision is a range (clear; clear + ambiguous), both ends are computed and the worse one is used. The same applies to PD defect with ψ, and PD fail is rebuilt from the two.

Illustration (simulated, 200,000 draws; φ inputs are hypothetical, participant 01 has not audited unflagged work yet):

| Case | m | k | π input | φ input | Raw 95% upper | Adjusted mean | Adjusted 95% upper |
|---|---|---|---|---|---|---|---|
| Channel with 2 counted escapes, 1 false | 126 | 2 | 1 of 2 | 0 of 60 | 4.3% | 2.0% | 5.3% |
| Same, audit finds 1 escape | 126 | 2 | 1 of 2 | 1 of 60 | 4.3% | 3.6% | 8.6% |
| Channel with no counted escape | 61 | 0 | none | 0 of 30 | 3.1% | 2.4% | 8.2% |

The adjustment moves the mean either way (false positives lower it, misses raise it), but nearly always widens the upper bound. More auditing narrows it, which rewards measuring rather than hiding fixes. In credit-risk terms this is a margin of conservatism for data deficiencies (category A in the EBA guidelines below).

An adjusted value is published only when the portfolio has n_φ ≥ 100 audited unflagged units and n_π ≥ 30 audited flagged units for the signal in use. Each report adds a sensitivity row with φ doubled, for possible dependence between sources.

## Stages

| Stage | What changes | What decides | Condition to move on |
|---|---|---|---|
| A0 (now) | Nothing; capture-quality reports are published separately | Raw PD | Maintainer's decision on this document |
| A1 shadow | Adjusted PD escape and PD defect columns in channel tables | Raw PD | Y1 and Y2 done in one pilot |
| A2 flag | A fourth data-sufficiency check: was capture quality audited in the last two quarters? If not, the channel is still rated but flagged "not audited" (not NR, otherwise no small organization could be rated) | Raw PD and the flag | Two pilots, a second labeller |
| A3 binding | Expected loss uses the adjusted upper bound; this document, RISK-ENGINE.md, the golden fixture and the code change in one reviewed pull request | Adjusted PD | Validation gate passed and an independent review closed |

## Known limits

- The reference standard can only use what someone found. Defects nobody noticed remain outside every method here; Y5 is the only measure with a known denominator.
- Self-declared closure reasons can be used to lower PD defect; Y1 audits them, and the audit sample is drawn by someone who did not write Kefil.
- Once adjusted values matter, leaving out `Cause:` lines lowers `k`; Y2 is designed to catch exactly that.
- Line-history matching for stratum H reads diffs inside the organization. When it is added to the collector, [COLLECTOR.md](COLLECTOR.md) and [DATA-BOUNDARY.md](DATA-BOUNDARY.md) change in the same pull request.

## Report template

One report per pilot or dataset per quarter. No section is left out; anything not measured says "not measured".

```markdown
# Capture quality: <source> — <window>

Protocol commit: <sha, before sampling> | Labellers: <AI and person, independence statement>
Approved by the accountable human: <date> | Maturity: 30 days after merge; Y4 recount on <date>

## 0. Coverage
Agents in the agent map | measured by pull request | by run log | not measured

## 1. Summary (three sentences)
Raw PD escape upper bound X, adjusted Y. Precision [a–b], false omission rate ≤ c. Largest source of uncertainty: <π / φ / labeller>.

## 2. Escape signal (layer B)
| Measure | n | Value | Jeffreys 95% |
| Flagged sample: clear / ambiguous / false | | π low–high | |
| Unflagged sample, H / L (per channel type) | | φ (weighted) | |
| Implied recall | | r | |
| Capture-recapture (if any): n1, n2, m12, N | | r (Chapman) | |

## 3. Caught signal (layer B)
| Closure reason | Count | (defect / duplicate / superseded / not wanted / stale)
ψ = ..; adjusted PD defect = ..

## 4. Gate (layer A)
Seeds submitted, stopped, detection rate [interval], or "not measured"

## 5. Labeller (layer C)
AI × human 3×3 table, kappa (three labels; clear vs not), number of resolved labels

## 6. Effect on the PD
| Channel | Raw PD escape 95% upper | Adjusted 95% upper | Raw PD defect | Adjusted PD defect | Stage |
Sensitivity row (φ × 2). Known limits and the direction of bias (up / down / unknown), with reasons.
```

## Protocols on public data

- [benchmarks/aidev/UNFLAGGED_PROTOCOL.md](../benchmarks/aidev/UNFLAGGED_PROTOCOL.md): φ on AIDev (Y2).
- [benchmarks/aidev/CLOSE_REASON_PROTOCOL.md](../benchmarks/aidev/CLOSE_REASON_PROTOCOL.md): ψ on AIDev (Y1, caught signal).

## Related work

Checked on 11 December 2026 for authors, venue and the point cited; full texts are to be read before stage A1.

- Śliwerski, Zimmermann and Zeller, "When do changes induce fixes?", International Workshop on Mining Software Repositories (MSR), 2005 ([paper page](https://www.st.cs.uni-saarland.de/papers/msr2005/)): links fixes to the changes that introduced the defect (stratum H).
- Briand, El Emam, Freimut and Laitenberger, "A comprehensive evaluation of capture-recapture models for estimating software defect content", IEEE Transactions on Software Engineering 26(6), 2000, pp. 518–540 ([record](https://www.simula.no/research/comprehensive-evaluation-capture-recapture-models-estimating-software-defect-content)): capture-recapture for software inspections (Y3).
- Chapman, "Some properties of the hypergeometric distribution with applications to zoological sample censuses", 1951 ([catalogue](https://search.worldcat.org/title/5269176)): the small-sample form of the Lincoln-Petersen estimator (Y3).
- European Banking Authority, Guidelines on PD estimation, LGD estimation and the treatment of defaulted exposures, EBA/GL/2017/16 ([text](https://www.eba.europa.eu/documents/10180/2033363/6b062012-45d6-4655-af04-801d26493ed0/Guidelines%20on%20PD%20and%20LGD%20estimation%20%28EBA-GL-2017-16%29.pdf)): margin of conservatism in three categories, A for data and methodology deficiencies, B for changes in processes or environment, C for general estimation error. The adjustment above corresponds to A; the existing 95% upper bound to C.
