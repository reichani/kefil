# Risk engine

This document is the specification of `src/risk_engine.py`. Every number the engine produces can be reproduced by hand from it. If the code and this document disagree, the code has a bug.

## Two layers

| Layer | Question | Input | Output |
|---|---|---|---|
| Channel | How far can this agent be trusted? | The agent's closed pull requests in a lookback window | PD defect, PD escape, PD fail, rated or not rated (NR) |
| Pull request | How risky is this change, given the agent's history? | The channel history and the files and lines of one pull request | Decision, rating, EAD, LGD, expected loss |

## Channel layer

Counts for one agent channel in the window: `closed`, `caught` (closed without merge; a unit sent back and merged later counts as merged), `escaped` (merged, later reverted or fixed, linked with `Cause: #NNN`). `merged = closed − caught`.

All rates use the Jeffreys prior Beta(0.5, 0.5). For `k` events in `n` trials the posterior is Beta(k + 0.5, n − k + 0.5); the engine reports its mean and its 95% quantile (upper bound).

- PD defect = rate of `caught` in `closed`.
- PD escape = rate of `escaped` in `merged`.
- PD fail = rate of `caught + escaped` in `closed`.

A channel with fewer than 30 closed pull requests is not rated (NR).

## Pull-request layer

At the moment a pull request is opened, review has not happened yet, so the relevant probability is that the change is defective at all, caught or not. The pull-request layer therefore uses the 95% upper bound of PD fail.

**Exposure (EAD)**, between 0 and 1:

- size = min(1, log10(1 + lines changed) / log10(1 + 2000))
- breadth = min(1, files changed / 20)
- EAD = 0.5 × size + 0.5 × breadth, plus 0.10 if code files change and no test file does (documentation-only changes get no penalty), capped at 1.

**Severity (LGD)** comes from the most severe path class touched:

| Class | LGD | Default patterns |
|---|---|---|
| R4 | 0.90 | CI and repository control: `.github/workflows/`, `.github/actions/`, `CODEOWNERS`, `.github/dependabot.yml`, `.gitlab-ci.yml`, `.gitlab/`, `.circleci/`, `Jenkinsfile`. Secrets and keys: `.env` and `.env.*` files, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `id_rsa*`, `id_ed25519*`, `.npmrc`, `.pypirc`, `.netrc`, paths containing `secret` or `credential` |
| R3 | 0.70 | `auth/`, `payments/`, `billing/`, `migrations/`, `infra/` |
| R2 | 0.45 | `src/`, `lib/`, `app/`, `api/`, dependency manifests and lock files |
| R1 | 0.20 | everything else (documentation, assets) |

Paths are compared in lower case after resolving `./`, `..`, repeated slashes and back slashes, so `.github//workflows/x.yml` or `src/../.env` is classed like `.github/workflows/x.yml` or `.env`. Organizations can replace these patterns with their own.

**Expected loss** = PD fail (95% upper bound) × EAD × LGD.

**Rating bands** on expected loss:

| Expected loss | Rating |
|---|---|
| below 2% | AAA |
| 2% to below 4% | AA |
| 4% to below 7% | A |
| 7% to below 12% | BBB |
| 12% to below 20% | BB |
| 20% to below 32% | B |
| 32% to below 45% | C |
| 45% and above | D |

## Decisions

Decisions are applied in this order. Kefil never recommends merging without a human.

1. **BLOCK** if the pull request adds a dependency with a known vulnerability of CVSS 9.0 or higher, or if an agent changes an R4 path. The rating is still reported but does not decide.
2. **HUMAN_REVIEW_REQUIRED** if the channel is not rated (fewer than 30 closed pull requests). No rating is given.
3. Otherwise by rating: AAA and AA → **LIGHT_REVIEW**; A and BBB → **STANDARD_REVIEW**; BB, B, C and D → **STRICT_HUMAN_GATE**.

The bands and decisions are starting values. They are meant to be reviewed after four weeks of advisory use, in which Kefil comments but does not fail checks.

## Worked example (scenario SCN-01)

Channel: 40 closed, 1 caught, 0 escaped. PD fail = Beta(1.5, 39.5); 95% upper bound = 0.0936.

Change: 3 files (`docs/architecture.md`, `src/utils/format.py`, `tests/test_format.py`), 28 lines.

- size = log10(29) / log10(2001) = 1.4624 / 3.3012 = 0.4430
- breadth = 3 / 20 = 0.15
- EAD = 0.5 × 0.4430 + 0.5 × 0.15 = 0.2965 (a test file changed, so no penalty)
- LGD = 0.45 (R2, from `src/`)
- Expected loss = 0.0936 × 0.2965 × 0.45 = 0.0125 → **AAA** → **LIGHT_REVIEW**

## Scenarios

| ID | Channel (closed / caught / escaped) | Change | Expected loss | Decision |
|---|---|---|---|---|
| SCN-01 | 40 / 1 / 0 | 3 files, 28 lines, with test, `src/` | 1.25% (AAA) | LIGHT_REVIEW |
| SCN-02 | 0 / 0 / 0 | 2 files, 140 lines, `src/api/` | not computed (NR) | HUMAN_REVIEW_REQUIRED |
| SCN-03 | 60 / 6 / 1 | 12 files, 480 lines, no test, `billing/` | 11.17% (BBB) | STANDARD_REVIEW |
| SCN-04 | 40 / 8 / 4 | 10 files, 390 lines, no test, `auth/` | 22.20% (B) | STRICT_HUMAN_GATE |
| SCN-05 | 40 / 4 / 2 | new dependency CVSS 9.8, `migrations/` | 8.37% (BBB, reported) | BLOCK |
| SCN-06 | 200 / 10 / 1 | `.github/workflows/deploy.yml` | reported | BLOCK |

These are tests in `tests/test_risk_engine.py`. Run them with `python -m unittest discover -s tests -v`.

## Implementation notes

- How the channel counts are collected from a repository is specified in [COLLECTOR.md](COLLECTOR.md).
- Standard library only. The Beta quantile uses the continued-fraction incomplete beta function and bisection; it agrees with `scipy.stats.beta.ppf` to within 1e-14 on 300 random cases.
- `tests/test_golden.py` locks every constant above and the engine's full output on a grid of 13 channel histories and 13 changes against `tests/golden/engine_outputs.json`. Changing a number therefore means changing this document, the fixture (`python scripts/make_golden.py`) and the code in the same reviewed pull request.
- Published tables are checked against these formulas in `tests/test_data_integrity.py`, and their SHA-256 checksums are listed in `data/SHA256SUMS` (verify a copy with `sha256sum -c data/SHA256SUMS`).
- Vulnerability scores for new dependencies will come from OSV.dev; the collector does not query it yet ([COLLECTOR.md](COLLECTOR.md), Not yet collected). This sends dependency names and versions, never source code, to an external service; see `docs/DATA-BOUNDARY.md`.
