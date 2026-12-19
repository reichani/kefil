# External validation on AIDev

This folder runs Kefil's PD method on a public dataset of agent-authored pull requests, to test the method outside the organization where it was first built.

## Data

AIDev (Li et al., *AIDev: Studying AI Coding Agents on GitHub*, MSR 2026, arXiv:2602.09185), Hugging Face `hao-li/AIDev`, license CC BY 4.0. We use the `pull_request` and `repository` tables as published on Hugging Face: 361,296 agent-authored pull requests in 25,402 repositories, created between 24 December 2024 and 31 March 2026, from six agents (Claude Code, Copilot, OpenAI Codex, Cursor, Devin, Google Jules). The first version of the paper describes a curated subset of repositories with more than 100 stars (33,596 pull requests in 2,807 repositories); we have not verified whether a star threshold applies to the current tables, so these results make no claim about repository popularity. Each source repository keeps its own license.

## Method

A channel is one agent in one repository. Window: pull requests closed between 1 January and 31 March 2026.

- `closed`, `merged`, `caught` (closed without merge), per channel.
- PD defect = caught / closed.
- PD escape = escaped / merged, with two proxies for an escape:
  - strict: a later agent pull request in the same repository whose title starts with "Revert" and names the earlier pull request's number or quotes its title;
  - broad: strict, or a later agent pull request within 30 days whose title starts with fix, hotfix or bugfix and whose title or body references `#<number>` of the earlier merged pull request.
- Estimates use a Jeffreys prior, Beta(0.5, 0.5). The escape rate also reports its 95% upper bound.
- Channels with fewer than 30 closed pull requests are not rated (NR).

Run: download `pull_request.parquet` and `repository.parquet` from the dataset into this folder, then `python aidev_pd.py 2026-01-01 2026-04-01`. Requires pandas, pyarrow and scipy. Runtime is about ten minutes on one CPU.

## Results (Q1 2026)

1,126 of 2,154 channels have at least 30 closed pull requests and are rated. Together they closed 120,863 pull requests, merged 93,774 and caught 27,089 before merge.

| Agent | Rated channels | Closed | Median PD defect | Median PD escape (broad) | Median 95% upper bound |
|---|---|---|---|---|---|
| Claude Code | 726 | 80,619 | 12.4% | 2.3% | 6.2% |
| Copilot | 227 | 24,025 | 25.0% | 1.4% | 5.2% |
| OpenAI Codex | 113 | 9,650 | 11.5% | 1.5% | 5.2% |
| Cursor | 39 | 3,399 | 25.4% | 1.4% | 4.4% |
| Devin | 13 | 2,645 | 33.6% | 5.4% | 10.5% |
| Google Jules | 8 | 525 | 47.3% | 1.8% | 6.8% |
| All | 1,126 | 120,863 | 15.2% | 1.7% | 5.8% |

Files: `agent_summary_2026Q1.csv` (the table above) and `channels_2026Q1_anonymized.csv` (one row per channel; repository names and identifiers removed, rows shuffled). The precision check (`precision_check_2026Q1.csv`) names repositories and pull-request numbers, because a label can only be checked against the public pull requests it refers to; it holds titles and a short excerpt, nothing else.

## What these numbers do and do not show

- **Escapes are undercounted.** AIDev contains agent-authored pull requests only. Reverts and fixes made by humans are invisible, which is why the strict proxy finds only 90 escapes across 93,774 merged pull requests.
- **The broad proxy is noisy.** 1,956 of its 2,046 escapes come from the fix-title rule alone. A precision check under a protocol written before sampling ([PRECISION_PROTOCOL.md](PRECISION_PROTOCOL.md)) drew 50 of these matches uniformly at random: 22 clear escapes, 11 ambiguous and 17 false matches, a precision of 44% to 66% (Jeffreys 95% intervals 31–58% and 52–78%). False matches include URL anchors and issue numbers read as pull-request references, backports and release triggers. The first check of 6 December 2026 (19 matches, two per repository from 12 repositories), reproduced exactly and labelled again, gives 84% to 89%; clustering by repository likely explains the difference. All pairs were labelled by a single rater, an AI assistant (Claude), from titles and descriptions only; a second, human rater is needed. Because human fixes are also missing (above), the net direction of the bias in PD escape is unknown: read these escape rates as showing that the method runs and how wide the uncertainty is, not as true rates. Labels and rationales: [precision_check_2026Q1.csv](precision_check_2026Q1.csv); samples: `sample_pairs.py`.
- **This is not a ranking of agents.** The broad proxy depends on writing habits: agents that routinely write "follow-up to #123" in descriptions produce more detectable escapes. Differences between agents mix quality, usage patterns and detection bias.
- **The upper bound matters.** Even with hundreds of merged pull requests, the 95% upper bound of PD escape is typically three times the point estimate. This supports Kefil's use of the upper bound rather than the point estimate for expected loss.

## Next steps

- [Rating eligibility research and sample-size sensitivity](ELIGIBILITY_RESEARCH.md): reproducible exploratory random partitions of the published channel counts, with a proposed event-level, point-in-time validation protocol. This is not a policy change or a chronological backtest.

- Measure escapes with full repository history (including human reverts and fixes) for a small set of consenting projects.
- A second, independent rater for the labelled pairs in `precision_check_2026Q1.csv`, and an escape signal better than title matching.
- Measure what the proxies miss and what `caught` overcounts, under protocols written before sampling: [UNFLAGGED_PROTOCOL.md](UNFLAGGED_PROTOCOL.md) (false omission rate) and [CLOSE_REASON_PROTOCOL.md](CLOSE_REASON_PROTOCOL.md) (share of closures caused by a defect). Definitions in [docs/CAPTURE-QUALITY.md](../../docs/CAPTURE-QUALITY.md).
- Test whether priors derived from this data predict small-channel outcomes better than the Jeffreys prior, before considering them as an alternative default.

## License of the outputs

The CSV files in this folder are derived from the AIDev dataset and are licensed CC BY 4.0, like their source. Please cite: Li et al., *AIDev: Studying AI Coding Agents on GitHub*, MSR 2026, arXiv:2602.09185. The code in this folder (`aidev_pd.py`, `sample_pairs.py`) is licensed under the repository's Apache License 2.0.
