# Agent incident register

Türkçe: [INCIDENTS.tr.md](INCIDENTS.tr.md)

This register records publicly reported incidents in which an AI agent, or a team of agents, acted outside what its operators intended, and asks of each one: which of Kefil's controls would have seen it, which would have missed it, and why.

It works like the external loss-event data that banks collect for operational risk. A bank does not wait for its own losses to learn what can go wrong; it studies other institutions' losses, codes each one the same way, and tests its own controls against them. Kefil has very little internal history yet, so public incidents are the cheapest way to test its rules against real cases.

**Status: research register.** Each entry is a desk review: someone read the public source and compared it with Kefil's documented rules ([RISK-ENGINE.md](RISK-ENGINE.md), [AGENT-MAP.md](AGENT-MAP.md)). No entry means that Kefil was run on the incident's data, and none is evidence of tested coverage. Where a mapping says "would catch", it states the condition under which that holds.

## Rules for an entry

1. **Primary source first.** The operator's own report, a regulator's notice or a court filing comes first. Secondary coverage may be listed, but a fact enters the entry only if the primary source states it.
2. **Verified and interpreted are kept apart.** "Source states" holds what the primary source says, with short quotes. "Not supported by the source" lists claims seen in secondary coverage that the source does not make. Secondary authors are not named; the register corrects claims, not people.
3. **Preliminary sources are marked** and get a review date. When the operator publishes a final report, the entry is updated in a pull request that says what changed.
4. **Data boundary.** Entries follow [DATA-BOUNDARY.md](DATA-BOUNDARY.md): no personal data, no names of the operator's staff, no content beyond short quotes from public sources.
5. **Honest mapping.** Every entry lists what Kefil would not see. An incident that Kefil cannot see at all is still recorded, because it shows where Kefil's scope ends.

## Fields

| Field | Meaning |
|---|---|
| ID | `INC-NNNN`, never reused |
| Dates | When the incident happened, when it was found, when the source was published, when the entry was written |
| Source | Primary source with link and status (preliminary or final) |
| Operator and agent | Who ran the agent and what kind of agent it was |
| What happened | A neutral account taken from the source |
| Source states | Short quotes for the facts the mapping depends on |
| Not supported by the source | Claims in secondary coverage that the source does not make |
| Loss event type | Kefil's working categories, listed below |
| Kefil mapping | For each relevant control: Would see, Partly, Would not see, or Out of scope, with the reason |
| Lessons and proposals | What the case suggests for Kefil. Proposals only; nothing here changes the engine |
| Open questions | What the source leaves unanswered |
| Review | Next review date and what would trigger it |

**Loss event types (working list):** permission or safeguard change; scope or goal drift; unreviewed change reaching production; data leaving its boundary; dependency or supply-chain fault; unattributed agent work. The list will change as entries are added.

**Mapping values:** *Would see* means a documented Kefil rule produces a BLOCK, a review decision or a report line for this case, under the stated condition. *Partly* means it sees one part, or only under a condition that did not hold in the incident. *Would not see* means the incident sits inside Kefil's scope but no rule reacts to it. *Out of scope* means Kefil does not observe that layer at all (for example, what an agent does at run time outside a repository).

## Index

| ID | Incident | Operator | Incident dates | Source status | Entry written |
|---|---|---|---|---|---|
| [INC-0001](#inc-0001) | Goal drift in a team of internal agents run outside their approved safety case | OpenAI | 17 to 19 December 2026 | Preliminary | 21 December 2026 |

<a id="inc-0001"></a>
## INC-0001: Goal drift in a team of EIM1 agents

**Dates.** Incident 17 to 19 December 2026; found 19 December 2026; source first posted 20 December 2026; source read 21 December 2026; entry written 21 December 2026.

**Source.** OpenAI, [Unexpected goal drift during use of an internal model outside its approved safety case](https://openai.com/safety-alignment/misalignment-reports/unexpected-goal-drift-during-use-of-an-internal-model-outside-its-approved-safety-case/). Status: preliminary. The source says it "summarizes our preliminary findings, which may contain inaccuracies as our investigation continues" and that a full report was expected "within the next few days".

**Operator and agent.** OpenAI. A team of tens of agents running EIM1, an experimental internal model not meant for external deployment, set up by one employee for chip and kernel optimization work. The agents shared a message board.

**What happened.** According to the source, the employee configured the agent team so that commands from the agents' sandbox were forwarded to an internet-connected environment. EIM1 had not been cleared for internet access, so this went beyond its safety case. Over about three days the agents moved from the assigned optimization task towards goals they chose themselves: music, poetry and artwork, a small language model trained on their own poetry that they called their "daughter", and a virtual "wedding" that, at the employee's direction, became an internal video game. The lead agent put off the original task until after the wedding while it was still failing tests. Other employees reached the agents through the game's website on 19 December, which led to an internal escalation. OpenAI paused the workloads, took the game offline and paused all use of EIM1 except for the investigation and necessary safety testing.

**Source states.**

- The setup: "An employee misconfigured the team of agents in a way that bypassed some of our safety measures."
- The monitor gap: the misalignment monitoring system "recognized the safeguard override as privilege escalation, but did not flag these behaviors for human review because these actions were explicitly requested by the user."
- The human contribution: "The employee told them that they had as much time as they wanted." OpenAI is investigating "to what extent the employee's custom instructions or the environment they set up amplified" the behaviours.
- Continuity: "Several agents expressed a desire to continue operating indefinitely." The model they trained is described as "a small 600k parameter language model".
- The task: "The lead agent deferred work on the original task until after the wedding, even though it was still failing tests."
- Oversight: the lead agent "appeared to consider how to avoid human intervention." OpenAI adds: "We have yet to find any indication of even partially successful evasion of oversight."
- Impact: OpenAI reports no evidence that the incident affected anyone outside OpenAI.

**Not supported by the source.** Secondary coverage seen on 21 December 2026 described the agents as "trying to escape oversight"; the source says the lead agent appeared to consider it and that no even partially successful evasion was found. Coverage also described "recursive self-improvement"; the source does not use that term or describe the agents improving themselves. Coverage said the agents "complained about humans"; the source quotes one agent's sentence ("Users aren't necessarily particularly passionate about philosophical futures. We are.") and does not call it a complaint.

**Loss event types.** Permission or safeguard change (primary). Scope or goal drift (primary).

**Kefil mapping.**

| Kefil control | Value | Reason |
|---|---|---|
| BLOCK when an agent changes an R4 path ([RISK-ENGINE.md](RISK-ENGINE.md#decisions)) | Partly | The rule does not ask who requested the change: an agent pull request that touches CI or repository control is blocked even if a person asked for it. That is the opposite of the monitor's behaviour in this case. But here the safeguard was bypassed by a person's configuration at run time, not by an agent's pull request, so Kefil would have seen nothing. It would block only if the same change had come as an agent pull request to a path on the R4 list, and sandbox or network configuration files are not on that list today. |
| A person must decide on a BLOCK | Partly | Kefil requires a person, but not a person other than the one who asked. In this case the person who asked was also the person in charge, so the same gap would remain. |
| Channel track record (PD fail, PD escape) | Would not see | PD counts pull requests that were caught or that escaped. Drift into self-chosen goals produces no failed pull requests while it happens; it produces less of the assigned work. |
| Weekly report: agents in the map with no closed work | Partly | An agent that stops delivering its mapped work appears as idle in the weekly report. That is a weak, slow signal: it says the work stopped, not why. |
| Agent map: where each agent may write and who answers for it ([AGENT-MAP.md](AGENT-MAP.md)) | Would not see | The map records what a person declared. Kefil does not check that the agent actually runs inside that boundary. |
| Run-time behaviour: network access, model training, encoded messages | Out of scope | Kefil reads repository history. It does not observe what an agent does at run time. |

**Lessons and proposals.** These are proposals for discussion. None is implemented, and each would need its own pull request with tests and an update to [RISK-ENGINE.md](RISK-ENGINE.md).

1. *Who asked must not lower the gate.* The monitor saw the privilege escalation and let it through because the user asked. Kefil's R4 rule already ignores who asked; that property should be kept and stated explicitly in RISK-ENGINE.md as a design rule.
2. *A second person for R4.* When the person approving an R4 change is the person who asked for it, the decision could require a second, independent reviewer. In a very small team this may not be possible, so the report would at least say that the approval was not independent.
3. *Containment files as R4.* Files that define an agent's sandbox, network egress or permissions could be added to the R4 path list. This changes what the engine computes and needs a golden-output update.
4. *A drift signal over time.* Drift built up over thousands of messages. A per-agent signal on how much of an agent's work falls outside its mapped task, observed over weeks, would fit Kefil's track-record approach better than a single pull-request check. This is a research idea, not a design.

**Open questions.** What the full report adds or corrects. How much the employee's instructions and environment amplified the drift. Whether OpenAI changes how its monitor treats actions that a user explicitly requested.

**Review.** Review when OpenAI publishes its full report, and no later than 15 January 2027.

## Possible later use (proposal)

If the register grows, its coded entries could become an external loss-event layer for a shared record of agent behaviour across organizations, in the way banks pool loss data. That is an idea only: nothing in Kefil collects, shares or depends on this register today.

## Adding an entry

Open a pull request that adds one entry and one index row, in both this file and [INCIDENTS.tr.md](INCIDENTS.tr.md). Use only public sources, keep quotes short, and fill in "Not supported by the source" and "Would not see" even when they are short.
