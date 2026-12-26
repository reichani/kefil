# What to do with a Kefil result

Türkçe: [GUIDE.tr.md](GUIDE.tr.md)

Kefil gives every agent pull request one of five decisions. This page says what to do for each. Kefil never merges anything and never decides for you: it tells you how much care a change needs, and why.

You do not need to know what PD or EL mean to use this page. If you are curious, see [Reading the numbers](#reading-the-numbers) at the end.

## Before the first rating

Kefil can only count what your pull requests record. From the first day, every agent pull request should name its agent (`Agent: <name>`), and every fix should name the pull request it repairs (`Cause: #123`), also when a person found the problem. A fix without that line is never counted as an escape, and a fix marked `Cause: unknown` lowers the share of linked fixes. Instructions to give your agents: [AGENT-INSTRUCTIONS.md](AGENT-INSTRUCTIONS.md).

<a id="light-review"></a>
## Light review

The agent has a good track record and the change is small or low risk.

1. Skim the change: does it do what the pull request says?
2. Check that the tests passed.
3. Merge it.

If something looks off, treat it as a standard review instead. Kefil's rating is a starting point, not a guarantee.

<a id="standard-review"></a>
## Standard review

The change is ordinary, but the agent's record or the size of the change calls for a real read.

1. Read every changed line, not just the summary.
2. Ask: if this is wrong, what breaks and who notices?
3. If the comment says tests are missing, ask the agent to add a test before you merge.
4. Merge when you are satisfied.

<a id="strict-human-gate"></a>
## Strict human gate

The agent's record is weak for this kind of change, or the change is large or touches something important.

1. Give it to the person who knows this part of the system best. If that is not you, do not merge it yourself.
2. If the change is large, ask the agent to split it into smaller pull requests. Smaller changes are rated separately and are easier to check.
3. Approve explicitly, in a review, so there is a record of who decided.
4. After merging, keep an eye on that area for a few days.

<a id="not-rated-nr"></a>
## Not rated (NR)

Kefil only rates an agent after 30 closed pull requests in the lookback window. Before that, there is not enough history to say anything reliable, so Kefil does not pretend to.

Until the agent reaches 30:

1. Someone reads every change before it is merged. No exceptions for small changes.
2. Keep a simple note of what you sent back and why. This is exactly the history Kefil will use once the agent is rated.
3. Prefer small, single-purpose tasks for the agent. They build a track record faster and are easier to review.
4. Do not give the agent changes to sign-in, payments, database migrations or infrastructure yet.

From 30 closed pull requests on, Kefil rates the agent.

If your setup switches on the provisional grade (a trial, off by default; [PROVISIONAL-TIER.md](PROVISIONAL-TIER.md)), the comment also shows a grade from 10 closed pull requests marked "provisional". It does not change step 1: someone still reads every change. A low provisional grade can only raise the decision to a strict human gate.

Sometimes the history is long enough but the information behind it is not: Kefil cannot tell which work the agent did, or which fixes repaired its changes. Then it says "Not enough information to rate this agent" and names what is missing. The fix is usually one line: an `Agent:` (or `Ajan:`) line in each agent pull request, and a `Cause: #NNN` (or `Neden: #NNN`) line in each fix. Until then, treat the agent as not rated.

<a id="block"></a>
## Block

Kefil blocks an agent change in two cases, whatever the agent's record:

- It touches automation or repository control (`.github/workflows/`, other CI configuration, `CODEOWNERS`, Dependabot settings), environment files, key files, or anything named like a secret or credential. A mistake there can give someone else control of your repository or leak your keys.
- It adds a dependency with a known critical vulnerability (CVSS 9.0 or higher).

What to do:

1. Do not merge the agent's change as it is.
2. If the change is needed, a person makes it, or reviews it line by line and takes explicit ownership of it in a review comment.
3. For a vulnerable dependency, choose a version without the vulnerability or a different package.
4. If you think the block is wrong for your repository (for example, a path that is not really sensitive), open an issue. Path classes are defined in RISK-ENGINE.md and can be revised; the rule that workflows and secrets need a person will not change.

<a id="reading-the-numbers"></a>
## Reading the numbers

The "Technical details" section of each comment comes from credit risk, where a lender asks how likely a borrower is to default and how much would be lost.

| Term | Plain meaning |
|---|---|
| Probability of failure (PD), 95% upper bound | Out of this agent's recent pull requests, how many were sent back or needed a fix later. Kefil uses a cautious upper estimate, so a short history counts against the agent rather than for it. |
| Exposure (EAD) | How much the change touches: its size, how many files, and whether code changed without a test. |
| Loss given failure (LGD) | How bad a mistake in these files would be. Documentation is low, application code is higher, sign-in or payments higher still. |
| Expected loss (EL) | The three multiplied together. The rating (AAA to D) is a band of this number. |
| Path class (R1 to R4) | The most sensitive kind of file the change touches. R4 is always a block. |

Full definitions: [RISK-ENGINE.md](RISK-ENGINE.md).
