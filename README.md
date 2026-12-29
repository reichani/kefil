# Kefil

Credit-risk ratings (AAA to D) for the AI agents small teams depend on.

[![Try the calculator](https://img.shields.io/badge/try-browser%20calculator-blue)](https://reichani.github.io/kefil/)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue)](LICENSE)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-green)](#for-developers)

*Kefil* is Turkish for a guarantor, the person who stands surety for a loan. The idea behind this project is simple: every AI agent that does work in your organization should have a kefil, a named human who answers for what the agent ships. Kefil gives that person a number to stand behind.

Know how often each agent's work fails, and how closely to review its next change. Kefil estimates each agent's PD (probability of default) and each pull request's EL (expected loss) from the agent's own pull-request history, using the low-default-portfolio method from credit risk. It needs no paid service and no server of its own; besides GitHub it uses only the free OSV.dev vulnerability database, which can be turned off.

**Quickstart: scan, map, measure.**

1. **Scan (five minutes, read-only, nothing to install).** Find out where agents already work in your repositories, before you change anything:

   ```sh
   git clone https://github.com/reichani/kefil.git
   python3 kefil/src/kefil_cli.py scan --owner YOUR-ORG-OR-USER --lang en
   ```

   Kefil lists the agents that opened pull requests in the last 90 days, the agent instruction files and AI workflows it found, the work it could not tie to any agent, and a proposed agent map for each repository. It reads file names and workflow files only, never code or pull-request text. A token (`GITHUB_TOKEN`) is needed only for private repositories; see [step 2 below](#run-it-on-your-repository).
2. **Map.** Add the proposed map as `.github/kefil-map.json` in a pull request. Merging it is your confirmation of which work belongs to which agent and who answers for it ([docs/AGENT-MAP.md](docs/AGENT-MAP.md)).
3. **Measure.** Copy [examples/workflows/kefil.yml](examples/workflows/kefil.yml) to `.github/workflows/kefil.yml`, and give your agents the instructions in [docs/AGENT-INSTRUCTIONS.md](docs/AGENT-INSTRUCTIONS.md) so each fix names what it fixes (`Cause: #<number>`). Kefil then comments on every agent pull request and, with [the weekly workflow](examples/workflows/kefil-report.yml), writes one plain-language report. It never merges anything and, with `fail-on: never`, never fails a check.

A rating needs at least 30 closed pull requests per agent, so the scan and the map are where a new team gets value on day one. No repository yet? Open the [calculator](https://reichani.github.io/kefil/).

From the first closed PR, `channels`, the weekly report and PR comments also show a provisional performance signal (observed outcomes and the existing Jeffreys estimate/95% upper bound), including PRs still in the hold-back. They show progress toward rating eligibility, missing data and a conditional UTC date when the available closure history supports one. No estimate is shown for zero observations. The early signal never reduces required human review or changes the rating thresholds; 30 is a starting policy threshold, not a statistical law. [Method and limitations](docs/RISK-ENGINE.md#advisory-progress-not-a-rating).

**See what Kefil is doing.** Each CLI command prints real processing stages to stderr, keeping JSON/CSV output clean. The GitHub Action shows a separate, run-specific live status comment for recognised agent PRs when posting is enabled, followed by the usual review result. Completed, running, skipped, unavailable and not-run steps are distinguished; a completed analysis is never approval. The Actions job summary shows the final execution status even on advisory errors. Use `languages: tr,en` for both languages, `live-progress: false` to avoid the additional status comment, or CLI `pr --post --live-progress` to opt in. [Process experience and limitations](docs/PROCESS-STATUS.md).

**What it looks like.** This is the comment Kefil wrote on one of its own pull requests ([#27](https://github.com/reichani/kefil/pull/27)). The agent had no rated history yet, so Kefil asks a person to read the change:

> **Kefil: This agent cannot be rated yet**
>
> Its history is too short for a rating. Someone should read every change.
>
> Why:
> 1. This agent has 0 closed pull requests in the period; a rating needs at least 30.
> 2. The change is 4 lines in 1 file.
>
> *Kefil does not decide; you do.*

The same comment follows in Turkish, with a table of the numbers behind it. Comments for all five decisions are in the [synthetic demo](examples/demo/README.md).

## What it does

Kefil rates AI agents that have write access to something your organization depends on: a repository, a shared drive, an inbox. Pull-request history is the first data source it reads, because it is already structured and auditable.

For each agent channel, Kefil estimates:

- **PD (probability of default):** how often the agent's work is defective, and how often a defect slips past review into the main branch.
- **EL (expected loss)** for each pull request the agent opens: PD weighted by how much the change touches (its exposure) and how bad a failure in that area would be (its severity).
- **A rating and a review decision** for that pull request. A channel itself is either rated or not rated (NR): it needs at least 30 closed units of work before its pull requests get a rating.

Today Kefil is a Python engine with no dependencies, a collector that reads a repository's pull-request history, an agent map and a weekly plain-language report, a GitHub Action that comments on each agent pull request, a browser calculator and a plain-language comment in English and Turkish. The Action is advisory: it comments but does not fail checks unless you ask it to. Agents named in the agent map that closed no pull request in the period are listed as idle in the weekly report; agents that work outside a repository (an inbox, a shared drive) are still found when the agent map is drawn up with the team. Kefil needs no paid service and no server of its own; besides GitHub it uses only the free public OSV.dev database of known vulnerabilities, which can be turned off.

## Who it is for

Small organizations that already let AI agents act on their behalf: solo founders, nonprofits, clinics, small studios and co-ops. Some of these agents open pull requests; many more read and send email, edit documents or update records. These teams usually have no risk function and no budget for an audit, but they carry the same accountability as a larger organization when an agent's change reaches users.

## How it works

Kefil borrows the vocabulary of credit risk, where the question "how far can we trust this borrower, and what do we lose if we are wrong?" has well-tested answers. The full specification, from which every number can be reproduced by hand, is [docs/RISK-ENGINE.md](docs/RISK-ENGINE.md).

| Credit risk | Kefil |
|---|---|
| Borrower | An agent channel: one agent doing one kind of work in one repository or process |
| Default | A defect in a unit of the agent's work (in a repository, a pull request) |
| Probability of default (PD) | Three rates estimated from the channel's own history: PD defect, PD escape and PD fail |
| Exposure at default (EAD) | How much one change touches, from 0 to 1: its size, its breadth, and whether code changed without a test |
| Loss given default (LGD) | How severe a defect in the touched area would be, from the most sensitive path class R1 to R4 |
| Expected loss (EL) | PD fail (95% upper bound) × EAD × LGD, banded into ratings AAA to D |

Kefil works in two layers.

**Channel layer: how far can this agent be trusted?** For one agent channel and a lookback window (for example the last 90 days, holding back the most recent 7 so that late problems can surface), Kefil counts:

| Input | Definition |
|---|---|
| Closed | Units of work that reached an outcome in the window: merged and closed-without-merging pull requests (or, outside a repository, drafts approved and rejected) |
| Caught | Closed units that never took effect: pull requests closed without merging (outside a repository, rejected drafts). A unit sent back in review and merged later counts as merged, not caught |
| Escaped | Merged units that later needed a fix or a revert, linked to their cause with a `Cause: #NNN` line |

From these, with `merged = closed − caught`:

- **PD defect** is the rate of caught in closed: how often review stops the agent's work.
- **PD escape** is the rate of escaped in merged: how often defects get past review. This is the failure users feel.
- **PD fail** is the rate of caught plus escaped in closed: how often a unit of work is defective at all.

Small organizations have little data, and zero observed escapes is not proof of zero risk. Kefil therefore uses the low-default-portfolio approach from credit risk: every rate is estimated with a Jeffreys prior, Beta(0.5, 0.5); decisions use the 95% upper bound, not the point estimate; and a channel with fewer than 30 closed units in the window is reported but not rated (NR).

**Pull-request layer: how risky is this change?** When a pull request is opened, review has not happened yet, so the relevant probability is that the change is defective at all. Kefil multiplies the channel's PD fail upper bound by the change's EAD and LGD to get its expected loss, maps that to a rating, and returns one decision:

| Order | Condition | Decision |
|---|---|---|
| 1 | The change touches an R4 path (CI and repository control such as workflows and CODEOWNERS, secrets and key files) or adds a dependency with CVSS 9.0 or higher | BLOCK |
| 2 | The channel is not rated (NR): too little history, or information too incomplete to trust the counts | HUMAN_REVIEW_REQUIRED |
| 3 | Rating AAA or AA | LIGHT_REVIEW |
| 3 | Rating A or BBB | STANDARD_REVIEW |
| 3 | Rating BB, B, C or D | STRICT_HUMAN_GATE |

Kefil never merges anything. It tells a person how much care a change needs, and why.

## Map first, then measure

Kefil does not rate an agent until a person has confirmed which work is that agent's. `kefil_cli.py map` lists every agent that worked in the repository, how it was recognised (an `Agent:` line, a bot account or a branch prefix), and what is still unmapped; a person confirms the answer in `.github/kefil-map.json`, a small file reviewed like any other change. `kefil_cli.py report` then writes a weekly plain-language report to one issue: who worked, how far each agent can be trusted, and what needs a decision. Teams that name their branches by agent (`content/`, `claude/`) need no new habit. Not sure where your agents are? `kefil_cli.py scan --owner NAME` looks across all your repositories for agent pull requests, agent instruction files and workflows that call an AI model, and proposes a map for each. See [docs/AGENT-MAP.md](docs/AGENT-MAP.md) and the [weekly workflow](examples/workflows/kefil-report.yml).

## What Kefil needs from your repository

- Pull-request history, read through the GitHub API.
- A way to tell which agent made each pull request: a bot account, an `Agent: <name>` line, a label `agent:<name>`, or a branch prefix or bot account in the agent map. Kefil also reads `Ajan:`, so a team does not have to change the convention it already uses; `Agent: none` declares that a person made the change. Pull requests without any of these are not rated and are counted as unattributed.
- A way to tell what each fix fixes: a `Cause: #NNN` (or `Neden: #NNN`) line in the fix pull request, or GitHub's own revert pull request. This is how an escape is counted.
- Kefil checks that this information is complete enough before it rates a channel (at least 80% of work attributed, at least half of fixes linked, a window of at least 60 days). If it is not, the channel is reported as not rated, with what is missing and how to fill it in. See [data sufficiency](docs/RISK-ENGINE.md#data-sufficiency).
- A short record of your agents: who owns each one, where it can write and how its work is checked. Until Kefil collects this itself, it is drawn up as an agent map with the team.

## Status

Kefil has been running as a prototype inside one small organization since December 2026, where it reads several months of agent pull-request history every week. This repository is the open, organization-independent version and is being built in the open.

Available now:

- The risk engine (`src/risk_engine.py`), specified formula by formula in [docs/RISK-ENGINE.md](docs/RISK-ENGINE.md), with scenario tests that run on every pull request.
- External validation of the PD method on the public AIDev dataset of agent-authored pull requests: [benchmarks/aidev](benchmarks/aidev/README.md).
- The collector and command line (`src/collector.py`, `src/kefil_cli.py`), specified in [docs/COLLECTOR.md](docs/COLLECTOR.md), and the GitHub Action (`action.yml`), advisory by default. Kefil rates its own pull requests with it.
- A browser [calculator](https://reichani.github.io/kefil/) and the plain-language pull-request comment (`src/plain_language.py`) in English and Turkish, with a [guide](docs/GUIDE.md) for each decision. The browser engine is tested to give exactly the same results as the Python engine.

Next:

1. A test kit a small organization can run in an afternoon on an agent connected to its inbox or shared drive, starting with instructions hidden in emails and documents. Results feed the same PD and rating method.
2. A catalog of agent failure scenarios, mapped to published taxonomies of multi-agent failure.
3. A governance playbook for small teams: how to choose human-review thresholds, register agents and act on a rating, without a consultant or a risk department.
4. A seeded-defect gate test. Now and then a deliberately flawed change is submitted on purpose, and Kefil records whether the review gate caught it. A gate that never rejects anything may be rubber-stamping, and with rare defects the observed rates cannot tell the two apart. Seeding gives a known denominator: seed ten flawed changes, see seven caught, and the gate's detection rate is measured rather than assumed. Suggested by a reader of the first public write-up.

## Run it on your repository

Three steps, about ten minutes. Kefil needs no package installation. It talks to GitHub's own API and, to check the dependencies a pull request adds, to OSV.dev (public package names and versions only; `osv: false` or `--no-osv` turns this off).

**1. Mark agent work.** Ask each agent (in its instructions, or in your pull-request template) to end its pull-request descriptions with a line naming it, and fix pull requests with a line naming the pull request they fix:

```
Agent: docs-helper
Cause: #123
```

A label `agent:docs-helper` works too, `Ajan:` and `Neden:` are read as well, and reverts made with GitHub's Revert button are linked automatically. Mark a person's pull request with `Agent: none`; pull requests with no line at all are not rated and are counted as unattributed, which can stop a channel from being rated (see data sufficiency above). Lines inside code blocks and unfilled placeholders such as `Agent: <name>` are ignored, so a pull-request template can show the format safely.

Start on the first day: a fix merged without a `Cause:` line cannot be linked to the change it repaired later, so its escape is never counted. Write the line also when a person noticed the problem and asked the agent to fix it. `Cause: unknown` counts as a fix that is not linked; use it only when the cause cannot be found. Ready-made instructions to paste into an agent's instruction file, in English and Turkish, are in [docs/AGENT-INSTRUCTIONS.md](docs/AGENT-INSTRUCTIONS.md), and a pull-request template in [.github/pull_request_template.md](.github/pull_request_template.md). An optional `Detected-by: person` (or `check`) line records how a problem was found; Kefil does not read it yet.

**2. See your agents' history** from any computer with Python 3.10 or later (`python3 --version`):

```sh
git clone https://github.com/reichani/kefil.git
export GITHUB_TOKEN=...   # see below
python3 kefil/src/kefil_cli.py channels --repo your-org/your-repo
```

Without a token GitHub allows 60 requests an hour, enough for a small public repository. For a private repository, or a busy one, create a token: a fine-grained token with read access to "Pull requests" on that repository, or a classic token (the `repo` scope for a private repository, none for a public one).

This prints, for each agent channel over the last 90 days (the newest 7 left out so late fixes can surface), how many pull requests were closed, caught in review and escaped, with PD and whether the channel can be rated yet. To rate one pull request and see the comment Kefil would write:

```sh
python3 kefil/src/kefil_cli.py pr --repo your-org/your-repo --number 42
```

Add `--format json` or `--format csv` to `channels` for a table, `--agent-keys` and `--cause-keys` if your agents write the lines with other keywords (default `Agent,Ajan` and `Cause,Neden`), and `--help` for every option. `--input prs.json` reads the history from a JSON list of pull requests (GitHub API format) instead of the API; `--repo` is still required, and `pr` still reads the pull request being rated and its files from the API.

**3. Comment on every agent pull request.** Copy [examples/workflows/kefil.yml](examples/workflows/kefil.yml) to `.github/workflows/kefil.yml` in your repository. From the next pull request on, Kefil comments with a review decision and keeps that one comment up to date as the pull request changes. It uses the workflow's own token, needs `pull-requests: write`, and does not fail checks (`fail-on: never`) until you choose `block` or `strict`; in that mode even a GitHub outage or rate limit only produces a warning. For pull requests from forks, which get a read-only token, the result is shown in the job summary instead of a comment. It uses the runner's Python 3.10 or later and installs Python 3.12 only if none is found (which then stays first on the job's PATH). If your organization allows only selected actions, add `reichani/kefil` to the allowed list. For production, pin `reichani/kefil@` to a full commit SHA.

The exact counting rules are in [docs/COLLECTOR.md](docs/COLLECTOR.md).

## Try it without a repository

1. Open the [calculator](https://reichani.github.io/kefil/) (English and Turkish). Answer two questions about the AI tools your team uses, then enter one agent's counts for a lookback window (closed, caught before taking effect, escaped afterwards), optionally describe one of its pull requests, and read the result in plain language. It runs entirely in your browser and sends nothing anywhere. Three synthetic example agents are built in.
2. See what Kefil would say on real-looking pull requests in the [synthetic demo](examples/demo/README.md): one comment for each of the five decisions.
3. Read [what to do with a result](docs/GUIDE.md) ([Türkçe](docs/GUIDE.tr.md)).

To try it on your own agents with help, or if you have no one technical to set it up, open an issue with the [Try Kefil](https://github.com/reichani/kefil/issues/new?template=try-kefil.md) template or message the maintainer on [LinkedIn](https://www.linkedin.com/in/reichanimpram). You do not need to share code or pull-request contents to start a conversation.

## Agent incident register

[docs/INCIDENTS.md](docs/INCIDENTS.md) ([Türkçe](docs/INCIDENTS.tr.md)) records publicly reported agent incidents and maps each one to the Kefil controls that would or would not have seen it, like the external loss-event data banks use in operational risk. It is a research register of desk reviews, not evidence of tested coverage.

[docs/INPUT-SOURCES.md](docs/INPUT-SOURCES.md) ([Türkçe](docs/INPUT-SOURCES.tr.md)) labels each of Kefil's inputs by whether the rated agent can write it, and proposes that the agent's own text never counts as evidence on its own. Design note only; the engine is unchanged.

## Data boundary

Kefil is designed so that measuring an agent never requires publishing what the agent worked on. See [docs/DATA-BOUNDARY.md](docs/DATA-BOUNDARY.md) for exactly what this repository may and may not contain.

## Security

To report a vulnerability, or content that should not be in this repository, see [SECURITY.md](SECURITY.md). Please do not use a public issue.

## License

| Component | License | Why |
|---|---|---|
| Code: risk engine, calculator, workflows, scripts (`src/`, `docs/*.js`, `docs/*.html`, `docs/*.css`, `tests/`, `scripts/`, `.github/`, `benchmarks/**/*.py`) | Apache License 2.0, see [LICENSE](LICENSE) | Permissive like MIT, so it can be used in private and public repositories and embedded in other tools. It also includes an explicit patent grant from every contributor and does not grant rights to the Kefil name, which protects users and the project as it grows. Running Kefil in your CI places no obligations on you. |
| Data derived from AIDev (`benchmarks/aidev/*.csv`) | CC BY 4.0 | Same license as the source dataset; keeps the attribution chain to the original research. |
| Participant aggregate tables (`data/participants/`) | CC BY 4.0 | Published only with the participating organization's approval; aggregate counts and rates only. |
| Synthetic demo data (`examples/`) | CC BY 4.0 | Invented for demonstration; free to reuse with attribution. |
| Governance playbook (planned) | CC BY 4.0 | So small organizations can adapt and share it freely, with attribution. |

Contributions come in under the same licenses through the Developer Certificate of Origin, with no contributor license agreement: contributors keep their copyright, and the code stays Apache 2.0. See [CONTRIBUTING.md](CONTRIBUTING.md#license-of-contributions).

## For developers

Kefil needs Python 3.10 or later and nothing else: the engine uses the standard library only. Node.js is optional and only needed to run the test that checks the browser calculator against the Python engine.

```sh
git clone https://github.com/reichani/kefil.git
cd kefil
python -m unittest discover -s tests -v
```

Use the engine from your own code by putting `src/` on the Python path (`PYTHONPATH=src`):

<!-- README-EXAMPLE-START -->
```python
from risk_engine import ChannelHistory, PullRequestChange, rate_channel, evaluate_pr
from plain_language import explain, render_comment

# One agent over a period: 139 closed pull requests, 13 caught in review, 2 escaped.
history = ChannelHistory(closed=139, caught=13, escaped=2)

channel = rate_channel(history)
print(channel.rated, round(channel.pd_fail.upper95, 3))   # True 0.157

change = PullRequestChange(files=["src/app.py", "tests/test_app.py"], lines_changed=80)
result = evaluate_pr(history, change)
print(result.decision, result.rating)                      # LIGHT_REVIEW AA

print(explain(history, change, "en")["title"])              # A light review is enough
comment = render_comment(history, change, langs=("en",))   # Markdown for a pull-request comment
```
<!-- README-EXAMPLE-END -->

Where things are:

| Path | What it is |
|---|---|
| `src/risk_engine.py` | The engine: channel layer (PD) and pull-request layer (EL, rating, decision). Defined in [docs/RISK-ENGINE.md](docs/RISK-ENGINE.md). |
| `src/trailers.py` | Reads the agent and cause lines a team already writes (`Agent:`/`Ajan:`, `Cause:`/`Neden:`) and GitHub revert pull requests. |
| `src/plain_language.py` | Plain-language explanation and pull-request comment, English and Turkish. |
| `src/osv.py` | Finds the dependencies a pull request adds (npm, PyPI) and their known vulnerabilities on OSV.dev. Defined in [docs/COLLECTOR.md](docs/COLLECTOR.md#dependency-vulnerabilities-srcosvpy). |
| `src/collector.py` | Reads closed pull requests (GitHub API or a JSON file) and counts closed, caught and escaped per channel. Defined in [docs/COLLECTOR.md](docs/COLLECTOR.md). |
| `src/kefil_cli.py` | Command line: `channels` (history per agent), `pr` (rate one pull request, optionally post the comment), `map` (which agents worked and what the map is missing), `report` (the weekly plain-language report) and `scan` (agent work across repositories). |
| `src/scan.py` | Repository scan: agent pull requests, agent configuration files and AI workflows across repositories. Defined in [docs/AGENT-MAP.md](docs/AGENT-MAP.md#scanning-repositories). |
| `src/agent_map.py`, `src/report.py` | The agent map (analyse, then a person confirms `.github/kefil-map.json`) and the weekly report. Defined in [docs/AGENT-MAP.md](docs/AGENT-MAP.md). |
| `action.yml`, `examples/workflows/kefil.yml` | The GitHub Action and the workflow to copy into your repository. `.github/workflows/kefil.yml` runs the Action on Kefil's own pull requests. |
| `docs/index.html`, `docs/*.js` | The browser calculator, published with GitHub Pages. `docs/kefil-engine.js` and `docs/kefil-explain.js` are tested to match the Python code exactly. |
| `docs/ONTOLOGY.md`, `docs/ontology.json` | Kefil's concepts, their relations, English and Turkish names, credit-risk counterparts and nearest concepts in published work. The JSON is the source; the test keeps it in step with the code. |
| `examples/demo/` | Synthetic demo data and the comments generated from it. |
| `scripts/` | Regenerate derived files: `make_golden.py` (engine fixture), `make_manifest.py` (data checksums), `make_demo.py` (demo and calculator examples), `make_ontology_md.py` (concept tables in docs/ONTOLOGY.md). Run the one that matches your change; the tests say when one is needed. |
| `tests/` | Golden outputs, data integrity, browser parity, demo and plain-language tests. |

To open the calculator locally, serve the `docs/` folder (for example `python -m http.server -d docs`) and visit `http://localhost:8000`.

## Contributing

Contributions are welcome under the terms in [CONTRIBUTING.md](CONTRIBUTING.md). Every commit must carry a `Signed-off-by` line (Developer Certificate of Origin).

## Maintainer

Reyhan Açar
