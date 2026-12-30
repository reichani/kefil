# Collector

This document specifies how Kefil turns a repository's pull-request history into the counts the risk engine needs (`src/collector.py`). The engine itself is specified in [RISK-ENGINE.md](RISK-ENGINE.md). If the code and this document disagree, the code has a bug.

## What it reads

Closed pull requests of one GitHub repository, from the REST API (`GET /repos/{owner}/{repo}/pulls?state=closed`, newest update first). Reading stops at the first pull request last updated before the window starts; a pull request closed inside the window was necessarily updated inside it too. Pull requests closed after the window are read as well, because the fix for an earlier pull request usually comes later. A pull request that appears on two pages (the listing can shift while it is read) is counted once. One that is updated while the listing is being read moves to the first page and can be missed in that run; the next run counts it.

The command `pr` also reads the pull request being rated and its changed files (`GET /pulls/{n}` and `GET /pulls/{n}/files`).

Public repositories need no token. Private repositories, higher rate limits and posting comments need `GITHUB_TOKEN` (in GitHub Actions, the workflow's own token is enough).

## Window

Default: the last 90 days, holding back the most recent 7: `[now − 90 days, now − 7 days)`. A pull request belongs to the window if it was closed (merged or not) inside it. The held-back week lets fixes for the newest work surface before that work is counted as clean. Change with `--days` and `--hold-back`.

## Attribution: which channel a pull request belongs to

The lines are the same ones `src/trailers.py` reads, so a team keeps the convention it already uses.

1. The first line of the description of the form `Agent: <name>` or `Ajan: <name>`, outside fenced code blocks. Markdown emphasis is ignored, so `**Agent:** name` and ``Agent: `name` `` also count. The keywords are case-insensitive and can be changed with `--agent-keys` (default `Agent,Ajan`). An unfilled placeholder in angle brackets (`Agent: <name>`) is not a name. `Agent: none` (or `human`, `yok`, `insan`) declares that a person made the change: no channel, but attributed.
2. Otherwise a label `agent:<name>`.
3. Otherwise the agent map, if the repository has one (`.github/kefil-map.json`, or `--map FILE`): a branch prefix, a bot account, a declared non-agent source, or a default agent. The file and its rules are in [AGENT-MAP.md](AGENT-MAP.md).

Whichever rule names the agent, a name listed under the map's `aliases` is counted as the agent it points to, so two spellings of one agent make one channel.
4. Otherwise, a pull request opened by a bot account (GitHub user type `Bot`) is attributed but has no channel name; give such a bot an agent line, a label or a map entry to rate it.
5. Otherwise the pull request is unattributed. It is not rated and is reported as a separate count, so that missing agent lines are visible; too many of them stop every channel from being rated (see Data sufficiency below).

Channel names are cleaned before use: lower case, only letters, digits and `. _ / -` (any other run of characters becomes `-`), at most 64 characters. The name comes from text the pull-request author controls, and Kefil prints it in a comment and a workflow output; cleaning means it can never mention a person or team, close a code span or break an output line.

## Counts for one channel

| Count | Rule |
|---|---|
| closed | Pull requests of the channel closed inside the window |
| caught | Of those, the ones closed without merging. A pull request sent back in review and merged later is merged, not caught |
| escaped | Of the merged ones, those named by a later **merged** pull request as its cause |

A pull request names a cause with a line `Cause: #NNN` or `Neden: #NNN` (several numbers allowed: `Cause: #12, #15`; keywords changeable with `--cause-keys`, default `Cause,Neden`), or with the line `Reverts owner/repo#NNN` that GitHub writes into revert pull requests. A reference qualified with another repository (`other/lib#12`) is not a cause in this one. Lines inside fenced code blocks are ignored, and so is a cause line left as an unfilled placeholder in angle brackets (`Cause: <#number>`), so a pull-request template can carry the line; a bare `Cause:` with nothing after it still counts as a fix.

A cause counts only if:

- the fixing pull request is merged (a fix closed without merging is not evidence; such fixes among the pull requests read are reported as a separate count),
- the named pull request is merged, and was merged no later than the fix,
- the named pull request is not the fixing pull request itself.

An escape belongs to the channel that introduced the defect, not to the channel that fixed it, and is counted once however many fixes name it. These rules keep the engine's invariants: `caught ≤ closed` and `escaped ≤ merged`.

## Shown beside the counts

Two things are inside the counts above without being told apart. The weekly report and `channels` show them separately, for the same window. **They change nothing else**: closed, caught, escaped, PD, the rating and the decision are computed as before.

| Shown | Part of | Rule |
|---|---|---|
| Duplicate | caught | Closed without merging, with a label `duplicate` or `kopya`, or a line `Duplicate of #NNN` or `Kopyası: #NNN` in its description |
| Replaced | caught | Closed without merging, not marked as a duplicate, with a label `superseded`; or a line `Superseded by #NNN`, `Replaced by #NNN` or `Yerine geçen: #NNN` in its description; or named by a **merged** pull request on a line `Supersedes #NNN`, `Replaces #NNN` or `Yerini aldığı: #NNN` |
| Not seen on the default branch | merged | Merged into another branch, and no later merged pull request took that branch, directly or over further branches, into the default branch |
| Target branch unknown | merged | The data does not name the target or the default branch (for example an `--input` file with few fields). Not measured, rather than assumed to be fine |

A label with a prefix counts by its last part (`status: duplicate`). References follow the rules of cause lines: other repositories, fenced code blocks and the pull request itself are ignored. `channels --format json` and `csv` give the counts per channel as `caught_duplicate`, `caught_superseded`, `merged_off_default` and `merged_target_unknown`; the report also names the pull requests not seen on the default branch, so that a person can look at them.

What these counts cannot tell:

- They are declarations, not findings. A duplicate nobody marked stays in "no reason", a closing comment is not read, and a wrong mark is not noticed. An agent could mark its rejected work as duplicate, which is one reason why nothing is subtracted from caught.
- Replaced is not the same as harmless. If the first attempt was wrong, its replacement is a real catch ([CAPTURE-QUALITY.md](CAPTURE-QUALITY.md#reference-standard-what-counts-as-an-escape)).
- Not seen is not lost. The branch may still be waiting for its own merge, or be a release branch on purpose. Work that reached the default branch by a direct push, or before the default branch was renamed, is not recognised either.

## Data sufficiency

The collector also measures the inputs of the engine's data-sufficiency check ([RISK-ENGINE.md](RISK-ENGINE.md#data-sufficiency)), for the whole repository in the window, and passes them to the engine:

| Input | Rule |
|---|---|
| window_days | Length of the measured window: `days − hold-back` (83 by default) |
| units_total, units_attributed | Pull requests closed in the window, and those with an agent line or label, `Agent: none`, or a bot account |
| fixes_total, fixes_linked | Fixes and reverts merged in the window (any cause line, also `Cause: unknown`; GitHub's revert lines or a title starting `Revert "`), and those whose cause line or revert line names a pull request of this repository |

If a share falls below its threshold, no channel is rated (NR) and the comment says what is missing.

## Rating a pull request (`pr`)

1. The pull request is attributed as above. Without an agent line or label Kefil does not rate it and writes nothing.
2. The channel's history is counted over the window, leaving out the pull request being rated.
3. Its changed files and lines (additions plus deletions) form the change. A renamed file counts once; when its old path is in a more severe class than its new one, the old path is used, so a rename cannot lower the severity.
4. The engine evaluates the change; the plain-language comment is printed, written to the job summary in GitHub Actions and, with `--post`, posted on the pull request. Kefil edits its own earlier comment (found by a hidden marker) instead of adding a new one each time.

`--fail-on` turns decisions into a failing exit code (`block`: BLOCK; `strict`: BLOCK or STRICT_HUMAN_GATE). The default is `never`: Kefil is advisory, and the first four weeks are meant to be advisory (RISK-ENGINE.md, Decisions).

If the comment cannot be written (for example, pull requests from forks get a read-only token), Kefil prints a warning and the result stays in the job summary; the check does not fail because of it.

If GitHub cannot be read at all (rate limit, outage, more than 10,000 closed pull requests in the window), the command exits with code 2. With `--soft-errors`, which the Action adds when `fail-on` is `never`, it prints a warning, writes `decision=ERROR` and exits 0, so an advisory check never blocks a pull request. Invalid options (an unknown language, a malformed repository name, a window shorter than its hold-back) always exit with code 2.

## Dependency vulnerabilities (`src/osv.py`)

`pr` looks up the dependencies the pull request adds on [OSV.dev](https://osv.dev) and fills `new_dependency_cvss`, so the engine's CVSS rule (a new dependency at CVSS 9.0 or above blocks) can trigger.

1. Manifests read, at the base and the head commit of the pull request: `package-lock.json` (lockfile versions 1–3), `package.json` (exactly pinned versions only) and `requirements*.txt` (`name==version` lines only).
2. A dependency is new if its exact version is at the head but not at the base: an added package or a package moved to another version. Ranges (`^1.2.0`, `>=2`), URLs and local paths name no single version; they are counted as not checked.
3. Only public packages are sent: npm entries resolved from a registry other than `registry.npmjs.org`, and linked or git packages, are left out. What is sent is the ecosystem, name and version of each new package, never code, file contents or the repository name (`POST /v1/querybatch`, then `GET /v1/vulns/{id}` for each vulnerability found).
4. Score of a vulnerability: the highest CVSS v3 base score in its record, computed from the vector (CVSS v3.1 specification). If the record has no v3 vector but a severity label (GitHub advisories), the lowest score of that label's band is used: CRITICAL 9.0, HIGH 7.0, MODERATE 4.0, LOW 0.1, so a label never makes a vulnerability look worse than its band. A vulnerability with neither is reported as unscored and does not count. CVSS v4 vectors are not scored yet.
5. Score of a package: the highest score of its vulnerabilities. Each vulnerable package adds one value to `new_dependency_cvss`.

The comment's header line says how many new dependency versions were checked and names the worst one. If OSV.dev cannot be read, the header says "dependencies not checked", a warning is printed and the change is rated without dependency scores: an unknown is not a block. `--no-osv` (Action input `osv: false`) turns the lookup off.

## Not yet collected

- Dependencies of other ecosystems (Go, Rust, Ruby, Java) and of `pyproject.toml` or `poetry.lock`; CVSS v4 scores.
- Fixes that declare nothing: no cause line (not even `Cause: unknown`) and no GitHub revert. Such a fix is invisible, so its escape is not counted. What is measured is the share of declared fixes that name what they fix (`fixes_linked` of `fixes_total`, Data sufficiency above); undeclared fixes are outside both numbers.

## Data boundary

The collector reads titles, descriptions and file paths inside the environment where it runs (your machine or your repository's own workflow) and outputs only counts, rates, the comment on your own pull request, and in your own weekly report the numbers of merged pull requests not seen on the default branch. Nothing is sent anywhere else. Only the aggregate table may be shared with this repository, as described in [DATA-BOUNDARY.md](DATA-BOUNDARY.md).
