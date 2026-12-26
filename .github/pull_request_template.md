<!-- Describe the change above this line. -->

Agent: <name>
Cause: <#number>

<!--
Kefil reads these two lines (docs/AGENT-INSTRUCTIONS.md). Lines left as
<name> or <#number> are ignored.

For the Agent line, replace <name> with the agent's name as written in
.github/kefil-map.json (in this repository: claude-gelistirme, or gemini
for work drafted with Gemini), or write "none" if a person made the change.

The Cause line is for fixes only. If this pull request repairs an earlier merged one, replace
<#number> with it, as in "Cause: #123" (or "Neden: #123"). Write it also when a
person spotted the problem and asked the agent to fix it. "Cause: unknown"
counts as a fix that is not linked: use it only if the cause really cannot be
found. If this is not a fix, leave the line as it is or delete it; never leave
a bare "Cause:" with nothing after it, because Kefil counts that as a fix.
Optionally add "Detected-by: person" or "Detected-by: check".

In this repository Kefil's line check fails if the Agent line is missing or
still reads <name>, and warns if it names an unknown agent.
-->
