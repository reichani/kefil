# Kefil

Credit-risk ratings for the AI agents small teams depend on.

*Kefil* is Turkish for a guarantor, the person who stands surety for a loan. The idea behind this project is simple: every AI agent that does work in your organization should have a kefil, a named human who answers for what the agent ships. Kefil gives that person a number to stand behind.

## What it does

Kefil rates AI agents that have write access to something your organization depends on: a repository, a shared drive, an inbox. Pull-request history is the first data source it reads, because it is already structured and auditable.

For each agent channel, Kefil estimates:

- **PD (probability of default):** how often the agent's work is defective, and how often a defect slips past review into the main branch.
- **EL (expected loss)** for each pull request the agent opens: PD weighted by how much the change touches (its exposure) and how bad a failure in that area would be (its severity).
- **A rating and a review decision** for that pull request. A channel itself is either rated or not rated (NR): it needs at least 30 closed units of work before its pull requests get a rating.

Today Kefil is a Python engine with no dependencies, a browser calculator and a plain-language pull-request comment. Running it automatically in a repository as a GitHub Action is the next step (see Status). Agents that should be working but leave no trace are found when the agent map is drawn up with the team; detecting them automatically is planned. Kefil needs no paid service and no external server.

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

## What Kefil needs from your repository

- Pull-request history, read through the GitHub API.
- A way to tell which agent made each pull request: a bot account, or an `Agent: <name>` line. Kefil also reads `Ajan:`, so a team does not have to change the convention it already uses.
- A way to tell what each fix fixes: a `Cause: #NNN` (or `Neden: #NNN`) line in the fix pull request, or GitHub's own revert pull request. This is how an escape is counted.
- Kefil checks that this information is complete enough before it rates a channel (at least 80% of work attributed, at least half of fixes linked, a window of at least 60 days). If it is not, the channel is reported as not rated, with what is missing and how to fill it in. See [data sufficiency](docs/RISK-ENGINE.md#data-sufficiency).
- A short record of your agents: who owns each one, where it can write and how its work is checked. Until Kefil collects this itself, it is drawn up as an agent map with the team.

## Status

Kefil has been running as a prototype inside one small organization since December 2026, where it reads several months of agent pull-request history every week. This repository is the open, organization-independent version and is being built in the open.

Available now:

- The risk engine (`src/risk_engine.py`), specified formula by formula in [docs/RISK-ENGINE.md](docs/RISK-ENGINE.md), with scenario tests that run on every pull request.
- External validation of the PD method on the public AIDev dataset of agent-authored pull requests: [benchmarks/aidev](benchmarks/aidev/README.md).
- A browser [calculator](https://reichani.github.io/kefil/) and the plain-language pull-request comment (`src/plain_language.py`) in English and Turkish, with a [guide](docs/GUIDE.md) for each decision. The browser engine is tested to give exactly the same results as the Python engine.

Next:

1. A test kit a small organization can run in an afternoon on an agent connected to its inbox or shared drive, starting with instructions hidden in emails and documents. Results feed the same PD and rating method.
2. A GitHub Action that collects history, rates each agent pull request and comments on it, in advisory mode first.
3. A catalog of agent failure scenarios, mapped to published taxonomies of multi-agent failure.
4. A governance playbook for small teams: how to choose human-review thresholds, register agents and act on a rating, without a consultant or a risk department.
5. A seeded-defect gate test. Now and then a deliberately flawed change is submitted on purpose, and Kefil records whether the review gate caught it. A gate that never rejects anything may be rubber-stamping, and with rare defects the observed rates cannot tell the two apart. Seeding gives a known denominator: seed ten flawed changes, see seven caught, and the gate's detection rate is measured rather than assumed. Suggested by a reader of the first public write-up.

## Try it

1. Open the [calculator](https://reichani.github.io/kefil/) (English and Turkish). Answer two questions about the AI tools your team uses, then enter one agent's counts for a lookback window (closed, caught before taking effect, escaped afterwards), optionally describe one of its pull requests, and read the result in plain language. It runs entirely in your browser and sends nothing anywhere. Three synthetic example agents are built in.
2. See what Kefil would say on real-looking pull requests in the [synthetic demo](examples/demo/README.md): one comment for each of the five decisions.
3. Read [what to do with a result](docs/GUIDE.md) ([Türkçe](docs/GUIDE.tr.md)).

To try it on your own agents with help, or if you have no one technical to set it up, open an issue with the [Try Kefil](https://github.com/reichani/kefil/issues/new?template=try-kefil.md) template or message the maintainer on [LinkedIn](https://www.linkedin.com/in/reichanimpram). You do not need to share code or pull-request contents to start a conversation.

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
| `docs/index.html`, `docs/*.js` | The browser calculator, published with GitHub Pages. `docs/kefil-engine.js` and `docs/kefil-explain.js` are tested to match the Python code exactly. |
| `examples/demo/` | Synthetic demo data and the comments generated from it. |
| `scripts/` | Regenerate derived files: `make_golden.py` (engine fixture), `make_manifest.py` (data checksums), `make_demo.py` (demo and calculator examples). Run the one that matches your change; the tests say when one is needed. |
| `tests/` | Golden outputs, data integrity, browser parity, demo and plain-language tests. |

To open the calculator locally, serve the `docs/` folder (for example `python -m http.server -d docs`) and visit `http://localhost:8000`.

## Contributing

Contributions are welcome under the terms in [CONTRIBUTING.md](CONTRIBUTING.md). Every commit must carry a `Signed-off-by` line (Developer Certificate of Origin).

## Maintainer

Reyhan Açar
