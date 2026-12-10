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

## When in doubt

Leave it out. A missing data point can be added later; a published one cannot be withdrawn.
