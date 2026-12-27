# Risk engine

This document is the specification of `src/risk_engine.py`. Every number the engine produces can be reproduced by hand from it. If the code and this document disagree, the code has a bug.

## Two layers

| Layer | Question | Input | Output |
|---|---|---|---|
| Channel | How far can this agent be trusted? | The agent's closed pull requests in a lookback window | PD defect, PD escape, PD fail, rated or not rated (NR) |
| Pull request | How risky is this change, given the agent's history? | The channel history and the files and lines of one pull request | Decision, rating, EAD, LGD, expected loss |

## Channel layer

Counts for one agent channel in the window: `closed`, `caught` (closed without merge; a unit sent back and merged later counts as merged), `escaped` (merged, later reverted or fixed, linked with `Cause: #NNN` or `Neden: #NNN`, or by GitHub's own revert pull request; see `src/trailers.py`). `merged = closed − caught`.

All rates use the Jeffreys prior Beta(0.5, 0.5). For `k` events in `n` trials the posterior is Beta(k + 0.5, n − k + 0.5); the engine reports its mean and its 95% quantile (upper bound).

- PD defect = rate of `caught` in `closed`.
- PD escape = rate of `escaped` in `merged`.
- PD fail = rate of `caught + escaped` in `closed`.

A channel with fewer than 30 closed pull requests is not rated (NR).

**Why 30?** This is a conservative starting governance threshold, not a mathematically necessary sample size or an empirically validated cutoff. The posterior exists from the first observation; uncertainty contracts continuously, depends on the observed events, and does not suddenly disappear at 30. With zero observed failures, the current engine's 95% upper bound is about 77.1% after one PR, 30.6% after five, 17.1% after ten and 6.2% after thirty. Pilot evidence should be used to review this policy separately from the statistical model.

### Advisory progress (not a rating)

The CLI, weekly report and PR comment also show a provisional PD fail signal over attributable closed PRs, including the hold-back period, using the same Jeffreys calculation. A zero-observation channel shows no estimate. Recent merges have had less time to reveal escapes: this signal is not a performance guarantee, a rating, or an input to `evaluate_pr`. The PR being reviewed is excluded from its own history. The mature counts, data-sufficiency gates, R4 and vulnerability blocks, and review decisions are unchanged.

The progress indicator shows the number of additional mature PRs needed now, held-back PRs, data coverage and a conditional eligibility date (UTC). It first checks when already closed PRs age into the rolling measured window, accounting for expirations. Otherwise, with at least three closures in the last 28 days and a lookback of at least 28 days, it projects a constant closure pace for at most 90 days (daily resolution). No date is shown when measured data sufficiency fails or is unavailable, or when the pace cannot reach the threshold within that horizon. Actual data quality and actual PR outcomes must be checked again at rating time; the date is not a promise of a rating.

### Data sufficiency

Enough counts are not the same as complete counts. Missing information does not stop the calculation; it makes the agent look safer than it is, because unattributed work and unlinked fixes drop out of the counts. So, when it is measured, Kefil checks three things before it rates a channel. A channel that falls short is not rated (NR), with the reason and how to fill the gap.

| Check | Measured as | Starting threshold | Why this value |
|---|---|---|---|
| Window | Days in the measured window, after the hold-back period | at least 60 | Late escapes need time to show; 90 days with 7 held back is recommended, 60 is the floor |
| Attribution | Of all closed units in the repository or process in the window, the share whose author kind is known: a bot account, or an `Agent:` / `Ajan:` line (`Agent: none` declares a person) | at least 80% | With 80% attributed, a channel's closed count can be understated by at most a quarter (1 / 0.8 = 1.25) |
| Cause links | Of the fix and revert units merged in the window, the share that names the unit it fixes (`Cause:` / `Neden:` line or a GitHub revert) | at least 50% | Escapes are rare and weigh most; below half linked, the unlinked fixes could more than double the escape count |

Shares are compared in whole numbers (`attributed × 100 ≥ 80 × total`), so 12 of 15 passes exactly. A measure that was not taken is not checked: counts typed into the calculator are taken as they are. With no fixes in the window there is nothing to link, and the cause check passes. The thresholds are starting values, to be revisited after the first two pilots. These checks bound what is missing from the counts; how many defects the counts actually miss or wrongly include is measured separately, without changing the engine, as described in [CAPTURE-QUALITY.md](CAPTURE-QUALITY.md).

## Pull-request layer

At the moment a pull request is opened, review has not happened yet, so the relevant probability is that the change is defective at all, caught or not. The pull-request layer therefore uses the 95% upper bound of PD fail.

**Exposure (EAD)**, between 0 and 1:

- size = min(1, log10(1 + lines changed) / log10(1 + 2000))
- breadth = min(1, files changed / 20)
- EAD = 0.5 × size + 0.5 × breadth, plus 0.10 if code files change and no test file does (documentation-only changes get no penalty), capped at 1.

**Severity (LGD)** comes from the most severe path class touched:

| Class | LGD | Default patterns |
|---|---|---|
| R4 | 0.90 | CI and repository control: `.github/workflows/`, `.github/actions/`, `CODEOWNERS`, `.github/dependabot.yml`, `.gitlab-ci.yml`, `.gitlab/`, `.circleci/`, `Jenkinsfile`. Secrets and keys: `.env` and `.env.*` files, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `id_rsa*`, `id_ed25519*`, `.npmrc`, `.pypirc`, `.netrc`, paths containing `secret` or `credential`; `.htpasswd`, `id_ecdsa`, `id_dsa`, `*.jks`, `*.keystore`, `*.kdbx`, `*.ppk`, `*.tfstate`, `*service-account*.json`, `*firebase-adminsdk*.json`. Data files (`.txt`, `.json`, `.yaml`, `.yml`, `.toml`, `.ini`, `.cfg`, `.conf`, `.properties`, `.csv`, `.xls`, `.xlsx`) named `password`, `passwd`, `api-key`, `sifre`, `parola` or `gizli`, or whose name ends in `passwords`, `api-keys`, `sifreler`, `sifreleri`, `parolalar` or `parolalari`, or contains `gizli-anahtar`, `api-anahtar` or `kimlik-bilgi` (also with `_`). Folders `gizli/`, `sifreler/`, `parolalar/` |
| R3 | 0.70 | `auth/`, `payments/`, `billing/`, `migrations/`, `infra/`, and the Turkish folder names `giris/`, `kimlik/`, `kimlik-dogrulama/`, `oturum/`, `yetki/`, `yetkilendirme/`, `odeme/`, `odemeler/`, `fatura/`, `faturalar/`, `faturalama/`, `tahsilat/`, `veritabani/`, `goc/`, `gocler/`, `altyapi/` |
| R2 | 0.45 | `src/`, `lib/`, `app/`, `api/`, dependency manifests and lock files |
| R1 | 0.20 | everything else (documentation, assets) |

Paths are compared in lower case after resolving `./`, `..`, repeated slashes and back slashes, so `.github//workflows/x.yml` or `src/../.env` is classed like `.github/workflows/x.yml` or `.env`. Accents are dropped and the Turkish dotless ı is read as i, so `şifre.json`, `ŞİFRE.json` and `sifre.json` are one name, and so are `ödeme/` and `odeme/`. A password-reset source file (`src/sifre_sifirla.py`, `src/reset_password.py`) is ordinary code: only the data files listed above are blocked. Organizations can replace these patterns with their own.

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
2. **HUMAN_REVIEW_REQUIRED** if the channel is not rated (fewer than 30 closed pull requests, or a data sufficiency check failed). No rating is given.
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
- `tests/test_golden.py` locks every constant above and the engine's full output on a grid of channel histories and changes against `tests/golden/engine_outputs.json`. Changing a number therefore means changing this document, the fixture (`python scripts/make_golden.py`) and the code in the same reviewed pull request.
- Published tables are checked against these formulas in `tests/test_data_integrity.py`, and their SHA-256 checksums are listed in `data/SHA256SUMS` (verify a copy with `sha256sum -c data/SHA256SUMS`).
- Vulnerability scores for new dependencies come from OSV.dev ([COLLECTOR.md](COLLECTOR.md#dependency-vulnerabilities-srcosvpy)); npm and PyPI today. This sends dependency names and versions, never source code, to an external service; see `docs/DATA-BOUNDARY.md`.
