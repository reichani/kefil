# Close-reason check: protocol

Written 11 December 2026, before any sample below is drawn, and published in its own commit so that its date precedes the sample. Definitions follow [docs/CAPTURE-QUALITY.md](../../docs/CAPTURE-QUALITY.md).

## Question

Of the pull requests closed without merging, which share was closed because the change was wrong? Kefil counts all of them as caught, so PD defect includes duplicates, superseded work and abandoned pull requests. The share ψ measures how far.

## Population

Pull requests in rated channels closed without merging between 1 January and 31 March 2026 (the `caught` count of `aidev_pd.py`).

## Sample

50 pull requests drawn uniformly at random, without replacement: `random.seed(20261212)` over the population sorted by repository id and pull request number. Agent and repository language are recorded.

## Evidence

The rater opens the pull request on GitHub and reads its description, review comments, the closing comment and checks, and follows a link to a replacing pull request if one is given. Nothing outside the repository is used.

## Labels

- defect: closed because the change was wrong: failing checks the change caused, a reviewer pointing out an error, or a replacement made because this attempt was wrong;
- duplicate: the same change exists in another pull request;
- superseded: replaced by another pull request for reasons other than an error in this one (a different approach, a rebase, a split);
- not wanted: correct but declined (out of scope, policy, not needed);
- stale: closed without any review, by a person or a bot;
- unclear: the pull request does not show why it was closed.

Each label carries a one-line rationale.

## Estimate

ψ is reported as a range: defect / n (lower) and (defect + unclear) / n (upper), each with a Jeffreys 95% interval, and the adjusted PD defect follows as ψ × caught / closed. The distribution of all six labels is reported, overall and per agent; results are reported whatever they show.

## Raters

As in [UNFLAGGED_PROTOCOL.md](UNFLAGGED_PROTOCOL.md): two independent raters, one of them a person who did not write Kefil; agreement, a confusion table and resolved labels are reported.

## Outputs

`close_reason_check_2026Q1.csv`: repository, pull request number, agent, language, title, label of each rater, resolved label, rationale. Titles only, no body text. Licensed CC BY 4.0. The sampling script follows in the pull request that publishes the results.
