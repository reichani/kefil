# Learning loop: from a counted defect to a changed agent

Türkçe: [LEARNING-LOOP.tr.md](LEARNING-LOOP.tr.md)

**Status: proposed design, 22 December 2026. Nothing here changes what Kefil computes.** The engine, the collector, the 30-PR floor, the rating bands and every published number stay as they are ([RISK-ENGINE.md](RISK-ENGINE.md)). No code is added. Each part that would change Kefil's behaviour needs its own pull request, as listed under [Actions](#actions-and-owners). Whether the loop is started at all is the maintainer's decision.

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

## Open questions

1. Is the list of root-cause codes right, and is one code per case enough? Trial: code the confirmed cases of the second repository once the labeller is named.
2. Is the trigger right (two of one code in 90 days, or one severe)?
3. Should near misses (caught in review) count toward the trigger?
4. Should instruction files (`CLAUDE.md`, `AGENTS.md`) be added to the R4 path list, so that an agent cannot change its own lessons without a block? This is related to proposal 3 of INC-0001 in #54 and changes the engine, so it needs its own pull request and a golden-output update.
5. Should a default coded RH (a person's wrong instruction) count against the agent? This is a change to the definition of default (#49), not to this loop.
6. When an agent's model or version changes, is it the same channel? A model change can move every code at once and confound step 4.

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

## Sources in this repository

- [RISK-ENGINE.md](RISK-ENGINE.md): channel counts, Jeffreys prior, EAD test penalty, R1 to R4 paths, decisions.
- [COLLECTOR.md](COLLECTOR.md): 90-day lookback with a 7-day hold-back.
- [AGENT-MAP.md](AGENT-MAP.md): `owners`, who answers for each agent.
- [AGENT-INSTRUCTIONS.md](AGENT-INSTRUCTIONS.md): `Cause:` and `Detected-by:` lines; follow-ups get no `Cause:` line.
- [#49](https://github.com/reichani/kefil/pull/49): verified default, 30-day window, 2 verified in 238 matured units, change of convention in December 2026.
- [#50](https://github.com/reichani/kefil/pull/50): model audit of #49 labels (not a human audit).
- [#52](https://github.com/reichani/kefil/pull/52): provisional tier, frozen hypothesis, E1/E2, data layers, confirmation model decided 21 December 2026, cap 30 April 2027.
- [#54](https://github.com/reichani/kefil/pull/54): incident register, external loss-event analogy, INC-0001 proposals.
