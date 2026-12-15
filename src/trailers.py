# SPDX-License-Identifier: Apache-2.0
"""Read who made a pull request and what it fixes, from the lines a team already writes.

Kefil does not ask a team to adopt its own convention. It recognises:

  agent    "Agent: <name>" or "Ajan: <name>". "Agent: none" (or human, yok, insan)
           declares that a person made the change, which also counts as attributed.
  cause    "Cause: #NNN" or "Neden: #NNN", several numbers or pull-request links
           allowed. "Neden: bilinmiyor" / "Cause: unknown" marks a fix whose cause
           is not known: it counts as a fix, but not as a linked one.
  revert   GitHub's own revert pull requests: a title starting 'Revert "' or a
           body with "Reverts owner/repo#NNN" or "This reverts commit <sha>".

Keys are case-insensitive and must start a line. A line whose value is an
unfilled template placeholder such as "Agent: <name>" or "Cause: <#number>" is
ignored. The result feeds the counts in
docs/RISK-ENGINE.md: a pull request with causes adds to the escaped count of each
cause it names, and fixes with and without a link give DataQuality.fixes_total and
fixes_linked.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

AGENT_KEYS = ("agent", "ajan")
CAUSE_KEYS = ("cause", "neden")
HUMAN_VALUES = {"none", "human", "yok", "insan"}

_LINE = re.compile(r"^[ \t]*([A-Za-zİıÇçĞğÖöŞşÜü]+)[ \t]*:[ \t]*(.*?)[ \t]*$", re.M)
_NUMBER = re.compile(r"(?:#|/pull/)(\d+)\b")
_REVERTS_PR = re.compile(r"^[ \t]*Reverts[ \t]+(?:[\w.-]+/[\w.-]+)?#(\d+)\b", re.M | re.I)
_REVERTS_COMMIT = re.compile(r"^[ \t]*This reverts commit [0-9a-f]{7,40}\b", re.M | re.I)


@dataclass(frozen=True)
class PullRequestTrailers:
    agent: str | None        # agent name, None if not declared or declared human
    declared_human: bool     # "Agent: none" and the like
    is_fix: bool             # a cause line or a revert
    causes: tuple[int, ...]  # pull requests this one fixes; empty if not linked

    @property
    def attributed(self) -> bool:
        """Author kind is known from the text. A bot account is attributed by the collector."""
        return self.agent is not None or self.declared_human

    @property
    def linked(self) -> bool:
        return self.is_fix and bool(self.causes)


def _placeholder(value: str) -> bool:
    """An unfilled template value such as `<name>` or `<#number>`."""
    value = value.strip("`*_ \t")
    return len(value) > 1 and value.startswith("<") and value.endswith(">")


def _key(word: str) -> str:
    return word.replace("İ", "i").lower()


def parse(title: str, body: str | None) -> PullRequestTrailers:
    body = body or ""
    agent, human, is_fix, causes = None, False, False, []

    for word, value in _LINE.findall(body):
        key = _key(word)
        if key in AGENT_KEYS and agent is None and not human:
            if _placeholder(value):
                continue
            if value.lower() in HUMAN_VALUES:
                human = True
            elif value:
                agent = value
        elif key in CAUSE_KEYS:
            if _placeholder(value):
                continue
            is_fix = True
            causes += [int(n) for n in _NUMBER.findall(value)]

    reverts = [int(n) for n in _REVERTS_PR.findall(body)]
    if reverts or _REVERTS_COMMIT.search(body) or (title or "").startswith('Revert "'):
        is_fix = True
        causes += reverts

    return PullRequestTrailers(agent, human, is_fix, tuple(dict.fromkeys(causes)))
