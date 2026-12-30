# The result of `pr` as JSON

`python src/kefil_cli.py pr --repo owner/name --number 42 --format json` prints the rating of one pull request as one JSON object, so that a script or another system can read it without parsing the comment. This document specifies the format (`src/pr_json.py`). If the code and this document disagree, the code has a bug.

`--format json` changes only what is printed to stdout. The numbers, the exit codes, the comment (`--post`), the job summary, the workflow outputs and the messages on stderr stay the same. Without it, `pr` prints the Markdown comment as before. Kefil prints the object on the machine where it runs and sends it nowhere; it is for the organization's own use ([DATA-BOUNDARY.md](DATA-BOUNDARY.md)).

## Example

Synthetic: an agent with 44 closed pull requests, 4 of them caught in review.

<!-- EXAMPLE-START -->
```json
{
  "schema": "kefil.pr-rating",
  "schema_version": "1.0",
  "status": "rated",
  "generated_at": "2026-12-07T12:00:00Z",
  "pull_request": {
    "repo": "o/r",
    "number": 500,
    "head_sha": "0123456789abcdef0123456789abcdef01234567"
  },
  "agent": {
    "name": "docs-helper",
    "owner": "Documentation lead",
    "owner_source": "agent"
  },
  "decision": "LIGHT_REVIEW",
  "rating": "AA",
  "reasons": [],
  "expected_loss": 0.027714,
  "pd_fail": {
    "mean": 0.1,
    "upper95": 0.18164
  },
  "history": {
    "window_start": "2026-09-08T12:00:00Z",
    "window_end": "2026-11-30T12:00:00Z",
    "closed": 44,
    "merged": 40,
    "caught": 4,
    "escaped": 0,
    "closed_needed_for_rating": 30,
    "data_gaps": []
  },
  "change": {
    "files": 2,
    "lines": 80,
    "path_class": "R2",
    "ead": 0.339055,
    "lgd": 0.45
  },
  "dependencies": {
    "status": "checked",
    "checked": 0,
    "not_checked": 0,
    "vulnerable": []
  },
  "validity": {
    "status": "not_set",
    "valid_until": null
  },
  "engine": {
    "release": null,
    "risk_engine_sha256": "<SHA-256>",
    "collector_sha256": "<SHA-256>"
  },
  "error": null
}
```
<!-- EXAMPLE-END -->

## Read `status` first

| `status` | Meaning | `decision` | `rating` |
|---|---|---|---|
| `rated` | The agent has enough history and the change was rated | set | AAA to D |
| `not_rated` | The change was evaluated, but the agent has no rating yet | HUMAN_REVIEW_REQUIRED or BLOCK | NR |
| `skipped` | Not identified as agent work, so nothing was rated | null | null |
| `error` | The run could not finish | null | null |

Only `rated` and `not_rated` carry a decision. No result is an approval, `skipped` and `error` least of all: Kefil says how closely a person should look and never recommends merging without one.

All the keys in the first table below are present in every result, whatever the status. What does not apply is `null`, or `[]` for `reasons`.

## Keys

| Key | Value |
|---|---|
| `schema` | Always `kefil.pr-rating` |
| `schema_version` | Version of this format, now 1.0 (see Versions) |
| `status` | See above |
| `generated_at` | When the object was made, UTC. Every time in the format is written like this |
| `pull_request` | Object: which pull request, and at which commit |
| `agent` | Object: the agent and the person or role that answers for it; `null` when skipped or on an error |
| `decision` | LIGHT_REVIEW, STANDARD_REVIEW, STRICT_HUMAN_GATE, HUMAN_REVIEW_REQUIRED or BLOCK ([RISK-ENGINE.md](RISK-ENGINE.md), Decisions) |
| `rating` | AAA, AA, A, BBB, BB, B, C, D, or NR when the agent is not rated |
| `reasons` | List of codes: why the change is blocked, not rated or skipped (see Codes). Empty for an ordinary rating |
| `expected_loss` | PD fail upper bound × EAD × LGD, from 0 to 1; `null` when not rated |
| `pd_fail` | Object: how often the agent's work fails, and how uncertain that is; `null` when the agent has no closed pull request in the window |
| `history` | Object: the counts behind the estimate |
| `change` | Object: the size and severity of this change |
| `dependencies` | Object: the OSV.dev lookup |
| `validity` | Object: how long the rating holds. Not defined yet, see Validity |
| `engine` | Object: which version of the rules gave the result |
| `error` | Object with `code` and `message` when `status` is `error`, otherwise `null` |

Inside the objects:

| Key | Value |
|---|---|
| `pull_request.repo`, `pull_request.number` | As given on the command line |
| `pull_request.head_sha` | The commit that was rated. If the pull request has moved on since, the result is about older content. `null` on an error |
| `agent.name` | The agent channel, after aliases of the agent map |
| `agent.owner` | Who answers for the agent according to the [agent map](AGENT-MAP.md), or `null` if the map names no one. With `--input`, the map is read only if `--map` is given too |
| `agent.owner_source` | `agent` when the map names an owner for this agent, `default` when it is the map's `default_owner`, otherwise `null` |
| `pd_fail.mean` | Estimated share of the agent's pull requests that fail |
| `pd_fail.upper95` | Its 95% upper bound, the number the rating uses. The engine computes an upper bound only, so there is no lower end |
| `history.window_start`, `history.window_end` | The measured window; the end is exclusive |
| `history.closed`, `history.merged`, `history.caught`, `history.escaped` | The agent's counts in that window, without this pull request ([COLLECTOR.md](COLLECTOR.md)) |
| `history.closed_needed_for_rating` | Closed pull requests an agent needs before it is rated |
| `history.data_gaps` | Failed data-sufficiency checks: any of `window`, `attribution`, `causes` |
| `change.files`, `change.lines` | Files, and lines added plus deleted |
| `change.path_class`, `change.lgd` | The most severe path class touched (R1 to R4) and its loss given default |
| `change.ead` | Exposure at default, from 0 to 1 |
| `dependencies.status` | `checked`, `disabled` (`--no-osv`) or `unavailable` (OSV.dev could not be read). With the last two the counts are `null`: not checked is not the same as nothing found |
| `dependencies.checked`, `dependencies.not_checked` | New dependency versions looked up, and those that name no exact public version |
| `dependencies.vulnerable` | List of objects with `ecosystem`, `name`, `version`, `cvss` (`null` if unscored) and `ids` |
| `validity.status`, `validity.valid_until` | See Validity |
| `engine.release` | Kefil's release number; `null` because no release has been numbered yet |
| `engine.risk_engine_sha256`, `engine.collector_sha256` | SHA-256 of `src/risk_engine.py` and `src/collector.py`, the files that rate and count. Two results with the same values used the same rules; `sha256sum` on a checkout gives the same value |

Rates are rounded to six decimals.

## Codes

| `reasons` | Meaning |
|---|---|
| `critical_vulnerability` | BLOCK: a new dependency has a known vulnerability of CVSS 9.0 or more |
| `blocked_path` | BLOCK: the change touches an R4 path |
| `short_history` | Not rated: too few closed pull requests |
| `data_gap_window`, `data_gap_attribution`, `data_gap_causes` | Not rated: this data-sufficiency check failed |
| `declared_human` | Skipped: the description says a person made the change |
| `not_agent_in_map` | Skipped: the agent map lists this branch or account as not an agent |
| `no_agent_found` | Skipped: no agent line, label or map entry. The change may still be an agent's work that nobody declared |

A blocked change by an unrated agent has only the BLOCK codes in `reasons`; `rating` is NR, and `history` shows why.

| `error.code` | Meaning |
|---|---|
| `github_error` | GitHub could not be read: rate limit, outage, permissions, not found |
| `invalid_input` | An option, the input file or the agent map is not valid |
| `io_error` | A file or connection failed |
| `internal_error` | A defect in Kefil; the details are on stderr |

`error.message` is text for a person and may change; use the code.

## Exit codes

They are the same as without `--format json`: 0 when the run finished (also `skipped`, and `error` with `--soft-errors`), 1 when `--fail-on` is reached, 2 on an error. An `internal_error` also ends with 1, so read `status` and not only the exit code. An option that the command line does not know is refused before Kefil starts: exit code 2, a message on stderr and nothing on stdout.

If writing the job summary fails after the result was printed, the exit code is 2 and the printed result still holds.

## Validity

Kefil has no rule yet for how long a rating stays valid. `validity.status` is therefore always `not_set` and `validity.valid_until` is `null`. This does not mean that the rating is valid forever. A system that keeps results should store `generated_at` and `pull_request.head_sha` and ask again when the pull request changes.

## Versions

`schema_version` is the version of the format, not of the engine.

- The second number goes up when keys or codes are added. Ignore keys you do not know, and treat an unknown code as a reason you cannot explain, not as none.
- The first number goes up when a key is removed, renamed or changes its meaning. Refuse a first number you do not know.

A change to the rating rules does not change `schema_version`; it changes the values under `engine`.

## What is in it, and what is not

The object holds counts, rates, the agent's name, its owner as written in the agent map, and the names and versions of vulnerable packages. It holds no pull-request title, description, code or file path. If the agent map names a person as owner, that name is personal data: where you store the object, or show it in a public log, is your organization's decision.
