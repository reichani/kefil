# SPDX-License-Identifier: Apache-2.0
"""Kefil repository scan: find agent work across one or many repositories.

The agent map (agent_map.py) ties pull requests to agents in one repository.
Before that, a team often does not know where its agents are. This module
scans repositories for three kinds of evidence and proposes what to map:

  - Pull requests: which agents opened them, and which branch prefixes and bot
    accounts are not yet mapped (agent_map.analyse).
  - Configuration: agent instruction files (CLAUDE.md, AGENTS.md, Copilot,
    Cursor, Gemini) and agent definitions (`.claude/agents/*.md`).
  - Workflows: GitHub Actions workflows that call an AI model or agent, whether
    they run on a schedule, and whether they can write (push, open pull requests).

It reads file names and the text of workflow files only; it does not read code,
pull-request titles, descriptions or diffs into its output. The rules are in
docs/AGENT-MAP.md (Scanning repositories). The markers are heuristics: a scan
proposes, a person confirms in the map. Standard library only.
"""
from __future__ import annotations

import json
import re
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime, timezone

import agent_map as amap
from collector import APIError, GitHub

INSTRUCTION_FILES = {
    "CLAUDE.md": "Claude Code", ".claude/CLAUDE.md": "Claude Code", "AGENTS.md": "AGENTS.md (Codex and others)",
    "GEMINI.md": "Gemini CLI", ".github/copilot-instructions.md": "GitHub Copilot",
    ".cursorrules": "Cursor", ".windsurfrules": "Windsurf",
}
DEFINITION_DIRS = {".claude/agents/": "Claude Code subagent", ".github/agents/": "GitHub Copilot agent",
                   ".cursor/rules/": "Cursor rule"}
# A workflow line matching one of these calls an AI model or agent (heuristic; docs/AGENT-MAP.md).
AI_MARKERS = [
    (re.compile(r"anthropics/claude-code-(?:base-)?action", re.I), "Claude Code Action"),
    (re.compile(r"@anthropic-ai/(?:claude-agent-sdk|claude-code)|\bclaude\s+-p\b|api\.anthropic\.com", re.I), "Claude (SDK or CLI)"),
    (re.compile(r"openai/codex|@openai/codex|\bcodex\s+exec\b", re.I), "OpenAI Codex"),
    (re.compile(r"api\.openai\.com|\bOPENAI_API_KEY\b", re.I), "OpenAI API"),
    (re.compile(r"google-github-actions/run-gemini-cli|@google/gemini-cli|generativelanguage\.googleapis", re.I), "Gemini"),
    (re.compile(r"\baider\b", re.I), "Aider"),
    (re.compile(r"\bgh\s+copilot\b|github/copilot[\w-]*|copilot-(?:cli|agent|swe-agent)", re.I), "GitHub Copilot"),
    (re.compile(r"\bANTHROPIC_API_KEY\b", re.I), "Claude (API key)"),
]
WRITE_MARKERS = re.compile(
    r"contents:\s*write|pull-requests:\s*write|\bgit\s+push\b|\bgh\s+pr\s+create\b|create-pull-request", re.I)
SCHEDULE_RE = re.compile(r"^\s*schedule\s*:", re.M)
MAX_WORKFLOWS = 60


@dataclass
class Workflow:
    path: str
    ai: list[str]
    scheduled: bool
    writes: bool


@dataclass
class RepoScan:
    repo: str
    has_map: bool = False
    instructions: list[str] = field(default_factory=list)     # "CLAUDE.md (Claude Code)"
    definitions: dict[str, list[str]] = field(default_factory=dict)  # kind -> names
    workflows: list[Workflow] = field(default_factory=list)
    analysis: amap.MapAnalysis | None = None
    error: str | None = None

    @property
    def agent_work(self) -> bool:
        return bool(self.instructions or self.definitions or self.workflows
                    or (self.analysis and self.analysis.agents))


def classify_tree(paths) -> tuple[list[str], dict[str, list[str]], list[str]]:
    """(instruction files, agent definitions by kind, workflow paths) from a file list."""
    paths = list(paths)
    instructions = [f"{p} ({INSTRUCTION_FILES[p]})" for p in sorted(paths) if p in INSTRUCTION_FILES]
    definitions: dict[str, list[str]] = {}
    for d, kind in DEFINITION_DIRS.items():
        names = sorted(p[len(d):].rsplit(".", 1)[0] for p in paths
                       if p.startswith(d) and "/" not in p[len(d):] and p.endswith((".md", ".mdc")))
        if names:
            definitions[kind] = names
    workflows = sorted(p for p in paths if p.startswith(".github/workflows/") and p.endswith((".yml", ".yaml")))
    return instructions, definitions, workflows


def classify_workflow(path: str, text: str) -> Workflow | None:
    """A workflow that calls an AI model or agent, or None."""
    lines = [l for l in text.splitlines() if not l.lstrip().startswith("#")]
    body = "\n".join(lines)
    ai = []
    for rx, name in AI_MARKERS:
        if rx.search(body) and name not in ai:
            ai.append(name)
    if not ai:
        return None
    return Workflow(path, ai, bool(SCHEDULE_RE.search(body)), bool(WRITE_MARKERS.search(body)))


def scan_repo(gh: GitHub, since_window, agent_keys=("Agent", "Ajan")) -> RepoScan:
    out = RepoScan(gh.repo)
    try:
        meta = gh._request("GET", f"/repos/{gh.repo}")
        branch = meta.get("default_branch") or "main"
        tree = gh._request("GET", f"/repos/{gh.repo}/git/trees/{urllib.parse.quote(branch)}", {"recursive": "1"})
        paths = [t["path"] for t in (tree or {}).get("tree", []) if t.get("type") == "blob"]
        out.instructions, out.definitions, wf_paths = classify_tree(paths)
        out.has_map = amap.MAP_PATH in paths
        for p in wf_paths[:MAX_WORKFLOWS]:
            text = gh.file_text(p, branch)
            w = classify_workflow(p, text or "")
            if w:
                out.workflows.append(w)
        map_text = gh.file_text(amap.MAP_PATH, branch) if out.has_map else None
        agent_map = amap.load_map_text(map_text, amap.MAP_PATH if map_text else None)
        prs = gh.closed_pulls_since(since_window.start)
        out.analysis = amap.analyse(prs, agent_map, window=since_window, agent_keys=agent_keys)
    except (APIError, amap.MapError) as e:
        out.error = str(e)
    return out


def list_repos(gh_factory, owner: str, include_archived=False, include_forks=False) -> list[str]:
    """Repositories of an organization or user that the token can see."""
    gh = gh_factory(f"{owner}/x")
    found = None
    for path, params in ((f"/orgs/{owner}/repos", {"type": "all"}), ("/user/repos", {"affiliation": "owner"}),
                         (f"/users/{owner}/repos", {"type": "owner"})):
        try:
            items = []
            for page in range(1, 11):
                batch = gh._request("GET", path, {**params, "per_page": 100, "page": page})
                if not batch:
                    break
                items.extend(batch)
                if len(batch) < 100:
                    break
        except APIError:
            continue
        items = [r for r in items if (r.get("owner") or {}).get("login", "").lower() == owner.lower()]
        if items:
            found = items
            break
    if not found:
        raise APIError(f"no repositories of {owner} are visible to this token")
    return sorted(r["full_name"] for r in found
                  if (include_archived or not r.get("archived")) and (include_forks or not r.get("fork")))


TEXT = {
    "tr": {
        "title": "Kefil depo taraması: {date}",
        "lead": "{n} depo tarandı; {k} tanesinde ajan izi var. Tarama öneri verir; hangi işin hangi ajana ait olduğunu siz onaylarsınız.",
        "cols": "| Depo | PR açan ajanlar | Tanımlı ajanlar ve talimat dosyaları | Yapay zekâ iş akışları | Harita |",
        "map.yes": "var",
        "map.no": "yok",
        "none": "-",
        "repo.h": "{repo}",
        "agents": "PR açan ajanlar (son {days} gün): {items}.",
        "unmapped": "Hiçbir ajana bağlanamayan işler: {items}.",
        "defaulted": "Varsayılan ajana düşen işler: {items}.",
        "instructions": "Talimat dosyaları: {items}.",
        "definitions": "{kind} tanımları ({n}): {items}.",
        "silent": "Tanımlı olup PR geçmişinde adı geçmeyen: {items}. Bunlar PR açmayan, başka bir ajanın içinde çalışan ajanlar olabilir; haritada ayrı kanal gerekmez, ama sahibi belli olmalı.",
        "workflows": "Yapay zekâ çağıran iş akışları:",
        "wf": "`{path}`: {ai}; {sched}; {writes}.",
        "sched.yes": "zamanlanmış",
        "sched.no": "elle ya da olaya bağlı",
        "writes.yes": "depoya yazabiliyor ya da PR açabiliyor",
        "writes.no": "yazma izni görünmüyor",
        "nomap": "Bu depoda harita yok. Aşağıdaki öneriyi `{path}` olarak ekleyip bir PR ile onaylayın.",
        "error": "Taranamadı: {e}",
        "more": "ve {n} tane daha",
        "next.h": "Sonraki adım",
        "next": "Haritası olmayan ve ajan izi bulunan depolar: {items}. Her biri için önerilen haritayı bir PR ile ekleyin; ardından haftalık rapor iş akışını (examples/workflows/kefil-report.yml) kurun.",
        "next.none": "Ajan izi olan her depoda harita var.",
        "footer": "Kefil karar vermez; kararı siz verirsiniz. Tarama PR başlığı, açıklaması ya da kod okumaz; yalnız dosya adlarını ve iş akışı dosyalarını okur.",
    },
    "en": {
        "title": "Kefil repository scan: {date}",
        "lead": "{n} repositories scanned; {k} show agent work. The scan proposes; you confirm which work belongs to which agent.",
        "cols": "| Repository | Agents opening pull requests | Agent definitions and instruction files | AI workflows | Map |",
        "map.yes": "yes",
        "map.no": "no",
        "none": "-",
        "repo.h": "{repo}",
        "agents": "Agents opening pull requests (last {days} days): {items}.",
        "unmapped": "Work tied to no agent: {items}.",
        "defaulted": "Work that fell to the default agent: {items}.",
        "instructions": "Instruction files: {items}.",
        "definitions": "{kind} definitions ({n}): {items}.",
        "silent": "Defined but never named in pull-request history: {items}. These may be agents that do not open pull requests, running inside another agent; they need no channel in the map, but they need an owner.",
        "workflows": "Workflows that call an AI model or agent:",
        "wf": "`{path}`: {ai}; {sched}; {writes}.",
        "sched.yes": "scheduled",
        "sched.no": "manual or event-driven",
        "writes.yes": "can write to the repository or open pull requests",
        "writes.no": "no write permission seen",
        "nomap": "This repository has no map. Add the suggestion below as `{path}` and confirm it with a pull request.",
        "error": "Could not scan: {e}",
        "more": "and {n} more",
        "next.h": "Next step",
        "next": "Repositories with agent work and no map: {items}. Add the suggested map to each with a pull request, then install the weekly report workflow (examples/workflows/kefil-report.yml).",
        "next.none": "Every repository with agent work has a map.",
        "footer": "Kefil does not decide; you do. The scan reads no pull-request titles, descriptions or code; only file names and workflow files.",
    },
}


def _names(items, t, limit=10) -> str:
    items = list(items)
    s = ", ".join(f"`{i[0]}` ({i[1]})" if isinstance(i, tuple) else f"`{i}`" for i in items[:limit])
    return s + (" " + t["more"].format(n=len(items) - limit) if len(items) > limit else "")


def suggested_map(s: RepoScan) -> dict:
    """A starting map for a repository: unmapped branch prefixes and bots."""
    a = s.analysis
    sug = dict(a.suggestion) if a else {}
    return {"version": amap.MAP_VERSION, **sug} if sug else {}


def render(scans: list[RepoScan], days: int, lang="tr", today=None) -> str:
    t = TEXT[lang]
    date = (today or datetime.now(timezone.utc)).strftime("%Y-%m-%d")
    with_work = [s for s in scans if s.agent_work]
    out = [f"## {t['title'].format(date=date)}", "", t["lead"].format(n=len(scans), k=len(with_work)), "",
           t["cols"], "|---|---|---|---|---|"]
    for s in scans:
        a = s.analysis
        # Count the agents the detail section lists: those with work closed inside the window.
        # An agent seen only in the held-back days has closed == 0 and is not listed below.
        agents = sum(1 for v in a.agents.values() if v["closed"]) if a else 0
        defs = sum(len(v) for v in s.definitions.values()) + len(s.instructions)
        out.append(f"| `{s.repo}` | {agents or t['none']} | {defs or t['none']} | {len(s.workflows) or t['none']} | "
                   f"{t['map.yes'] if s.has_map else t['map.no']} |")
    for s in with_work + [s for s in scans if s.error and not s.agent_work]:
        out += ["", f"### {s.repo}", ""]
        if s.error:
            out.append(t["error"].format(e=s.error))
            continue
        a = s.analysis
        active = [(n, v["closed"]) for n, v in a.agents.items() if v["closed"]] if a else []
        if active:
            out.append(t["agents"].format(days=days, items=_names(active, t)))
        if a:
            un = [(x.key, x.closed) for x in a.unmapped if x.kind != "default-prefix"]
            de = [(x.key, x.closed) for x in a.unmapped if x.kind == "default-prefix"]
            if un:
                out.append(t["unmapped"].format(items=_names(un, t)))
            if de:
                out.append(t["defaulted"].format(items=_names(de, t)))
        if s.instructions:
            out.append(t["instructions"].format(items=", ".join(s.instructions)))
        seen = set(a.agents) if a else set()
        for kind, names in s.definitions.items():
            out.append(t["definitions"].format(kind=kind, n=len(names), items=_names(names, t)))
            silent = [n for n in names if n.lower() not in seen]
            if silent and kind == "Claude Code subagent":
                out.append(t["silent"].format(items=_names(silent, t)))
        if s.workflows:
            out += ["", t["workflows"], ""]
            out += [f"{i}. " + t["wf"].format(path=w.path, ai=", ".join(w.ai),
                                             sched=t["sched.yes" if w.scheduled else "sched.no"],
                                             writes=t["writes.yes" if w.writes else "writes.no"])
                    for i, w in enumerate(s.workflows, 1)]
        sug = suggested_map(s)
        if not s.has_map:
            out += ["", t["nomap"].format(path=amap.MAP_PATH)]
        if sug:
            out += ["", "```json", json.dumps(sug, indent=2, ensure_ascii=False), "```"]
    missing = [s.repo for s in with_work if not s.has_map and not s.error]
    out += ["", f"### {t['next.h']}", "", t["next"].format(items=_names(missing, t)) if missing else t["next.none"],
            "", f"<sub>{t['footer']}</sub>", ""]
    return "\n".join(out)


def as_json(scans: list[RepoScan]) -> dict:
    out = []
    for s in scans:
        a = s.analysis
        out.append({
            "repo": s.repo, "has_map": s.has_map, "error": s.error,
            "agents": {n: {"closed": v["closed"], "recognised_by": sorted(v["how"])} for n, v in (a.agents if a else {}).items()},
            "unmapped": [{"kind": x.kind, "source": x.key, "closed": x.closed} for x in (a.unmapped if a else [])],
            "instructions": s.instructions, "definitions": s.definitions,
            "workflows": [vars(w) for w in s.workflows], "suggested_map": suggested_map(s),
        })
    return {"repositories": out}
