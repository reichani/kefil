# See Kefil's process

Kefil reports real execution stages, not a timer or a fake percentage. It is especially useful for people who want to understand whether the agent's work is being analysed, whether information is missing, and who must act next.

## Where to look

- **Pull request (GitHub Action):** a separate live status comment for a recognised agent's PR run, then the ordinary idempotent review recommendation comment. The status shows the PR head (when available), last update in UTC, current stage, completed stages, skipped checks, warnings and the recommendation. A separate status per run/attempt/job avoids replacing the last completed rating; reruns can leave previous summaries in the discussion. The time and head identify the result being observed. The standard example workflow cancels superseded runs. A force-cancelled job cannot update its comment: consult the corresponding Actions run if the timestamp stops advancing. No comment is added for an unidentified or human PR; its execution status is in the job summary.
- **Actions log and job summary:** look at the current step and its plain-language progress lines. The final step summary retains execution status when a read error is advisory, when commenting is refused, or when a calculated recommendation intentionally fails the check. In an interrupted runner where Python cannot finish, the final summary might not be written. The live status comment is additional, not a replacement for this evidence.
- **CLI:** `scan`, `map`, `channels`, `report`, `check` and `pr` print actual stage transitions to stderr. Structured stdout remains machine-readable. `--quiet-progress` silences the stage logs; `--progress-lang tr` selects Turkish. `pr --post --live-progress` enables a separate status comment for a CLI run; it requires `--post`. There is no additional write without explicit posting.

## A PR run in plain language

| Stage | Actual evidence |
|---|---|
| Recognise the agent | Read PR and apply attribution rules. If this is not a known agent, the remaining stages are not run. |
| History and data | Fetch closed PRs, apply window and hold-back, count histories and coverage (exclude the current PR). |
| Inspect changes | Fetch changed files and calculate change scope. |
| Dependency check | Run OSV check when enabled. Disabled = skipped. Lookup error = warning, not a successful security check. No new dependencies = no package versions to check. |
| Recommendation | Apply the existing risk model and review gates. NR is allowed, and BLOCK does not mean processing failed. |
| Deliver | Display the result and, when requested, post the final review comment. A write refusal is a warning; the Actions summary and logs are fallback evidence. |

The progress indicator does not change `decision`, `rating`, exit-code policy, thresholds or mandatory human review. The final recommendation is not an approval or merge by Kefil. The day-one performance readiness indicator, if enabled, describes rating eligibility separately from execution status.

## Installation and cost

For the composite Action use `live-progress: true` (default for new versions, only when `post-comment: true`). Existing pinned installations have to update to a commit that includes this feature. `live-progress: false` keeps final review comments and live logs but avoids the extra status comment. Each run-specific status comment is updated at substantive stage boundaries, without artificial delays and without downloading any new data. It can add several GitHub comment read/write API calls per run. If posting is refused or rate-limited, status posting stops and execution continues with the log/summary fallback. This is particularly relevant to read-only fork tokens and high-throughput repositories.

No private PR contents, file paths, secret values, environment variables or raw exception details are sent in the status comment. Only stage labels/states, calculated recommendation, head prefix (when valid), and last-update time are used. The normal review comment and logs retain their existing behavior.
