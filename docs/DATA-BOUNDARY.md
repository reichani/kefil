# Data boundary

Kefil measures agents. It does not need, and must never publish, the work the agents did.

This document is the rule for what may enter this repository, its issues, its pull requests and its example data. Everything in a public repository, including unmerged pull requests, is visible to anyone.

## The principle: automatic inside, approved outside

Collection may be automatic inside the organization that runs Kefil. The collector, the Action and any scheduled report read that organization's own history in its own repository or workflow, and what they produce stays there.

Anything that leaves the organization leaves only as an aggregate table, and only after the organization's accountable human has approved it. This applies to this repository and to any other destination. Kefil prepares such a table but never sends it by itself. Kefil also collects nothing about who runs it or how often.

One automatic lookup is the exception, and it is on by default: the ecosystem, name and version of packages a pull request adds are sent to OSV.dev to find known vulnerabilities (see How aggregate data is shared below for exactly which packages). No counts, rates, descriptions or code are sent. An organization whose dependency names are themselves confidential, or that installs packages from a private registry, turns the lookup off with `osv: false`.

## May enter

- The method: formulas, priors, thresholds of the rating scale, and the code that computes them.
- Generic scenario descriptions, written so they apply to any organization.
- Aggregate counts per agent channel for a stated time window: closed, merged, caught and escaped pull requests.
- Computed rates and ratings derived from those counts: PD defect, PD escape, EL, rating.
- Synthetic example data, clearly labelled as synthetic.
- Results computed on public datasets, with their source and license cited.

## Must never enter

- Pull-request titles, descriptions, diffs, review comments or commit messages from a participating organization.
- Any content produced by the agents being measured (text, code, media).
- Personal data of anyone, including end users, customers, contributors or children.
- Internal business rules, quality thresholds or calibration values of a participating organization's own product.
- Names of a participating organization's customers, partners or staff, unless they have agreed in writing.
- Secrets of any kind: tokens, keys, credentials, internal URLs.

## How aggregate data is shared

A participating organization runs Kefil inside its own repository. The collector (`src/kefil_cli.py`, or the GitHub Action) reads pull-request descriptions and file paths there and outputs only counts, rates and the comment on that organization's own pull request ([COLLECTOR.md](COLLECTOR.md)). The only data that leaves that environment is the ecosystem, name and version of packages a pull request adds, sent to OSV.dev to look up known vulnerabilities. From `package-lock.json`, only packages resolved from the public npm registry (or with no resolved URL) are sent; linked, local and git packages are not. From `package.json` and `requirements*.txt`, every dependency pinned to one exact version is sent, because these files do not say which registry the package comes from; ranges, URLs and local paths are not sent. An organization that uses a private registry should therefore turn the lookup off (`osv: false`). Only the aggregate table (counts and computed rates per channel, per window) may be copied here, and only after the accountable human of that organization has approved it. Channel names may be replaced with neutral labels.

## Automatic check

Every pull request to `main` runs `scripts/check_data_boundary.py` (workflow `data-boundary`). It reads only what the pull request adds: the added lines of the diff, the messages of its commits, and its title and description. It fails the pull request when it finds:

- secrets: private keys, GitHub, AWS, Google, Slack, Stripe, Anthropic, OpenAI, npm and PyPI tokens, JSON web tokens, and a password written into a URL;
- personal data: e-mail addresses, Turkish mobile numbers, and Turkish national ID numbers, IBANs and payment card numbers that pass their checksums;
- internal URLs: private IP addresses, and hosts ending in `.internal`, `.local`, `.lan`, `.corp`, `.intranet` or `.home.arpa`;
- under `data/participants/`: any file other than an aggregate CSV table or a README, a column outside the list of aggregate columns in the script, or a cell that is neither a number, a date, a true/false value nor a short plain label.

It only warns about a secret-looking name written with a literal value (`api_key = "..."`), other phone numbers, a bare private IP address and a URL whose host has no dot.

It does not treat these as problems: addresses at the domains reserved for examples (`example.com`, `example.org`, `example.net` and any host with an `example` label), GitHub and Anthropic no-reply addresses, `localhost` and `127.0.0.1`, placeholders such as `${SECRET}` or `<password>`, the test card numbers that payment networks publish, and git trailers such as `Signed-off-by:` in commit messages, which carry the author's own address for the DCO.

When a match is intended, for example a test sample or a clearly synthetic address in a demo, write `kefil-boundary: allow` followed by the reason on the same line. The check then lists the line as allowed instead of failing, so the reviewer still sees it.

Three limits matter:

- The check never prints a value it found, only its kind and place, because the job log of a public repository is public too.
- It cannot recognise a participating organization's pull-request titles, descriptions, code, or customer and staff names in free text. Those are caught only through the `data/participants/` rules above and by the maintainer's review.
- It runs after the push. Anything in a pushed branch or a pull-request description is already public, so a failure means: remove it, rotate any secret, and report it as SECURITY.md says. The check stops it from being merged; it cannot unpublish it.

The workflow runs the checker as it is on `main`, not the copy in the pull request, so a pull request cannot weaken the check that judges it. A change to the checker takes effect once it is merged; its unit tests (`tests/test_data_boundary.py`) run on the pull request itself.

## When in doubt

Leave it out. A missing data point can be added later; a published one cannot be withdrawn.
