# Learning loop: from a counted defect to a changed agent

Türkçe: [LEARNING-LOOP.tr.md](LEARNING-LOOP.tr.md)

**Status: proposed design, 22 December 2026 (sections on untracked work and on work units outside pull requests added the same day). Nothing here changes what Kefil computes.** The engine, the collector, the 30-PR floor, the rating bands and every published number stay as they are ([RISK-ENGINE.md](RISK-ENGINE.md)). No code is added. Each part that would change Kefil's behaviour needs its own pull request, as listed under [Actions](#actions-and-owners). Whether the loop is started at all is the maintainer's decision.

## Why

Kefil measures. A defect that escapes is counted in the agent's channel and raises its PD ([RISK-ENGINE.md](RISK-ENGINE.md#channel-layer)), but nothing in Kefil makes the agent less likely to make the same mistake again. Measuring and improving are different jobs, and mixing them breaks the measurement: if the same step that counts a defect also changes the agent, the count no longer says how the agent behaves on its own.

Operational risk management in banks keeps the two apart in a loop with four steps: a loss event is recorded, its root cause is coded, a control or process is changed, and the change is later tested for effect. The [incident register](https://github.com/reichani/kefil/pull/54) proposed in #54 (`docs/INCIDENTS.md` there) already borrows the first half of that practice for external events. This note proposes the whole loop for an organization's own agents. The analogy is for structure only.

## The loop

| Step | What happens | Who | Changes the rating? |
|---|---|---|---|
| 1. Record | A unit becomes a verified default under [VERIFIED-DEFAULT.md](https://github.com/reichani/kefil/pull/49) (#49) and a person confirms it | Confirming person (see step 2) | Only as today: through the escape count, once the definition is adopted |
| 2. Code the root cause | The confirming person assigns one root-cause code from the list below | Same person | No |
| 3. Write a lesson | When a threshold is reached, a lesson is drafted and added to the agent's instruction file in a reviewed pull request | Drafted by anyone; approved by the agent's owner | No |
| 4. Test the effect | Units after the lesson date are followed separately, and the rate of defects with the same root cause is compared before and after | Analysis: Claude; reading: the owner | No; reported beside the rating |

Steps 2 to 4 run beside the engine and never feed `evaluate_pr`.

## Step 1: which events enter the loop

- **Verified defaults, confirmed by a person.** The model audit of #49 ([#50](https://github.com/reichani/kefil/pull/50)) found that 5 of the 14 probable cases in the second repository looked like non-defects (a version bump, a test adapted to a later decision, lines carried in by a merge) while 3 ambiguous cases looked like real ones. A lesson written from such a label would teach the agent the wrong thing. So a case enters the loop only after the person who confirms verified defaults has accepted it: on open data the independent labeller, on a pilot's private data the pilot's reviewer with a 20% independent re-check, as decided on 21 December 2026 ([#52](https://github.com/reichani/kefil/pull/52), `docs/PROVISIONAL-TIER.md` there). A probable case can enter once that person upgrades it.
- **Near misses, optional.** A pull request closed without merge (`caught`) is a defect stopped in review. It can be coded the same way and is reported separately. Near misses alone do not trigger a lesson in this proposal (open question 3).
- **Not**: the broad proxy alone, an uncorroborated `Cause:` line, or any label from a model reviewer.

## Step 2: root-cause codes (proposed list)

One code per case: the cause that, if removed, would most likely have prevented the defect. If two fit, the earlier one in the agent's work wins (a misread request comes before the missing test that would have shown it).

| Code | Name | Meaning | Typical evidence |
|---|---|---|---|
| RC1 | Misread request | The agent built something other than what was asked | The issue or request text differs from what was merged |
| RC2 | Missing context | The information that would have prevented it existed (a decision, a convention, a related file) and was not used | A decision record, an earlier pull request or a comment that the change contradicts |
| RC3 | Wrong target | The right change in the wrong place: wrong file, function, branch or data set | The fix moves or repeats the change elsewhere |
| RC4 | Test gap | No test covered the changed behaviour, or a test was changed to pass instead of the code being fixed | Code changed without a test file ([EAD penalty](RISK-ENGINE.md#pull-request-layer)); the fix adds the missing test |
| RC5 | Check skipped | A test, build or check that would have failed was not run, or its failure was ignored | A red check on the merged pull request; the fix makes it pass |
| RC6 | Boundary exceeded | The agent changed something outside its mapped scope or permissions | Paths outside the agent's area in [AGENT-MAP.md](AGENT-MAP.md); R3 or R4 paths |
| RC7 | Interaction | Correct alone, broken by a concurrent change or a merge | Audit gap 5 of #50: lines carried in by merging another branch |
| RC8 | Dependency or environment | A version, platform or service behaved differently than assumed | The fix pins a version or changes configuration only |
| RC9 | Content or data | Wrong facts, text or data, not code | The fix edits only content or data files |
| RH | Instruction | The agent followed a person's instruction that was itself wrong or later reversed | The request, not the agent's work, is what the fix corrects |
| RU | Unknown | The evidence does not show a cause | Recorded with what was checked, like `Cause: unknown` |

RH matters most for honesty: the default still counts in the channel today, but the lesson goes to the people who write the requests, not into the agent's instructions. Whether an RH case should count against the agent at all is a separate question for the definition of default (open question 5).

The fixing pull request may propose a code with a line `Root-cause: RC4`, like `Detected-by:` today ([AGENT-INSTRUCTIONS.md](AGENT-INSTRUCTIONS.md#what-each-line-does)): documented only, not read by Kefil. A proposed code counts only after the confirming person accepts it, because an agent coding its own defect has a reason to choose a lenient code.

## Step 3: lessons

**Trigger (hypothesis, to be tuned on the first cases).** A lesson is drafted when either holds for one agent channel:

- two confirmed defects with the same root-cause code within the 90-day lookback window of [COLLECTOR.md](COLLECTOR.md) (the same window the rating uses), or
- one confirmed defect that touched an R3 or R4 path, or was coded RC6.

**Form.** A lesson is a short, concrete, checkable instruction, not a description of the failure. Example (illustrative, not taken from a real case): "Before changing a reader screen, run the reader test suite and attach its result to the pull request." Each lesson has an ID (`LSN-NNNN`, never reused), a date, the root-cause code, the confirmed cases it rests on (case ids only, per [DATA-BOUNDARY.md](DATA-BOUNDARY.md)), the instruction file and line it adds, and a review date.

**Where it goes.** Into the file the agent reads (`CLAUDE.md`, `AGENTS.md` or similar, as in [AGENT-INSTRUCTIONS.md](AGENT-INSTRUCTIONS.md)) and into a lesson register next to the incident register. The register keeps the history; the instruction file keeps only lessons in force.

**Who approves.** Anyone may draft, including the agent that made the defect. The agent's owner (its kefil in `owners` of the agent map) approves by merging. The approver must not be the agent the lesson is about. A lesson that is withdrawn stays in the register with its end date.

**What the agent is given, and what it is not.** The agent gets the lesson. It is not given the measurement rules of this loop: which root causes are being watched, the trigger, the evaluation window or its own before-and-after figures. The reason is the third risk below. This has a limit that should be stated plainly: in this repository [CLAUDE.md](../CLAUDE.md) already tells the agent that its pull requests are measured and which lines count. That cannot be hidden and need not be; what stays out of the instruction file is the scoring detail.

## Step 4: did the lesson work?

For each lesson, at its review date:

- **Before**: confirmed defects with the lesson's root-cause code per merged unit in the channel, in the 90 days before the lesson date.
- **After**: the same, for units merged after the lesson date, counted only once matured (30 days after merge, as in #49).
- Both as Jeffreys posteriors, the engine's method. The report shows the two rates, their 95% upper bounds and the counts.
- **Comparison codes**: the same before-and-after for all other root-cause codes of the channel. If every code falls, the lesson is not what changed (a model upgrade, a new convention or less work would do the same).

**What can be claimed.** Defects are rare: 2 verified defaults in 238 matured units in the second repository (#49). A before-and-after test on one code will almost never reach significance, so this loop does not claim a lesson "works" from one channel. It reports the counts, says "insufficient" below 30 matured units after the lesson or fewer than 60 days, and pools lessons with the same code across channels and pilots before any claim. Two biases work in the lesson's favour and are named in every report:

- **Regression to the mean.** A lesson is written right after a cluster of defects, so the next period would look better even if nothing changed. Comparison codes and pooling across lessons are the main defence; a lesson written after a single severe case is less exposed.
- **Convention drift.** Cause lines became common only in December 2026 in the maintainer's repositories (#49). A change in how defects are recorded is not a change in the agent.

## Effect on the rating

Learning does not erase history. A credit file keeps a closed default visible; a lesson does not remove, discount or reweight any default. Old defaults leave the rating only the way they do today: when they fall out of the 90-day lookback window ([COLLECTOR.md](COLLECTOR.md)). The rating can rise after a lesson only because the new period has fewer defects, measured the same way as before. A post-lesson rate may be shown as an advisory line, like the early signal of [#38](https://github.com/reichani/kefil/pull/38); it is never an input to `evaluate_pr`.

## Three risks

1. **Learning that rewrites the record.** Addressed above: no forgiveness, no reweighting, only new evidence.
2. **An agent that learns the measurement instead of the work (Goodhart).** An agent that knows what is counted can split risky changes into small pull requests, call a fix a follow-up so that it carries no `Cause:` line ([AGENT-INSTRUCTIONS.md](AGENT-INSTRUCTIONS.md) says follow-ups get none), write `Cause: unknown`, or avoid the paths that weigh most. Defences: the verified definition of #49 does not rely only on declarations (V1 reverts are recorded by GitHub; V4 traces lines without a declaration); the agent is not given the scoring detail; and the lesson report watches four signals before and after each lesson in the channel: pull-request size, the share of fixes without a cause line, the share of `Cause: unknown`, and the share of work on R2 to R4 paths. A sharp move in any of them is reported next to the lesson's result. These are report lines, proposed for a later pull request, not engine inputs.
3. **Breaking the January test.** See the next section.

## Boundary with the January 2027 test

The provisional-tier test of [#52](https://github.com/reichani/kefil/pull/52) is pre-registered and frozen when #52 merges; any later change to it is a reported deviation. This loop must not touch it. The boundary:

- **E1 is safe by construction.** It runs on AIDev, which is historical public data. No lesson can change it.
- **E2 counts confirmed verified defaults from AIDev (layer 1) and, once it exists, the consenting pilots' pool (layer 2)** (`docs/PROVISIONAL-TIER.md` in #52). A lesson given to a pilot's agent during the test would change the outcomes E2 is counting, after the design was frozen. So no lesson is given to an agent whose channel feeds E2 until E2 ends (20 verified defaults or 30 April 2027, whichever comes first).
- **The loop starts only on channels outside the test cohort**: the maintainer's own repositories, which are not named among E2's data layers (#52 mentions them only as places where all verified rules can be applied). Each lesson date is recorded in the register before its effect is measured, so if one of these repositories later joins the pool, its post-lesson units can be identified and reported separately.
- **No root-cause coding on AIDev cases inside the test.** The labeller who confirms E2 events must not see the provisional grade; root-cause coding of the same cases is done after the test, or by someone else, so that the confirming person's attention stays on one question.

## Agent work Kefil cannot see

A loop can only learn from defects that are recorded, and a rating is only as complete as the work behind it. Some agent work never becomes a unit, so it is neither attributed nor unattributed: it is missing. This is like off-balance-sheet exposure in credit risk: it carries risk but does not show in the rating. It has two parts, and only the first can be measured today; part 3 proposes how some of the second could be.

### 1. Commits that reach the default branch without a pull request

Today the attribution check of [data sufficiency](RISK-ENGINE.md#data-sufficiency) counts closed pull requests whose author is known or unknown ([COLLECTOR.md](COLLECTOR.md), [AGENT-MAP.md](AGENT-MAP.md#attribution-order)). A commit pushed straight to the default branch is not a pull request, so it is in neither count, and a defect it carries can be fixed later without ever being linked to anyone.

**Proposed measure: pull-request coverage.** Of the first-parent commits on the default branch in the measured window, the share that GitHub links to a merged pull request (`GET /repos/{owner}/{repo}/commits/{sha}/pulls`). The repository's first commit is left out, since no pull request can precede it. A merge, squash or rebase merge of a pull request is a first-parent commit linked to it; a direct push is not.

**Proposed rule (hypothesis).** Coverage is checked like the other data-sufficiency measures: below a starting threshold of 95%, no channel in the repository is rated, and the report shows the uncovered commits as "untracked work" with their count, lines changed and whether the committer is a bot account. 95% is a starting value, not derived from data: one direct push can carry a large change, so the bar is set higher than the 80% of attribution. It is to be tuned with the other thresholds after the first two pilots. Only counts and the bot-or-not flag enter the output, as the collector already does for pull-request authors ([DATA-BOUNDARY.md](DATA-BOUNDARY.md)); a commit author's name is personal data ([#47](https://github.com/reichani/kefil/pull/47), `docs/PRIVACY.md` there).

**Measured on this repository, 22 December 2026 (read-only).** The default branch has 41 first-parent commits. 40 are linked to a merged pull request; the one that is not is the initial commit of 6 December. Coverage excluding the initial commit: 40 of 40. The reason is visible in the repository's settings: a ruleset on the default branch (`main-protection`, active since 6 December 2026, last changed 19 December) requires a pull request and three passing test jobs, blocks force pushes and branch deletion, and has no bypass actors (read through the GitHub API). This says nothing about other repositories.

**Prevention comes first, measurement still matters.** A rule that requires a pull request on the default branch, like the one above, closes this gap at the source. GitHub offers branch protection on public repositories on every plan; for private repositories it depends on the account's plan, so each pilot's plan and settings are read, not assumed. Measurement is still needed because protection can have bypass actors, can be switched off, and does not cover a second branch that ships on its own (a release branch, for example). The report would therefore also show whether the default branch is protected (the `protected` field of `GET /repos/{owner}/{repo}/branches/{branch}`, readable without admin rights) and list any other branch the organization names as shipping.

**What this does not catch.** History rewritten by force push removes commits before Kefil can read them (the ruleset above blocks that here). Work squashed into an unrelated pull request is covered but attributed to that pull request's agent.

### 2. Agent work outside the repository

Agents that send e-mail, call APIs, change databases, edit cloud settings or change their own run-time configuration leave no commit. Kefil reads repository history only, so this work is **out of scope**, and the boundary is stated rather than estimated. [INC-0001](https://github.com/reichani/kefil/pull/54) in #54 is an example: the safeguard was bypassed by a person's run-time configuration, and Kefil "would have seen nothing".

Two proposals keep the boundary honest without pretending to measure it:

- **Declared surface in the agent map.** An agent's map entry could state where it acts: `repository`, `outside`, or both. The weekly report would then say plainly, for every agent with an `outside` surface, that part of its work is not measured, next to its rating. This changes AGENT-MAP.md and the map schema, so it needs its own pull request.
- **Outside defects enter the learning loop, not the rating.** A person can record a defect from outside work as an internal loss event, code its root cause and write a lesson, exactly as in steps 2 and 3. It is never added to PD, because nothing comparable is counted for the work that went well. Part 3 below proposes how that comparable count could be built for some of this work.

### 3. Work units outside pull requests (proposal)

This part is a hypothesis for internal agents that work without opening pull requests (support, sales operations, finance back office). It narrows the boundary of part 2 only for work that leaves a log; work that leaves none stays out of scope.

**The unit.** Every step by which an agent changes something outside itself is one unit: an e-mail sent, a record changed, a ticket closed, an approval given. A step that only reads is not a unit.

**The ledger.** Each unit is written to a transaction ledger with four fields: which agent, who answers for it (its kefil, as in `owners` of [AGENT-MAP.md](AGENT-MAP.md)), when, and whether the step can be reversed. A unit also carries an id, and a later unit can name the one it corrects, which is the `Cause: #123` line of this setting.

**The same two measures, carried over.**

| Pull requests today ([RISK-ENGINE.md](RISK-ENGINE.md#channel-layer)) | Units outside pull requests |
|---|---|
| Closed pull request | A unit the agent proposed or took |
| Caught: closed without merge | A person rejected or changed the agent's proposal before it took effect. Only measurable where the process has an approval step |
| Merged | The unit took effect |
| Escaped: a later fix names it | The unit was corrected later: the record rolled back, the ticket reopened, a correction e-mail sent, linked to the original unit within the window |
| R1 to R4 path classes for severity | A severity class from reversibility and audience (for example, an internal record that can be rolled back is lower than an e-mail already sent to a customer). Not designed yet |

The counts would form their own channel type, with the engine's Jeffreys method. They are never added to an agent's pull-request counts, because the units differ in size and in how defects surface. Whether the 30 floor and the data-sufficiency thresholds carry over is an open question.

**Sources.** The tool-call logs of the agent framework (each call that writes), and the change history or audit trail of the ticketing or CRM system. The extraction runs inside the organization. [DATA-BOUNDARY.md](DATA-BOUNDARY.md) applies unchanged: only counts, the agent's name and dates enter the ledger and leave the organization; no content, no customer data, no names of people.

**The hard part is the link.** On a pull request the agent writes the `Cause:` line. In internal systems a person usually makes the correction and nobody links it to the original step. Two kinds of link are possible, in the spirit of the verified rules of #49:

- *Same-object links, automatic*: the same ticket reopened, the same record rolled back in its audit trail, a correction sent in the same e-mail thread. Like a V1 revert, the system records them, not a person.
- *Cross-object links, declared*: a correction made on a different object needs a "corrects" field that a person fills in. Without it the correction cannot be counted, as an unlinked fix is not today.

A link-coverage check would play the role of the cause-link check: the share of corrections that name the unit they correct, with the same 50% starting threshold as a hypothesis.

**What it would and would not see.** It would see an agent whose sent e-mails are often followed by corrections, or whose closed tickets are often reopened. It would not see INC-0001: the drift there produced less of the assigned work, not corrected work, and the safeguard was bypassed by a person's configuration, not by an agent's unit.

**First step: one pilot.** One internal agent, in a process that has an approval step (so that caught can be counted) and a system with a change history, for 90 days. What the pilot measures first is not the agent's rating but whether the ledger is complete: the share of writes in the tool log that reach the ledger, and the link coverage of corrections. Only if both are adequate does a rating make sense.

## Open questions

1. Is the list of root-cause codes right, and is one code per case enough? Trial: code the confirmed cases of the second repository once the labeller is named.
2. Is the trigger right (two of one code in 90 days, or one severe)?
3. Should near misses (caught in review) count toward the trigger?
4. Should instruction files (`CLAUDE.md`, `AGENTS.md`) be added to the R4 path list, so that an agent cannot change its own lessons without a block? This is related to proposal 3 of INC-0001 in #54 and changes the engine, so it needs its own pull request and a golden-output update.
5. Should a default coded RH (a person's wrong instruction) count against the agent? This is a change to the definition of default (#49), not to this loop.
6. When an agent's model or version changes, is it the same channel? A model change can move every code at once and confound step 4.
7. Is 95% the right starting threshold for pull-request coverage, and should it be by count of commits or by lines changed?
8. Which branches besides the default branch ship on their own in each pilot, and should coverage be checked on them too?
9. For units outside pull requests: which correction window (30 days, as for pull requests, or shorter for e-mail and tickets), and do the 30 floor and the data-sufficiency thresholds carry over?
10. Which internal process is the first pilot, with an approval step and a change history, and who in that organization owns the agent?

## Actions and owners

| Action | Owner | When |
|---|---|---|
| Accept this note as a proposal by merging, or ask for changes | Maintainer | after #49 and #52 are decided, since it builds on both |
| Approve or change the root-cause list, the trigger and the start rule (own repositories only until E2 ends) | Maintainer | same merge |
| Code the confirmed verified defaults of the second repository as a trial of the list | Independent labeller (to be named by 17 January 2027, per #52); Claude prepares the case sheet without codes | after the labeller is named and the E2 labelling work allows |
| Lesson register file and the `Root-cause:` line in AGENT-INSTRUCTIONS.md (documented only) | Claude drafts in a separate pull request; maintainer merges | after this note is accepted |
| Report lines for step 4 and the four gaming signals (report only, not the engine) | Claude, separate pull request with tests | after the first lesson exists |
| Decide open question 4 (instruction files as R4) | Maintainer | with the INC-0001 proposals |
| First lesson on an E2 channel | Maintainer | not before E2 ends (30 April 2027 at the latest) |
| Pull-request coverage as a data-sufficiency check, plus the "default branch protected" line in the report | Claude drafts in a separate pull request with tests, COLLECTOR.md, RISK-ENGINE.md and DATA-BOUNDARY.md in the same change; maintainer approves the threshold and merges | after this note is accepted; before the first external pilot |
| Read each pilot's plan, default-branch protection and shipping branches before measuring | Pilot's responsible person, with Claude's checklist | at pilot onboarding |
| Declared surface (`repository` / `outside`) in the agent map | Maintainer decides; Claude drafts the schema change | with the next agent-map change |
| Choose the first internal pilot for units outside pull requests (one agent, one process with an approval step) | Maintainer, with the pilot organization's process owner | after the first repository pilots |
| Ledger schema (four fields, id, "corrects" link) and extraction spec for tool logs and change histories, with the data-boundary rules | Claude drafts in a separate pull request; maintainer merges | before that pilot starts |
| Give the pilot read access to the agent's tool log and the system's change history inside the organization | Pilot organization's process owner (the agent's kefil) | at pilot start |

## Sources in this repository

- [RISK-ENGINE.md](RISK-ENGINE.md): channel counts, Jeffreys prior, EAD test penalty, R1 to R4 paths, decisions.
- [COLLECTOR.md](COLLECTOR.md): 90-day lookback with a 7-day hold-back.
- [AGENT-MAP.md](AGENT-MAP.md): `owners`, who answers for each agent.
- [AGENT-INSTRUCTIONS.md](AGENT-INSTRUCTIONS.md): `Cause:` and `Detected-by:` lines; follow-ups get no `Cause:` line.
- [#49](https://github.com/reichani/kefil/pull/49): verified default, 30-day window, 2 verified in 238 matured units, change of convention in December 2026.
- [#50](https://github.com/reichani/kefil/pull/50): model audit of #49 labels (not a human audit).
- [#52](https://github.com/reichani/kefil/pull/52): provisional tier, frozen hypothesis, E1/E2, data layers, confirmation model decided 21 December 2026, cap 30 April 2027.
- [#54](https://github.com/reichani/kefil/pull/54): incident register, external loss-event analogy, INC-0001 proposals.
- [#47](https://github.com/reichani/kefil/pull/47): privacy note; commit authors are personal data.
- GitHub API, read 22 December 2026: first-parent commits of `main` and their linked pull requests; ruleset `main-protection` of this repository.
