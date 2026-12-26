# Verified default: label audit by three independent model reviewers

20 December 2026. Audits the labels of the verified default definition proposed in pull request #49 (docs/VERIFIED-DEFAULT.md there; not yet merged). Nothing here changes what Kefil computes.

This is not a human audit. Three reviewers, each a separate Claude sub-agent that saw neither the labels of pull request #49 nor each other's, labelled the same cases from the definition in docs/VERIFIED-DEFAULT.md (pull request #49) and the raw evidence only (revert lines, cause lines, issue labels, blame shares, diffs). Being the same model family, their errors are not fully independent. The audit asked for in that document's "Decisions for the maintainer" (a person who did not write the rules) is still needed.

Scope: the second repository (anonymised), W = 30, as of 2026-12-20 18:00 UTC; the run reproduced the counts published in pull request #49 (benchmarks/own-repos/verified_default_2026-12-20.json there) exactly. 78 cases: every matured verified (2), probable (14), ambiguous (36) and late (6) unit, every proxy escape (6, all within those classes) and a random sample of 20 of the 180 clean units (fixed seed). Counts and anonymous case ids only (docs/DATA-BOUNDARY.md).

## Applying the rules as written

| Comparison | Fleiss kappa | Observed agreement |
|---|---:|---:|
| 5 classes, 4 raters (3 reviewers + pull request #49) | 0.988 | all four agree on 77/78 |
| verified yes/no | 1.000 | 78/78 |
| verified or probable yes/no | 1.000 | 78/78 |

The one disagreement (C31) is a gap in the definition, not in the code: ambiguous evidence inside W and verified evidence after W. The code takes the most severe grade inside W (ambiguous); two reviewers read the late class as applying.

## Substance: did the unit introduce a defect corrected within 30 days? (reviewer majority; kappa among the three 0.781)

| Class in pull request #49 | Cases | Defect | Not a defect | Unclear |
|---|---:|---:|---:|---:|
| verified | 2 | 2 | 0 | 0 |
| probable | 14 | 7 | 5 | 2 |
| ambiguous | 36 | 3 | 27 | 6 |
| late | 6 | 0 | 6 | 0 |
| clean (sample) | 20 | 0 | 20 | 0 |

So the verified lower bound (2 of 238) undercounts, and the verified-or-probable upper bound (16) has about the right size but mixed content: 5 probable cases look like non-defects (a version bump, a test adapted to a later decision, lines carried in by a merge, version strings, a stacked edit at exactly half), while 3 ambiguous cases look like real defects. These substance labels are model judgement, not a calibration.

## Gaps in the definition the reviewers found

1. Any number on a Cause/Neden line counts as a declaration, including a template "Neden:" field that mentions a pull request as context. In this repository one such line produces all 18 A3 outcomes, makes one of the two verified outcomes, and blocks a V4 elsewhere. Treating that line as not declaring leaves the verified count at 2, but with a different unit.
2. The dominant share has no minimum line count and no filter on line type: 1 of 1 and 2 of 4 lines qualify, and version strings, comments, generated data and test-contract lines count.
3. Precedence is unwritten for ambiguous-inside-W plus verified-after-W, and ambiguous-only evidence after W falls into clean ("no evidence").
4. Some evidence is invisible: whole-file deletions trace no lines, and a mention in a body, title or by commit sha is not a signal.
5. Blame credits the unit with lines carried in by merging another branch, and a test broken by a later deliberate change is charged to the test's author.
6. A fix/ branch or a Fix/Hotfix title also marks deliberate design reversals as fixes.

## Before any engine change

Suggested: a person samples C24, C29, C31 and the eight cases where substance and class diverge; the maintainer decides on gaps 1 and 3.

The per-case evidence, the reviewers' reasons and the mapping from case ids to pull requests stay with the maintainer, outside this repository (docs/DATA-BOUNDARY.md).
