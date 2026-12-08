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
