# Security policy

Kefil tells small teams how far to trust their AI agents. A tool in that position has to be trustworthy itself, so security reports are welcome and taken seriously.

## Supported versions

Kefil has no releases yet. Only the `main` branch is supported, and fixes land there.

## What counts as a security issue

- A way to make the risk engine return a better rating or a weaker decision than `docs/RISK-ENGINE.md` specifies, for example a path that should be R4 but is not blocked.
- A way for a pull request to change what runs in CI, read secrets, or write to the repository without review.
- Anything in this repository, its issues or its pull requests that breaks [docs/DATA-BOUNDARY.md](docs/DATA-BOUNDARY.md), such as content or personal data from a participating organization. Treat an accidental publication as a security issue: report it privately so it can be removed before it spreads.

Disagreements with the method itself (a prior, a threshold, a rating band) are not security issues. Please open a normal issue for those.

## How to report

Please do not open a public issue for a security problem.

Use GitHub's private vulnerability reporting: on the repository's **Security** tab, choose **Report a vulnerability**. Only the maintainer can see the report.

If that is not possible, message the maintainer on [LinkedIn](https://www.linkedin.com/in/reichanimpram) and ask for a private channel. Do not include details in the first message.

## What to expect

Kefil is maintained by one person. You can expect an acknowledgement within 7 days and an assessment within 14 days. If the report is confirmed, the fix is made in a private branch where possible, and you are credited in the fix unless you prefer not to be.

## How this repository protects itself

- The engine uses the Python standard library only; there are no third-party Python packages to compromise.
- CI runs with read-only repository permissions, does not keep the checkout token, and uses GitHub Actions pinned to full commit SHAs, updated by Dependabot and merged by a human.
- `.github/CODEOWNERS` assigns every path to the maintainer, who reviews each pull request.
- The `data-boundary` workflow fails any pull request that adds a secret, personal data or an internal URL (docs/DATA-BOUNDARY.md, Automatic check). It runs the checker from `main`, read-only, and never prints what it found.
- Kefil applies its own rule to itself: a change to `.github/workflows/` is an R4 path and is never accepted from an agent without the maintainer.
