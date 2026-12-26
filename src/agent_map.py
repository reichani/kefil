# SPDX-License-Identifier: Apache-2.0
"""Kefil agent map: which agents work in a repository, before they are measured.

Kefil works in three steps:

  1. Analyse: read the repository's closed pull requests and note how each one
     can be tied to an agent (an Agent line, a label, a bot account, a branch
     prefix), without reading code or diffs.
  2. Map: a person confirms which branch prefixes and bots belong to which agent,
     who answers for each agent (its kefil), and which work is not agent work.
     The map is a small JSON file kept in the repository (`.github/kefil-map.json`),
     so confirming or changing it is a reviewed pull request.
  3. Measure: only then are channels counted and rated (collector.py,
     risk_engine.py), and the result is written up in plain language (report.py).

This module holds steps 1 and 2. The file format and the rules are specified in
docs/AGENT-MAP.md; if the code and that document disagree, the code has a bug.

Only branch names, bot account names and counts are read here. Titles, bodies and
diffs are not stored or printed (docs/DATA-BOUNDARY.md). Standard library only.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime

MAP_PATH = ".github/kefil-map.json"
MAP_VERSION = 1
SUGGEST_MIN = 3            # sources with fewer closed pull requests are listed, not suggested
_PREFIX_RE = re.compile(r"^[\w.-]+/")
_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._/-]{0,63}$")
_OWNER_MAX = 80


class MapError(ValueError):
    """The map file is not valid; the message says what to fix."""


@dataclass(frozen=True)
class AgentMap:
    """The confirmed map. Every field is optional; an empty map changes nothing."""
    branch_prefixes: dict[str, str] = field(default_factory=dict)   # "content/" -> "writer-agent"
    bots: dict[str, str] = field(default_factory=dict)              # "renovate[bot]" -> "renovate"
    not_agents: tuple[str, ...] = ()        # branch prefixes or bot logins that are people or out of scope
    default_agent: str | None = None        # channel for any branch no prefix matches
    owners: dict[str, str] = field(default_factory=dict)            # agent -> who answers for it
    default_owner: str | None = None        # who answers for any agent without an owners entry
    source: str | None = None               # where the map was read from, for the report
    aliases: dict[str, str] = field(default_factory=dict)           # "claude" -> "dev-assistant"

    @property
    def empty(self) -> bool:
        return not (self.branch_prefixes or self.bots or self.not_agents or self.default_agent or self.owners
                    or self.default_owner or self.aliases)

    def canonical(self, agent: str | None) -> str | None:
        """The agent's name as the map counts it: an alias becomes the agent it names."""
        return self.aliases.get(agent, agent) if agent else agent

    def owner(self, agent: str) -> str | None:
        return self.owners.get(agent) or self.default_owner

    def agents(self) -> list[str]:
        """Every agent the map names, in a stable order."""
        names = (set(self.branch_prefixes.values()) | set(self.bots.values()) | set(self.owners)
                 | set(self.aliases.values()))
        if self.default_agent:
            names.add(self.default_agent)
        return sorted(names)

    def resolve(self, branch: str | None, login: str | None) -> tuple[str | None, str]:
        """(agent, how) for a pull request without an Agent line or label.

        how is one of: "bot", "prefix", "default", "not-agent", "none". Longer
        prefixes are tried first, so `content-plan/` wins over `content/`.
        """
        branch = branch or ""
        login = (login or "").lower()
        for item in self.not_agents:
            if (login and item.lower() == login) or (branch and branch.startswith(item)):
                return None, "not-agent"
        for bot, agent in self.bots.items():
            if login and bot.lower() == login:
                return agent, "bot"
        for prefix in sorted(self.branch_prefixes, key=len, reverse=True):
            if branch.startswith(prefix):
                return self.branch_prefixes[prefix], "prefix"
        if self.default_agent and branch:
            return self.default_agent, "default"
        return None, "none"


def _clean_agent(value, where: str) -> str:
    if not isinstance(value, str) or not _NAME_RE.fullmatch(value.strip().lower()):
        raise MapError(f"{where}: agent names use lower-case letters, digits and . _ / - only, got {value!r}")
    return value.strip().lower()


def parse_map(data, source: str | None = None) -> AgentMap:
    """Validate a map read from JSON. Unknown keys are refused, so a typo is not silently ignored."""
    if not isinstance(data, dict):
        raise MapError("the map must be a JSON object")
    allowed = {"version", "branch_prefixes", "bots", "not_agents", "default_agent", "owners", "default_owner",
               "aliases", "$comment"}
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise MapError(f"unknown key(s) in the map: {', '.join(unknown)}")
    if data.get("version", MAP_VERSION) != MAP_VERSION:
        raise MapError(f"map version must be {MAP_VERSION}")

    def mapping(key):
        value = data.get(key) or {}
        if not isinstance(value, dict):
            raise MapError(f"{key} must be an object")
        return value

    prefixes = {}
    for k, v in mapping("branch_prefixes").items():
        if not isinstance(k, str) or not k.strip():
            raise MapError("branch_prefixes keys must be non-empty strings")
        prefixes[k.strip()] = _clean_agent(v, f"branch_prefixes[{k!r}]")
    bots = {str(k).strip(): _clean_agent(v, f"bots[{k!r}]") for k, v in mapping("bots").items()}
    def one_line(v, where):
        if not isinstance(v, str) or not v.strip() or len(v) > _OWNER_MAX or "\n" in v or "|" in v:
            raise MapError(f"{where} must be a short one-line name or role")
        return v.strip()

    owners = {_clean_agent(k, "owners"): one_line(v, f"owners[{k!r}]") for k, v in mapping("owners").items()}
    default_owner = one_line(data["default_owner"], "default_owner") if data.get("default_owner") else None
    not_agents = data.get("not_agents") or []
    if not isinstance(not_agents, list) or not all(isinstance(x, str) and x.strip() for x in not_agents):
        raise MapError("not_agents must be a list of branch prefixes or bot logins")
    default = data.get("default_agent")
    default = _clean_agent(default, "default_agent") if default else None
    aliases = {_clean_agent(k, "aliases"): _clean_agent(v, f"aliases[{k!r}]") for k, v in mapping("aliases").items()}
    for alias, agent in aliases.items():
        if alias == agent:
            raise MapError(f"aliases[{alias!r}] names itself")
        if agent in aliases:
            raise MapError(f"aliases[{alias!r}] points to {agent!r}, which is itself an alias; "
                           f"point it to {aliases[agent]!r}")
    named = set(prefixes.values()) | set(bots.values()) | set(owners) | ({default} if default else set())
    clash = sorted(named & set(aliases))
    if clash:
        raise MapError(f"{', '.join(clash)}: an alias cannot also be used as an agent name in the map; "
                       f"use the agent it points to")
    return AgentMap(prefixes, bots, tuple(x.strip() for x in not_agents), default, owners, default_owner, source,
                    aliases)


def load_map_text(text: str | None, source: str | None = None) -> AgentMap:
    if text is None:
        return AgentMap(source=None)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise MapError(f"{source or 'map'} is not valid JSON: {e.msg} (line {e.lineno})") from None
    return parse_map(data, source)


# ---------------------------------------------------------------------------
# Step 1: analyse
# ---------------------------------------------------------------------------

def branch_prefix(branch: str | None) -> str | None:
    """`content/2026-12-01-story` -> `content/`; a branch without a slash has no prefix."""
    m = _PREFIX_RE.match(branch or "")
    return m.group(0) if m else None


@dataclass
class Source:
    """One way a group of pull requests can be tied to an agent."""
    kind: str            # "unmapped-prefix", "unmapped-bot", or "default-prefix" (fell to default_agent)
    key: str             # agent name, bot login or branch prefix
    agent: str | None
    closed: int = 0
    last: datetime | None = None


@dataclass
class MapAnalysis:
    agents: dict[str, dict]        # agent -> {"how": set, "closed": int, "last": datetime|None, "owner": str|None}
    unmapped: list[Source]         # prefixes and bots seen but not in the map, most work first
    unattributed: int              # pull requests no rule ties to anyone
    total: int                     # pull requests analysed
    idle: list[str]                # agents in the map with no closed pull request in the analysis period
    no_owner: list[str]            # agents with work but no owner in the map
    suggestion: dict               # JSON to add to the map for the unmapped sources


def _norm(pr: dict) -> dict:
    from collector import parse_time
    user = pr.get("user") or {}
    return {
        "number": int(pr["number"]),
        "body": pr.get("body") or "",
        "labels": [l["name"] if isinstance(l, dict) else str(l) for l in pr.get("labels") or []],
        "bot": user.get("type") == "Bot",
        "login": user.get("login") if user.get("type") == "Bot" else None,
        "branch": ((pr.get("head") or {}).get("ref")) or "",
        "closed_at": parse_time(pr.get("closed_at")),
    }


def attribute(pr: dict, agent_map: AgentMap, agent_keys) -> tuple[str | None, str, bool]:
    """(agent, how, attributed) for one normalised pull request.

    Order: an Agent line or label in the pull request (the agent's own declaration)
    wins; then the map; a bot account with no map entry is attributed without a
    channel, as before. A name listed under the map's aliases is counted as the
    agent it points to. how is "declared", "human", or AgentMap.resolve's value."""
    from collector import parse_author
    agent, human = parse_author(pr["body"], pr["labels"], agent_keys)
    if agent:
        return agent_map.canonical(agent), "declared", True
    if human:
        return None, "human", True
    agent, how = agent_map.resolve(pr["branch"], pr["login"])
    if agent:
        return agent_map.canonical(agent), how, True
    if how == "not-agent":
        return None, how, True
    return None, "none", bool(pr["bot"])


def analyse(prs, agent_map: AgentMap, window=None, agent_keys=("Agent", "Ajan")) -> MapAnalysis:
    """Step 1, and the gaps step 2 should close.

    Counts cover pull requests closed inside `window` (collector.Window), the same
    ones the channel counts use; "last" is the most recent closing among all of
    `prs`, so an agent that worked only in the held-back days is not called idle."""
    agents: dict[str, dict] = {}
    unmapped: dict[tuple[str, str], Source] = {}
    unattributed = total = 0
    seen = set()
    for p in map(_norm, prs):
        if p["number"] in seen or p["closed_at"] is None or (window and p["closed_at"] < window.start):
            continue
        seen.add(p["number"])
        inside = window is None or window.contains(p["closed_at"])
        agent, how, attributed = attribute(p, agent_map, agent_keys)
        if agent:
            a = agents.setdefault(agent, {"how": set(), "closed": 0, "last": None, "owner": agent_map.owner(agent)})
            a["how"].add(how)
            a["closed"] += inside
            if a["last"] is None or p["closed_at"] > a["last"]:
                a["last"] = p["closed_at"]
        if not inside:
            continue
        total += 1
        if how in ("declared", "human", "not-agent", "prefix", "bot"):
            continue
        # Not tied by the map: note where it came from so a person can map it.
        if p["login"]:
            key = ("unmapped-bot", p["login"])
        elif branch_prefix(p["branch"]):
            key = ("default-prefix" if how == "default" else "unmapped-prefix", branch_prefix(p["branch"]))
        else:
            key = None
        if key:
            s = unmapped.setdefault(key, Source(key[0], key[1], None))
            s.closed += 1
            if s.last is None or p["closed_at"] > s.last:
                s.last = p["closed_at"]
        if not attributed:
            unattributed += 1

    idle = [a for a in agent_map.agents() if a not in agents]
    no_owner = sorted(a for a in agents if not agent_map.owner(a))
    sources = sorted(unmapped.values(), key=lambda s: (-s.closed, s.key))
    suggestion: dict = {}
    for s in sources:
        if s.closed < SUGGEST_MIN or s.kind == "default-prefix":
            continue
        name = re.sub(r"[^a-z0-9._-]+", "-", s.key.lower().replace("[bot]", "")).strip("-./_") or "agent"
        suggestion.setdefault("bots" if s.kind == "unmapped-bot" else "branch_prefixes", {})[s.key] = name
    return MapAnalysis(dict(sorted(agents.items())), sources, unattributed, total, idle, no_owner, suggestion)


# ---------------------------------------------------------------------------
# Line check: warn when a pull request will not count as intended
# ---------------------------------------------------------------------------

def check_lines(pr: dict, agent_map: AgentMap, agent_keys=("Agent", "Ajan"),
                cause_keys=("Cause", "Neden"), require_agent: bool = False) -> list[tuple[str, str]]:
    """Advice for one open pull request (GitHub REST shape), as (level, message).

    level is "error", "warning" or "notice". By default nothing here blocks a pull
    request: the check exists so a missing or misspelt line is fixed before the
    pull request is counted (docs/AGENT-MAP.md, Checking pull requests). With
    require_agent, a missing Agent line (or one left as the template's
    placeholder) is an "error", which the command line turns into a failed check.
    Messages hold only agent names, which clean_name has made safe to print,
    never the description."""
    from collector import _key_pattern, _without_code_blocks, is_fix, is_placeholder, parse_author, parse_causes
    p = _norm(pr)
    out: list[tuple[str, str]] = []
    agent, human = parse_author(p["body"], p["labels"], agent_keys)
    key = agent_keys[0]
    known = agent_map.agents()
    if agent:
        target = agent_map.canonical(agent)
        if target != agent:
            out.append(("notice", f"`{agent}` is an alias in the agent map; this pull request counts as `{target}`. "
                                  f"Writing `{key}: {target}` keeps the name the same everywhere."))
        elif known and agent not in known:
            out.append(("warning", f"`{key}: {agent}` names an agent that is not in the agent map ({MAP_PATH}). "
                                   f"Use one of {', '.join(f'`{a}`' for a in known)}, or add the name to the map, "
                                   f"so this work is not counted as a separate agent."))
    elif not human and not p["bot"]:
        mapped, how = agent_map.resolve(p["branch"], p["login"])
        if how != "not-agent":
            placeholder = any(is_placeholder(m.group(1)) for m in re.finditer(
                rf"^[ \t>*_-]*(?:{_key_pattern(agent_keys)})[*_]*[ \t]*:[*_]*[ \t]*([^\n\r]+?)[ \t*_]*$",
                _without_code_blocks(p["body"] or ""), flags=re.I | re.M))
            first = (f"The `{key}:` line is still the template's placeholder, which is not counted."
                     if placeholder else f"No `{key}:` line.")
            text = (f"{first} Add `{key}: <agent name>` at the end of the description for an agent's "
                    f"work, or `{key}: none` for a person's change.")
            if mapped:
                text += f" Until then the agent map counts it as `{agent_map.canonical(mapped)}` ({how})."
            out.append(("error" if require_agent else "warning", text))
    if is_fix(pr.get("title"), p["body"], cause_keys) and not (parse_causes(p["body"], cause_keys) - {p["number"]}):
        out.append(("warning", f"This pull request is marked as a fix but names no pull request. Write "
                               f"`{cause_keys[0]}: #NNN` with the merged pull request it repairs; use "
                               f"`{cause_keys[0]}: unknown` only if the cause cannot be found."))
    return out
