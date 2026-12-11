# Unflagged check: protocol

Written 11 December 2026, before any sample below is drawn, and published in its own commit so that its date precedes the sample. Definitions follow [docs/CAPTURE-QUALITY.md](../../docs/CAPTURE-QUALITY.md).

## Question

How many merged pull requests that neither escape proxy counts were in fact escapes? This is the false omission rate φ of the escape signal. The precision check ([PRECISION_PROTOCOL.md](PRECISION_PROTOCOL.md)) measured the opposite error; together they bound the true PD escape.

## Population

Merged pull requests in rated channels (at least 30 closed pull requests, window 1 January to 31 March 2026, as in `aidev_pd.py`) that neither the strict nor the broad proxy counts as escaped.

## Sample

100 pull requests drawn uniformly at random, without replacement: `random.seed(20261211)` over the population sorted by repository id and pull request number. Each sampled pull request also records its agent and its repository's main language, so that φ can be reported per channel type. No stratification by suspicion: AIDev holds agent pull requests only, so the line-history stratum of CAPTURE-QUALITY.md cannot be built from the dataset.

## Evidence

Unlike the precision check, the rater looks beyond AIDev, because the escapes this check looks for are mostly invisible to it (human fixes and reverts). For each sampled pull request the rater opens, on GitHub:

1. the pull request itself;
2. pull requests and commits of the same repository created up to 30 days after the merge that mention its number (`#<number>`), its merge commit, or revert it;
3. issues of the same repository opened in the same 30 days that mention its number.

The search used is recorded per item. Nothing outside the repository is used.

## Labels

- clear escape: a later change by anyone states or plainly shows that it repairs a defect introduced by the sampled pull request (as in the precision check's "clear");
- ambiguous: a later fix references the sampled pull request, but the text does not show that the defect came from it;
- none: no such evidence found.

Each label carries a one-line rationale and the URL of the evidence.

## Estimate

φ is reported as a range: clear / n (lower) and (clear + ambiguous) / n (upper), each with a Jeffreys 95% interval. Recall and the adjusted PD escape are then computed as in CAPTURE-QUALITY.md, with the precision of the broad proxy from the precision check, for both precision ends. Results are reported whatever they show, overall and per agent; groups with fewer than 30 items are marked as such.

## Raters

Two raters label independently: an AI assistant and a person who did not write Kefil. Neither sees the other's labels before finishing. Agreement (raw and Cohen's kappa), a 3 × 3 table, and labels resolved by a third person or by both raters together are reported, as in the precision check's addendum. Estimates use the resolved labels.

## Outputs

`unflagged_check_2026Q1.csv`: repository, pull request number, agent, language, title, label of each rater, resolved label, rationale, evidence URL. Titles and URLs only; no body text beyond a short excerpt of the evidence. Licensed CC BY 4.0 like the other AIDev outputs. The sampling script follows in the pull request that publishes the results.
