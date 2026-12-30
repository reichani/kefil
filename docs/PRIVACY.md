# KVKK and GDPR note

[Türkçe](PRIVACY.tr.md)

This note is for an organization that runs Kefil in its own repository and needs to assess it under Türkiye's Personal Data Protection Law No. 6698 (KVKK) and the EU General Data Protection Regulation (GDPR). It is not legal advice. It describes what Kefil's code and documents do; your lawyer or data protection officer should review it. Each claim names its source. "Not verified" marks what the code or documents do not show. State: `main` as of 19 December 2026 (79335cd).

## Roles

Kefil is not a service. It is open-source software that runs in the organization's own GitHub repository or on its own machine. No data goes to Kefil's maintainer (docs/DATA-BOUNDARY.md, "automatic inside, approved outside"; Kefil collects nothing about who runs it or how often). The organization that runs Kefil is therefore the data controller (KVKK Art. 3, GDPR Art. 4(7)). Kefil's maintainer is not a processor. GitHub is the organization's existing provider; Kefil creates no new relationship with it.

## What Kefil touches

| Data | What happens | Source |
|---|---|---|
| Account that opened a pull request | Human logins are read and dropped; only bot logins (GitHub type `Bot`) are kept | src/collector.py `_norm`, src/agent_map.py, src/kefil_cli.py |
| Pull-request title and description | Read in memory for the `Agent:` and `Cause:` lines only; never written to output | src/collector.py module docstring, docs/COLLECTOR.md |
| File paths and changed line counts | Read to classify the pull request being rated | docs/COLLECTOR.md, "Rating a pull request" |
| Code and diffs | Not read by `pr`; `scan` reads only file names and workflow files | src/scan.py, docs/AGENT-MAP.md |
| Branch prefix (for example `content/`) | Can be listed in the weekly report as an unmapped prefix | src/agent_map.py `analyse`, src/report.py |
| Agent owner (`owners`) | Written in the map as "a name or a role" and shown in the report | docs/AGENT-MAP.md, src/report.py |
| Agent and channel names, counts, rates | Published in the pull-request comment and the weekly report issue | docs/COLLECTOR.md, src/report.py |

Agent accounts and human accounts: a bot login is kept to recognise the agent; a human login never reaches any output. But in a small team an agent channel may in practice correspond to one person's sessions. Its rating can then be linked to that person, may be personal data, and should be assessed like monitoring of an employee's performance (KVKK Art. 3(d), GDPR Art. 4(1) and Art. 88). Kefil does not prevent this by itself.

## Where it is kept, and for how long

Kefil keeps no store of its own; it writes only to the GitHub Actions job summary and outputs (src/kefil_cli.py, `GITHUB_STEP_SUMMARY`, `GITHUB_OUTPUT`). Results stay in the organization's repository: the pull-request comment (edited in place), the weekly report issue (edited in place) and job summaries. Retention follows the organization's GitHub settings and GitHub's log retention; Kefil sets none. In a public repository the comment and the report are public.

## What leaves the organization

1. OSV.dev: the ecosystem, name and version of packages a pull request adds, to look up known vulnerabilities. No code, description or repository name is sent; packages from a private registry and local packages are not sent (src/osv.py, docs/DATA-BOUNDARY.md). This is normally not personal data. Exception: an npm package scoped to a user (`@user/package`) carries that person's public username. Turn the lookup off with `osv: false` (action.yml).
2. GitHub: Kefil reads and writes the organization's repository through the GitHub API (src/collector.py). Where GitHub stores that data and which transfer safeguard applies depend on the organization's agreement with GitHub; Kefil does not change them. Not verified.

The assessment under KVKK Art. 9 (as amended by Law No. 7499) and GDPR Chapter V is the organization's; Kefil itself starts no new transfer of personal data.

## Data minimisation

The code keeps the least data the measurement needs: human logins are dropped, titles and descriptions never reach output, and channel names are cleaned so they can never mention a person (docs/COLLECTOR.md, "Channel names are cleaned"). Only an aggregate table approved by the accountable person may leave the organization (docs/DATA-BOUNDARY.md). No CI check enforces these rules yet; compliance rests on the written rule and human review.

## Rights of the people concerned

Kefil keeps no per-person records, so requests for access, correction or erasure (KVKK Art. 11, GDPR Art. 15-17) are met through the organization's GitHub data: delete the comment, the report issue or the name in the map. Deleted data can remain in earlier commits.

## What the organization does itself

1. Set the purpose and legal basis (for example legitimate interest, KVKK Art. 5(2)(f), GDPR Art. 6(1)(f)) and write the balancing test if needed.
2. Inform the team (KVKK Art. 10, GDPR Art. 13): pull requests are read for agent risk, human logins are not kept, and say who sees agent ratings.
3. Write a role, not a person's name, in the map's `owners` (for example "Founder").
4. If branch names carry people's names, check whether the report is public.
5. If an agent channel corresponds to one person, do not use its rating to assess that person, or assess that use separately under employment and data protection law (a GDPR Art. 35 impact assessment if needed).
6. Assess your VERBİS registration duty against the Board's current exemption thresholds for headcount and balance sheet (KVKK Art. 16). Kefil alone does not create one.
7. Get the accountable person's written approval before sharing any table outside the organization (docs/DATA-BOUNDARY.md).

## Open points in this repository

1. `.github/workflows/gemini-review.yml` sends the title, description and up to 60,000 characters of diff of this repository's pull requests to the Google Gemini API. The Kefil Action that organizations install does not do this; it is only this repository's own development process. Contributors' pull-request text leaves through it; Google's retention and use terms for that data are not verified.
2. docs/COLLECTOR.md says in its last section "Nothing is sent anywhere else", which contradicts its own OSV.dev section. It should be corrected.
3. `benchmarks/aidev/precision_check_2026Q1*.csv` hold pull-request titles and short excerpts from the public AIDev dataset (CC BY 4.0); a few excerpts contain `@` handles that may be GitHub usernames. Whether each is personal data is not verified.
4. `docs/` is published with GitHub Pages. The calculator runs in the browser and sends nothing (docs/calculator.js, docs/kefil-intake.js; no `fetch`). Visitor logs follow GitHub Pages' own terms; not verified.
