# Participant 01: baseline (6 December 2026)

Participant 01 is a small education-technology organization that runs about 20 AI agents and 11 scheduled agent tasks against one product repository. It is the organization where Kefil was first built. Its accountable human approved the release of the tables below on 6 December 2026. Channel names are neutral labels; nothing here identifies the organization's content, users or internal rules (see [docs/DATA-BOUNDARY.md](../../../docs/DATA-BOUNDARY.md)).

## Channel table

[`channels_2026-12-06.csv`](channels_2026-12-06.csv): pull requests closed between 31 August and 29 November 2026 (90 days, with the last 7 days held back so that recent pull requests have time to show an escape). Method as in [docs/RISK-ENGINE.md](../../../docs/RISK-ENGINE.md): Jeffreys prior Beta(0.5, 0.5), 95% upper bound for PD escape, no rating below 30 merged pull requests. Expected loss is not published because it depends on the participant's own exposure and severity classification.

An escape is a merged pull request that a later fix or revert pull request referenced by number within 30 days. This participant had not yet adopted the `Agent:` and `Cause:` lines in this window, so channels were assigned from branch prefixes and escapes were found only through references in fix titles and descriptions.

| Channel | Role | Closed | Merged | Caught | Escaped | PD defect | PD escape (95% upper) | Rating |
|---|---|---|---|---|---|---|---|---|
| C01 | development session | 139 | 126 | 13 | 2 | 11.1% | 4.3% | B |
| C02 | content writer | 91 | 61 | 30 | 0 | 33.2% | 3.1% | B |
| C03-C09 | seven smaller channels | 50 | 47 | 3 | 0 | | | NR |
| All | portfolio | 280 | 234 | 46 | 2 | 17.3% | 2.3% | |

## Agent inventory and lifecycle (scan of 6 December 2026)

| Measure | Count |
|---|---|
| Agents and agent channels in the registry | 40 |
| of which prompt-defined agents | 18 |
| of which scheduled agent tasks | 11 |
| of which sub-agents inside one scheduled task | 9 |
| Agents expected to run but leaving no trace in the last 30 days | 8 |
| of which review controls whose work had been folded into a single reviewer agent | 3 |
| Escapes the organization had found by review (not limited to the window) | 6 |
| of which detectable from pull-request references alone | 2 |

Decisions taken by the accountable human on the eight silent agents: three review controls now run as independent shadow reviewers next to the single reviewer, so that the overlap between them (common-mode failure) can be measured; two agents must now name themselves in the pull requests they contribute to; one is recorded as delegated to the reviewer; two are being decommissioned through Kefil's decommission scan.

## What these numbers do and do not show

- Correction (6 December 2026): on review, one of the two escapes counted for C01 is a false match. The fix pull request referred to the earlier pull request as a dependency, not as the cause of the problem. The fault it fixed began before the window and was live for about three months. The table above is left as published; the corrected count and a rule that ignores dependency references will appear in the next baseline.
- The escape rate is a lower bound. Four of the six escapes the organization knew about left no reference that a pull-request scan can find. The `Cause:` line closes this gap from now on.
- PD defect counts every pull request closed without merging, including duplicates and superseded work, so it overstates defects.
- One organization is a case study, not a benchmark.

## License

The files in this folder are licensed CC BY 4.0. Cite as: Kefil participant 01 baseline, 6 December 2026, github.com/reichani/kefil.
