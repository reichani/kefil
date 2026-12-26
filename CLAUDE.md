# Working in this repository

Kefil rates its own pull requests, so every pull request you open here is measured. Two lines in the description decide how it is counted (docs/AGENT-INSTRUCTIONS.md).

## Agent line

End every pull request description with exactly this line, outside any code block:

```text
Agent: claude-gelistirme
```

Use this name and no other, not `claude` or a variant: a second spelling would be counted as a separate agent (the agent map in `.github/kefil-map.json` lists the names it knows). A change a person made writes `Agent: none`.

## Cause line on fixes

If the pull request fixes or reverts a defect in an earlier merged pull request, add a line naming it:

```text
Cause: #123
```

`Neden: #123` is the same line in Turkish. Write it also when a person noticed the problem and asked you to fix it. Find the pull request that introduced the problem first (`git log`, `git blame`, the pull-request history). Write `Cause: unknown` only if the search finds nothing, and say in the description what you checked. A pull request that only continues or extends earlier work is not a fix and gets no Cause line, because the line counts the earlier work as defective.

## Checks

The `agent-lines` workflow runs Kefil's line check (`python3 src/kefil_cli.py check --require-agent`) on every pull request. It fails when the Agent line is missing or left as the template's `<name>`, and warns, without failing, when a line names an agent the map does not know or a fix names no pull request. Fix the description and the check runs again. Work drafted with Gemini writes `Agent: gemini`, which the map knows as a separate agent.

The `data-boundary` workflow fails a pull request that adds a secret, personal data, an internal URL or anything under `data/participants/` that is not an aggregate table (docs/DATA-BOUNDARY.md, Automatic check). Do not add `kefil-boundary: allow` to get past it; remove the value. Only the maintainer decides that a match is intended, except for test samples in `tests/test_data_boundary.py`.

Run the tests before opening a pull request (standard library only):

```text
python -m unittest discover -s tests
```
