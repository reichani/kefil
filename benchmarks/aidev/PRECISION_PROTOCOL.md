# Precision check of the broad escape proxy: protocol

Written 8 December 2026, before the sample below was drawn.

## Population

Merged pull requests in rated channels (at least 30 closed pull requests, window 1 January to 31 March 2026) that the broad proxy counts as escaped but the strict proxy does not. Each item is a pair: the earlier merged pull request and the first later agent pull request that triggered the match (title starts with fix, hotfix or bugfix; created within 30 days after the merge; title or body references the earlier number).

## Samples

1. Replication sample: the original 6 December 2026 procedure, reproduced exactly (`random.seed(7)`; 12 repositories drawn from rated channels with at least one broad-only escape; up to two broad-only escapes per repository, lowest numbers first; first 20 pairs). The original labels were not recorded, so these pairs are labelled again under the rules below.
2. New sample: 50 pairs drawn uniformly at random, without replacement, from the whole population (`random.seed(20261208)` over the population sorted by repository id and pull request number). Uniform sampling avoids the clustering of the original procedure.

## Labels

Each pair is labelled from the titles and bodies of both pull requests only.

- clear: the later pull request states or plainly shows that it repairs a defect, regression or incomplete change introduced by the earlier one (for example "fix regression from #N", "#N broke X", "follow-up: #N missed Y").
- ambiguous: the later pull request references the earlier one and is a fix, but the text does not show whether the defect came from the earlier change (for example a related bug in the same area, or "see #N" without a causal statement).
- false: the reference is not causal: the later pull request supersedes, reverts for unrelated reasons, cites the earlier one as an example or context, or fixes something unrelated.

## Estimate

Precision is reported as a range: clear / n (lower) and (clear + ambiguous) / n (upper), each with a Jeffreys 95% interval. Results of both samples are reported, whatever they show.

## Outputs

`precision_check_2026Q1.csv`: sample, repository, earlier and later pull request numbers, titles, the matching text excerpt, label, one-line rationale. Repository names are kept because the pull requests are public and the label must be checkable; no content beyond titles and a short excerpt is published.

## Addendum: human and AI comparison

Written 8 December 2026, before any human label exists, and published in its own pull request so that its date precedes the human labels.

Why: all 69 labels above were assigned by one rater, an AI assistant (Claude), from titles and descriptions only. The precision range therefore mixes two errors: the proxy's and the AI rater's. This addendum compares the AI rater's decisions with a human's on the same pairs.

Clarification of the original protocol (not a change): the replication procedure stops at 20 pairs, but its 12 repositories yield only 19 broad-only pairs in total, so the replication sample has 19 pairs. The README and the results table already report 19.

### Rater and blinding

- One human rater who did not write Kefil and did not see the AI labels or rationales.
- The rater works from `precision_check_2026Q1_blind.csv`: the same 69 pairs with the AI label and rationale removed, in an order shuffled with a fixed seed (`make_blind_sheet.py`, seed 20261209). The AI labels remain public in `precision_check_2026Q1.csv`; blinding depends on the rater not opening that file before finishing, and the rater is asked to confirm this.
- The rater uses the label definitions above and, like the AI rater, the titles and bodies of both pull requests only. If the rater also opens the full pull requests, those labels are recorded in a separate column and reported separately.
- The AI labels are not changed after this addendum is merged.

### Measures

1. Agreement between AI and human labels: raw percentage and Cohen's kappa on the three labels, and on the binary split clear versus not clear.
2. A 3 × 3 confusion table (AI label by human label), for each sample and for both together.
3. Disagreements are resolved by a third person, or by the two raters together, and the resolved label is recorded with a one-line reason.
4. Precision is recomputed with the method above (clear / n and (clear + ambiguous) / n, Jeffreys 95% intervals) under three label sets: AI, human, resolved. All three are reported side by side, whatever they show.
5. The types of pair on which AI and human disagree are listed (for example URL anchors, backports, release triggers).

### Outputs

- `precision_check_2026Q1_human.csv`: the blind sheet with the human labels and rationales filled in, plus the rater's confirmation of blinding.
- A results note added to `README.md` with the three precision ranges, the agreement figures and the confusion tables.
