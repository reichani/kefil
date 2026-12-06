# Kefil

Credit-risk ratings for the AI agents small teams depend on.

*Kefil* is Turkish for a guarantor, the person who stands surety for a loan. The idea behind this project is simple: every AI agent that does work in your organization should have a kefil, a named human who answers for what the agent ships. Kefil gives that person a number to stand behind.

## What it does

Kefil rates AI agents that have write access to something your organization depends on: a repository, a shared drive, an inbox. Pull-request history is the first data source it reads, because it is already structured and auditable.

For each agent (or agent channel), Kefil estimates:

- **PD (probability of default):** how often the agent's work fails, and how often a failure slips past review into the main branch.
- **EL (expected loss):** PD weighted by how much damage the agent could do (its exposure) and how bad a failure in its area would be (its severity).
- **A rating** per agent, only when there is enough history to support one.

It also flags agents that are expected to run but leave no trace, so a silent agent is not mistaken for a safe one.

Kefil runs as a scheduled GitHub Actions workflow and writes its findings to an issue assigned to the accountable human. It needs no paid service and no external server.

## Who it is for

Small organizations that already let AI agents act on their behalf: solo founders, nonprofits, clinics, small studios and co-ops. Some of these agents open pull requests; many more read and send email, edit documents or update records. These teams usually have no risk function and no budget for an audit, but they carry the same accountability as a larger organization when an agent's change reaches users.

## How it works

Kefil borrows the vocabulary of credit risk, where these questions have well-tested answers.

| Credit risk | Kefil |
|---|---|
| Borrower | An agent or agent channel |
| Exposure at default (EAD) | Exposure class of what the agent can touch (M1 to M5) |
| Loss given default (LGD) | Risk class of the area it works in (R1 to R4) |
| Default | A defect in the agent's work |
| Probability of default (PD) | Defect rate and escape rate, estimated from pull-request history |
| Expected loss (EL) | PD × LGD × EAD |

Two rates are estimated per channel:

- **PD defect:** the share of the agent's closed pull requests that were caught as defective (closed without merging, or sent back) before reaching the main branch.
- **PD escape:** the share of merged pull requests that later needed a fix. This is the rate that matters most, because these failures reached users.

Small organizations have little data, and a channel with zero observed escapes is not proof of zero risk. Kefil therefore uses the low-default-portfolio approach from credit risk:

- Rates are estimated with a Jeffreys prior, Beta(0.5, 0.5).
- EL uses the 95% upper bound of PD escape, not the point estimate.
- A channel with fewer than 30 closed pull requests in the window is reported but not rated (NR).

EL = PD escape (95% upper bound) × mean(LGD × EAD).

## What Kefil needs from your repository

- Pull-request history, read through the GitHub API.
- An `Agent: <name>` line in each agent-authored pull request, so work can be attributed to the right channel.
- A `Cause: #NNN` line in each fix pull request, pointing to the pull request that introduced the problem. This is how an escape is counted.
- A short registry file listing your agents with their exposure class, risk class and expected run frequency.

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

1. Open the [calculator](https://reichani.github.io/kefil/) (English and Turkish). Enter three numbers about one agent, optionally describe one of its pull requests, and read the result in plain language. It runs entirely in your browser and sends nothing anywhere. Three synthetic example agents are built in.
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
