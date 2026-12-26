# Instructions to give your agents

Türkçe: [AGENT-INSTRUCTIONS.tr.md](AGENT-INSTRUCTIONS.tr.md)

Kefil counts an agent's work and its escapes from two lines in pull-request descriptions. Agents write them reliably only if their instructions ask for it. Copy the block below into the file your agent reads (for example `CLAUDE.md`, `AGENTS.md` or `.github/copilot-instructions.md`) and replace `<your-agent-name>`.

Start on the first day. A fix merged without a `Cause:` line cannot be linked to the work it repaired, and it does not count as an escape later; if fewer than half of the fixes merged in the repository name their cause, no channel in it is rated (see [data sufficiency](RISK-ENGINE.md#data-sufficiency)).

```text
At the end of every pull request description, add this line:

Agent: <your-agent-name>

If the pull request fixes or reverts a defect in an earlier merged pull request,
add a line naming it, for example:

Cause: #123

Do this also when a person noticed the problem and asked you to fix it. Look up
the pull request that introduced the problem (git log, git blame, or the
pull-request history) before writing the line. Write "Cause: unknown" only if
the cause cannot be found after that search, and say in the description what
you checked. Do not add a Cause line to a pull request that is not a fix: a
follow-up that only continues or extends earlier work is not a fix, and a Cause
line would count it as a defect of that work.

Optionally, add how the problem was found:

Detected-by: person
(or "Detected-by: check" if a test, CI job or monitor found it)
```

## What each line does

| Line | Effect today |
|---|---|
| `Agent: <name>` (or `Ajan:`, or a label `agent:<name>`) | Puts the pull request in that agent's channel. `Agent: none` marks a person's change. |
| `Cause: #123` (or `Neden: #123`) | Counts this pull request as a fix of #123. Once both are merged, #123 first, it becomes an escape of #123's channel. A Cause line on a pull request that is not a fix still counts this way, so use it only on real fixes. |
| `Cause: unknown` (or `Neden: bilinmiyor`) | Counts as a fix that names no cause. It lowers the share of linked fixes and adds no escape. |
| `Detected-by: person` or `check` | Documented only. Kefil does not read it yet; it is recorded so that, once the collector counts it, escapes can be split by how they were found. |

A pull-request template that shows these lines is in `.github/pull_request_template.md`. Examples inside code blocks and unfilled placeholders such as `Agent: <name>` or `Cause: <#number>` are ignored, but a bare `Cause:` line with nothing after it is read as a fix, so a template should show the placeholder, never the bare line. If an agent has written its name in two ways, the agent map can count both as one agent (`aliases` in [AGENT-MAP.md](AGENT-MAP.md)), and the `check` command warns about names the map does not know (with `--require-agent`, it also fails a pull request whose Agent line is missing or still reads `<name>`).
