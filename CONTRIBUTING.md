# Contributing to Kefil

Thank you for considering a contribution. Kefil is meant to be useful to small teams, so clear, small and well-explained changes are the most valuable kind.

## Before you start

- Read [docs/DATA-BOUNDARY.md](docs/DATA-BOUNDARY.md). Nothing that it excludes may enter this repository, including in issues and unmerged pull requests.
- If you change how a number is computed, update [docs/RISK-ENGINE.md](docs/RISK-ENGINE.md) and the tests in the same pull request. The specification and the code must never disagree.
- Kefil never recommends merging without a human. Changes that add an automatic-merge decision will not be accepted.

## How to contribute

1. Open an issue describing the problem or idea, unless the change is a small fix.
2. Make your change on a branch, with tests where code changes: `python -m unittest discover -s tests -v`.
3. Sign off every commit (see below) and open a pull request explaining what changed and why.

## Developer Certificate of Origin (DCO)

By signing off a commit you certify the [Developer Certificate of Origin 1.1](https://developercertificate.org/): in short, that you wrote the contribution or otherwise have the right to submit it under the project's license.

Add the sign-off with `git commit -s`, which appends:

```
Signed-off-by: Your Name <your.email@example.com>
```

Pull requests with unsigned commits will be asked to sign off before review.

## License of contributions

Code contributions are licensed under the Apache License 2.0, as stated in section 5 of the license. Contributions to data files under `benchmarks/` derived from AIDev, and to the governance playbook, are licensed under CC BY 4.0.

## Origin of AI-assisted contributions

If a contribution was drafted with an AI tool, say so in the pull request description. You remain responsible for checking it against the specification and for the sign-off.
