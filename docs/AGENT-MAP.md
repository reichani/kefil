# Agent map and weekly report

Kefil works in three steps. It does not measure an agent until a person has confirmed which work is that agent's.

1. **Analyse.** Kefil reads the repository's closed pull requests and notes how each one can be tied to an agent: an `Agent:` or `Ajan:` line, an `agent:<name>` label, a bot account, or the branch name. It reads no code and no diffs.
2. **Map.** A person confirms the result in a small file, `.github/kefil-map.json`: which branch prefixes and bots belong to which agent, which work is not agent work, and who answers for each agent (its *kefil*). Because the file lives in the repository, confirming or changing it is a reviewed pull request.
3. **Measure.** Only then does Kefil count each agent's work and estimate how far it can be trusted ([COLLECTOR.md](COLLECTOR.md), [RISK-ENGINE.md](RISK-ENGINE.md)), and write it up as a plain-language report.

`src/agent_map.py` implements steps 1 and 2, `src/report.py` the report. If the code and this document disagree, the code has a bug.

## The map file

```json
{
  "version": 1,
  "branch_prefixes": { "content/": "writer-agent", "content-plan/": "planner-agent" },
  "bots": { "renovate[bot]": "renovate" },
  "not_agents": ["dependabot/", "release/"],
  "default_agent": "dev-assistant",
  "owners": { "writer-agent": "Head of content", "dev-assistant": "Founder" },
  "aliases": { "claude": "dev-assistant" }
}
```

| Key | Meaning |
|---|---|
| `branch_prefixes` | A pull request whose branch starts with the prefix belongs to the agent. The longest matching prefix wins, so `content-plan/` beats `content/` |
| `bots` | A pull request opened by this bot account belongs to the agent |
| `not_agents` | Branch prefixes or bot logins that are people's work or out of scope. Attributed, never rated |
| `default_agent` | Optional. Any other branch belongs to this agent. Use it only when almost all unlabelled work comes from one agent; the report lists every branch prefix that fell to the default so a person can check it |
| `owners` | Who answers for each agent: a name or a role, one line |
| `default_owner` | Optional. Who answers for any agent without an `owners` entry, for example the founder of a small team |
| `aliases` | Other spellings of an agent's name, each pointing to the name the map uses. A pull request whose `Agent:` line, label or map entry gives the alias is counted as that agent. An alias cannot point to another alias, to itself, or be used as an agent name elsewhere in the map |

Every key is optional; an empty or missing file changes nothing. Agent names use lower-case letters, digits and `. _ / -`. Unknown keys are refused, so a typo is reported rather than ignored. `$comment` may hold a note.

The command line reads the file from the repository's default branch through the API, or from `--map FILE`; `--no-map` ignores it.

## Attribution order

1. An `Agent:`/`Ajan:` line or `agent:<name>` label in the pull request. The agent's own declaration always wins. `Agent: none` declares a person.
2. The map: `not_agents`, then `bots`, then `branch_prefixes`, then `default_agent`.

Whichever step gives the name, an alias in `aliases` is replaced by the agent it points to. Aliases fix spelling after the fact; an agent that always writes the same name (see [AGENT-INSTRUCTIONS.md](AGENT-INSTRUCTIONS.md)) does not need one.
3. A bot account with no map entry: attributed, no channel.
4. Otherwise unattributed (see data sufficiency in [COLLECTOR.md](COLLECTOR.md)).

The same order is used by `channels`, `pr`, `map` and `report`, so a pull-request comment and the weekly report always agree on whose work a pull request is.

## What the analysis reports

| Finding | Rule |
|---|---|
| Agents that worked | Every agent with at least one pull request closed since the window started, how it was recognised, closed pull requests inside the window, and the date of its last one |
| Not mapped | Branch prefixes and bot accounts whose pull requests no rule ties to an agent, with counts. Sources with at least 3 pull requests get a suggested map entry |
| Fell to the default | Branch prefixes whose pull requests were assigned to `default_agent`, with counts |
| Idle | Agents named in the map with no pull request closed in the whole lookback period (window plus held-back days) |
| No owner | Agents with work but no entry in `owners` |

## Checking pull requests

`python src/kefil_cli.py check --event "$GITHUB_EVENT_PATH" --map .github/kefil-map.json` looks at one open pull request and prints a GitHub warning when:

| Finding | Level |
|---|---|
| No `Agent:` line, no `agent:<name>` label and the author is not a bot account (unless the map marks its branch as `not_agents`). If the map already counts it through a branch prefix or the default agent, the warning says so | warning |
| The `Agent:` line names an agent the map does not know (only when the map names at least one agent) | warning |
| The `Agent:` line uses an alias; the pull request counts as the agent the alias points to | notice |
| A cause line that names no pull request, such as `Cause: unknown` | warning |

It never fails: the exit code is 0 for every finding, and an invalid map file is reported as a warning too. It reads the pull request from the event payload and the map from the checkout, so it needs no token; `--repo` and `--number` read both through the API instead. The messages contain agent names only, never the description. This repository runs it in [.github/workflows/agent-lines.yml](../.github/workflows/agent-lines.yml).

## The report

`python src/kefil_cli.py report --repo owner/name --lang tr,en [--post]` writes one Markdown page for the person who answers for the agents:

1. **Who worked**: the map, one row per agent.
2. **How far each agent can be trusted**, in sentences: how many units were stopped in review and how many needed a fix later. For an agent with a rating, the prudent bound: at most so many in every 100 merged units may need a fix later (the 95% upper bound of PD escape). An agent with fewer than 30 units gets no estimate, only how many more units are needed. If information is missing, no agent gets an estimate and section 3 says what is missing.
3. **What needs your decision**: missing information, unmapped work, work that fell to the default agent, agents without an owner, idle agents, and agents with at least 10 units none of which was stopped (the agent may be very good, or no one may be looking).

The numbers behind every sentence are in a collapsed section at the end. With `--post`, the report is written to one open issue, found by a hidden marker and edited in place each week; earlier weeks stay in the issue's history. This needs `issues: write`.

The report contains agent names, counts, dates and the owners written in the map. It contains no pull-request titles, descriptions or diffs, and it stays in the repository that runs it ([DATA-BOUNDARY.md](DATA-BOUNDARY.md)).

## Scanning repositories

Before a map exists, a team often does not know where its agents are. `python src/kefil_cli.py scan --owner NAME` (every repository of an organization or user that the token can see; archived repositories and forks are skipped unless asked) or `scan --repos owner/a,owner/b` looks for four kinds of evidence in each repository:

| Evidence | Where | What it suggests |
|---|---|---|
| Pull requests | The last 90 days, analysed as above, with the repository's map if it has one | Agents that already open pull requests, and branch prefixes and bots still to map. Prefixes and bots that AI agents use by default (`claude/`, `codex/`, `copilot/`, `cursor/`, `devin/`, `gemini/`, `jules/`, `openhands/`) count as agent work even before they are mapped; any other prefix or bot is listed, not claimed. The newest days are not held back, because a scan looks for agents and does not measure them |
| Commits | The author, committer and `Co-Authored-By` lines of the newest 100 commits on the default branch in the same period | AI agents that work there, also when they push without a pull request. Only the agent's name and a count are printed. Commits are not measured: ratings still come from pull requests alone |
| Agent configuration | Instruction files (`CLAUDE.md`, `.claude/CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `.github/copilot-instructions.md`, `.cursorrules`, `.windsurfrules`) and agent definitions (`.claude/agents/*.md`, `.github/agents/*.md`, `.cursor/rules/*`) on the default branch | Which AI tools are set up to work there, and which defined agents never appear in pull-request history (often agents that run inside another agent; they need an owner, not a channel) |
| AI workflows | GitHub Actions workflows that call an AI model or agent: Claude Code Action, the Claude Agent SDK or CLI, OpenAI Codex or API, Gemini, Aider, GitHub Copilot CLI, or an Anthropic or OpenAI API key | Automation that acts as an agent; for each, whether it runs on a schedule and whether it can write (write permission, `git push`, `gh pr create`) |

The markers are heuristics, matched outside comment lines: a scan proposes, a person confirms. For each repository with agent work and no map the scan prints a starting map from the unmapped branch prefixes and bots, or says that there is nothing to suggest yet. When it finds no agent it says so, and that this is not proof that there is none; a repository it could not read is named as unknown. It reads file names, workflow files and the author lines of commits; no pull-request titles, descriptions, diffs, code, commit messages or people's names enter its output.

## Running it every week

Copy [examples/workflows/kefil-report.yml](../examples/workflows/kefil-report.yml) to `.github/workflows/` in your repository.
