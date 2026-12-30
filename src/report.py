# SPDX-License-Identifier: Apache-2.0
"""Kefil weekly report: the agent map and each agent's record, in plain language.

One Markdown page for the person who answers for the agents, not for an engineer:

  1. Who worked: every agent seen in the period, how it was recognised, and who
     answers for it (step 2, agent_map.py).
  2. How far each agent can be trusted, in sentences (step 3, risk_engine.py).
  3. What needs a decision this week, as a short numbered list.

The numbers behind every sentence are in a collapsed section at the end, so the
page can be checked. The report says what was measured and what was not; it never
turns a channel without enough history into a verdict. Kefil does not decide.
Specified in docs/AGENT-MAP.md. Standard library only.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone

from agent_map import AgentMap, MapAnalysis, MAP_PATH, SUGGEST_MIN
from collector import ChannelCounts
from progress import readiness, describe, describe_quality
from risk_engine import MIN_ATTRIBUTION_PCT, MIN_CAUSE_LINKED_PCT, MIN_RATED, MIN_WINDOW_DAYS, data_gaps, rate_channel

MARKER = "<!-- kefil:weekly-report -->"
NO_CHECK_MIN = 10        # an agent with this many closed units and none stopped gets a question
MAX_LIST = 8             # names listed in one sentence before "and N more"
DOCS = "https://github.com/reichani/kefil/blob/main/docs/AGENT-MAP.md"

TEXT = {
    "tr": {
        "title": "Kefil ajan raporu: {date}",
        "lead": "Son {days} günde {agents} ajan {units} iş sonuçlandırdı. {rated} ajan ölçülebiliyor, {unrated} ajan için veri henüz yeterli değil.",
        "lead.none": "Son {days} günde hiçbir ajan işi sonuçlanmadı.",
        "lead.todo": "Bu hafta {n} konu sizden karar bekliyor (bölüm 3).",
        "lead.todo0": "Bu hafta sizden beklenen bir karar yok.",
        "gaps": "Bilgi eksik olduğu için bu hafta hiçbir ajan derecelendirilmedi. Nedeni bölüm 3'te.",
        "map.h": "1. Kim çalıştı",
        "map.intro": "Kefil ajanları PR'daki Ajan satırından, bot hesabından ya da dal adından tanır. Dal adı ve bot eşlemesini `{path}` dosyası tutar; bu dosyayı onaylayan sizsiniz.",
        "map.nomap": "Bu depoda henüz bir ajan haritası yok (`{path}`). Kefil yalnız Ajan satırı yazılmış işleri tanıyabildi.",
        "map.cols": "| Ajan | Nasıl tanındı | Dönemde sonuçlanan iş | Son iş | Kefil (hesap veren) |",
        "how.declared": "PR'daki Ajan satırı",
        "how.prefix": "dal adı",
        "how.bot": "bot hesabı",
        "how.default": "varsayılan (dal adı eşleşmedi)",
        "owner.none": "belirtilmemiş",
        "idle.row": "son {days} günde iş yok",
        "trust.h": "2. Ne kadar güvenilir",
        "trust.cols": "| Ajan | Durum | Bu dönemde ne oldu |",
        "status.rated": "Ölçülebilir",
        "status.short": "Henüz değil: {closed}/{min} iş",
        "status.gaps": "Bilgi eksik",
        "what": "{closed} işten {caught} tanesi incelemede durduruldu, birleşen {merged} işten {escaped} tanesi sonradan düzeltildi.",
        "what.bound": " Temkinli tahminle birleşen her 100 işten en fazla {up} tanesi sonradan düzeltme isteyebilir.",
        "what.short": " Güvenilir bir tahmin için {more} iş daha gerekiyor; o zamana kadar her işine bir kişi bakmalı.",
        "beside.h": "**Nota katılmayan ayrımlar** (yalnız bilgi). Kopya iş bugün durdurulan, ana dala ulaşmayan iş ise başarılı sayılıyor; aşağıdaki sayılar dereceyi, sınırları ve kararları değiştirmez:",
        "beside.caught": "Durdurulan iş {caught}: kopya işaretli {dup}, yerine başkası geçmiş {sup}, nedeni yazmayan {rest}.",
        "beside.off": "Birleşen iş {merged}: ana dala ulaştığı görülmeyen {n} ({items}). Kaybolmuş mu, sırada mı, bilerek mi başka dalda, bakın.",
        "beside.off0": "Birleşen iş {merged}: ana dala ulaştığı görülmeyen 0.",
        "beside.unknown": "Hangi dala birleştiği veride olmayan iş: {n}; bunlar ölçülmedi.",
        "todo.h": "3. Sizden beklenenler",
        "todo.none": "Bu hafta sizden beklenen bir şey yok.",
        "todo.unmapped": "Şu işler hiçbir ajana bağlanamadı: {items}. Bir ajanın işiyse haritaya ekleyin, kişilerin işiyse `not_agents` listesine yazın. Önerilen ekleme aşağıda.",
        "todo.default": "Şu dal adlarındaki işler varsayılan ajana ({agent}) yazıldı: {items}. Doğru mu, kontrol edin.",
        "todo.owner": "Kefili belli olmayan ajanlar: {items}. Her ajan için hesap veren bir kişiyi haritadaki `owners` alanına yazın.",
        "todo.idle": "Haritada olup son {days} günde hiç iş yapmayan ajanlar: {items}. Artık gerekmiyorsa yetkilerini kapatın ve haritadan çıkarın.",
        "todo.nocheck": "{agent}: {closed} işinden hiçbiri durdurulmadı. Ajan çok iyi olabilir, ama işlerine kimsenin bakmadığı anlamına da gelebilir. Bu hafta birkaç işine örneklemle bakın.",
        "todo.gap.window": "Ölçüm dönemi {days} gün; en az {min} gün gerekiyor.",
        "todo.gap.attribution": "Sonuçlanan {total} işten yalnız {part} tanesinin kimin yaptığı belli (en az %{pct} gerekiyor). Haritayı tamamlamak ya da ajan PR'larına `Agent:` veya `Ajan:` satırı eklemek bunu çözer.",
        "todo.gap.causes": "{total} düzeltmeden yalnız {part} tanesi neyi düzelttiğini söylüyor (en az %{pct} gerekiyor). Düzeltme PR'larına `Cause: #NNN` veya `Neden: #NNN` satırı ekleyin.",
        "suggest": "Önerilen harita eklemesi (`{path}`, en az {min} işi olan kaynaklar; adları siz değiştirin)",
        "more": "ve {n} tane daha",
        "details": "Sayılar ve yöntem",
        "details.cols": "| Ajan | Sonuçlanan | Durdurulan | Sonradan düzeltilen | Durdurulma oranı (tahmin) | Sonradan düzeltme, %95 üst sınır | Derece için yeterli |",
        "yes": "evet",
        "no": "hayır",
        "window": "Dönem: {start} ile {end} arası (son {hold} gün sonradan çıkan sorunlar görünsün diye dışarıda).",
        "quality": "Kimin yaptığı belli iş: {ua}/{ut}. Neyi düzelttiğini söyleyen düzeltme: {fl}/{ft}. Hiçbir kurala uymayan iş: {un}.",
        "method": "Oranlar Jeffreys önseliyle hesaplanır; kararlar ortalamaya değil %95 üst sınıra dayanır; {min} işten az olan ajana derece verilmez. Ayrıntı: [Kefil belgeleri]({docs}).",
        "footer": "Kefil karar vermez; kararı siz verirsiniz.",
        "fewer": "1'den az",
    },
    "en": {
        "title": "Kefil agent report: {date}",
        "lead": "In the last {days} days, {agents} agents completed {units} pieces of work. {rated} can be measured; for {unrated}, there is not enough data yet.",
        "lead.none": "No agent work was completed in the last {days} days.",
        "lead.todo": "{n} items need your decision this week (section 3).",
        "lead.todo0": "Nothing needs your decision this week.",
        "gaps": "No agent is rated this week because information is missing. Section 3 says what.",
        "map.h": "1. Who worked",
        "map.intro": "Kefil recognises agents by the Agent line in a pull request, a bot account or the branch name. Branch and bot mapping lives in `{path}`; you confirm that file.",
        "map.nomap": "This repository has no agent map yet (`{path}`). Kefil could only recognise work that carries an Agent line.",
        "map.cols": "| Agent | Recognised by | Completed in the period | Last work | Kefil (who answers) |",
        "how.declared": "Agent line in the pull request",
        "how.prefix": "branch name",
        "how.bot": "bot account",
        "how.default": "default (no branch match)",
        "owner.none": "not set",
        "idle.row": "no work in the last {days} days",
        "trust.h": "2. How far each agent can be trusted",
        "trust.cols": "| Agent | Status | What happened in the period |",
        "status.rated": "Measurable",
        "status.short": "Not yet: {closed}/{min} units",
        "status.gaps": "Information missing",
        "what": "Of {closed} units, {caught} were stopped in review; of {merged} merged, {escaped} needed a fix later.",
        "what.bound": " Prudently, at most {up} in every 100 merged units may need a fix later.",
        "what.short": " {more} more units are needed for a reliable estimate; until then a person should check every one.",
        "beside.h": "**Beside the grade** (for information). Today a duplicate counts as stopped, and work that never reached the default branch counts as successful; the numbers below do not change ratings, bounds or decisions:",
        "beside.caught": "Stopped units {caught}: marked as duplicate {dup}, replaced by other work {sup}, no reason given {rest}.",
        "beside.off": "Merged units {merged}: not seen on the default branch {n} ({items}). Check whether they were lost, are still waiting, or stayed on another branch on purpose.",
        "beside.off0": "Merged units {merged}: not seen on the default branch 0.",
        "beside.unknown": "Units whose target branch is not in the data: {n}; these were not measured.",
        "todo.h": "3. What needs your decision",
        "todo.none": "Nothing needs your decision this week.",
        "todo.unmapped": "This work could not be tied to any agent: {items}. If it is an agent's work, add it to the map; if it is people's work, list it under `not_agents`. A suggested addition is below.",
        "todo.default": "Work on these branches was assigned to the default agent ({agent}): {items}. Check that this is right.",
        "todo.owner": "Agents with no kefil: {items}. Write the person who answers for each agent in the map's `owners`.",
        "todo.idle": "Agents in the map with no work in the last {days} days: {items}. If they are no longer needed, revoke their access and remove them from the map.",
        "todo.nocheck": "{agent}: none of its {closed} units was stopped. The agent may be very good, or no one may be looking. Check a sample of its work this week.",
        "todo.gap.window": "The period is {days} days; at least {min} are needed.",
        "todo.gap.attribution": "Only {part} of {total} completed units have a known author (at least {pct}% needed). Completing the map, or adding an `Agent:` line to agent pull requests, fixes this.",
        "todo.gap.causes": "Only {part} of {total} fixes say what they fix (at least {pct}% needed). Add a `Cause: #NNN` line to fix pull requests.",
        "suggest": "Suggested map addition (`{path}`, sources with at least {min} units; rename as you like)",
        "more": "and {n} more",
        "details": "Numbers and method",
        "details.cols": "| Agent | Completed | Stopped | Fixed later | Stopped rate (estimate) | Fixed later, 95% upper bound | Enough for a rating |",
        "yes": "yes",
        "no": "no",
        "window": "Period: {start} to {end} (the last {hold} days are left out so late problems can surface).",
        "quality": "Work with a known author: {ua}/{ut}. Fixes that say what they fix: {fl}/{ft}. Work no rule ties to anyone: {un}.",
        "method": "Rates use a Jeffreys prior; decisions use the 95% upper bound, not the average; an agent with fewer than {min} units is not rated. Details: [Kefil documentation]({docs}).",
        "footer": "Kefil does not decide; you do.",
        "fewer": "fewer than 1",
    },
}


def _per_hundred(x: float, lang: str) -> str:
    n = int(math.floor(x * 100 + 0.5))
    return str(n) if n >= 1 else TEXT[lang]["fewer"]


def _pct(x) -> str:
    return "-" if x is None else f"{x * 100:.1f}%"


def _names(items, lang: str) -> str:
    """`a`, `b` (3), ... and N more. Items are names or (name, count) pairs."""
    items = list(items)
    shown = ", ".join(f"`{i[0]}` ({i[1]})" if isinstance(i, tuple) else f"`{i}`" for i in items[:MAX_LIST])
    if len(items) > MAX_LIST:
        shown += " " + TEXT[lang]["more"].format(n=len(items) - MAX_LIST)
    return shown


def beside_the_grade(channels, lang: str) -> list[str]:
    """What the grade counts without telling it apart: declared duplicates and
    replaced work among the stopped units, and merged work not seen on the default
    branch (docs/COLLECTOR.md, Shown beside the counts). Never a rating input."""
    t = TEXT[lang]
    out = [t["beside.h"]]
    for name, c in channels.items():
        merged, off, parts = c.closed - c.caught, c.off_default_numbers, []
        if c.caught:
            parts.append(t["beside.caught"].format(
                caught=c.caught, dup=c.caught_duplicate, sup=c.caught_superseded,
                rest=c.caught - c.caught_duplicate - c.caught_superseded))
        if off:
            shown = ", ".join(f"#{n}" for n in off[:MAX_LIST])
            if len(off) > MAX_LIST:
                shown += " " + t["more"].format(n=len(off) - MAX_LIST)
            parts.append(t["beside.off"].format(merged=merged, n=len(off), items=shown))
        elif merged > c.merged_target_unknown:
            parts.append(t["beside.off0"].format(merged=merged))
        if c.merged_target_unknown:
            parts.append(t["beside.unknown"].format(n=c.merged_target_unknown))
        out.append(f"- `{name}`: {' '.join(parts)}")
    return out


def build(repo: str, collection, analysis: MapAnalysis, agent_map: AgentMap, hold_back: int,
          lang: str = "tr", today=None) -> str:
    """The report in one language, as GitHub Markdown."""
    t = TEXT[lang]
    w = collection.window
    days = (w.end - w.start).days
    q = collection.quality
    gaps = data_gaps(q)
    names = sorted(set(collection.channels) | set(collection.observations) | set(agent_map.agents()))
    ratings = {n: rate_channel(collection.channels.get(n, ChannelCounts()).history(), q) for n in names}

    todos: list[str] = []
    for g in gaps:
        if g == "window":
            todos.append(t["todo.gap.window"].format(days=q.window_days, min=MIN_WINDOW_DAYS))
        elif g == "attribution":
            todos.append(t["todo.gap.attribution"].format(part=q.units_attributed, total=q.units_total,
                                                          pct=MIN_ATTRIBUTION_PCT))
        else:
            todos.append(t["todo.gap.causes"].format(part=q.fixes_linked, total=q.fixes_total,
                                                     pct=MIN_CAUSE_LINKED_PCT))
    unmapped = [s for s in analysis.unmapped if s.kind != "default-prefix"]
    defaulted = [s for s in analysis.unmapped if s.kind == "default-prefix"]
    if unmapped:
        todos.append(t["todo.unmapped"].format(items=_names(((s.key, s.closed) for s in unmapped), lang)))
    if defaulted:
        todos.append(t["todo.default"].format(agent=agent_map.default_agent,
                                              items=_names(((s.key, s.closed) for s in defaulted), lang)))
    if analysis.no_owner:
        todos.append(t["todo.owner"].format(items=_names(analysis.no_owner, lang)))
    if analysis.idle:
        todos.append(t["todo.idle"].format(days=days + hold_back, items=_names(analysis.idle, lang)))
    for name, c in collection.channels.items():
        if c.closed >= NO_CHECK_MIN and c.caught == 0:
            todos.append(t["todo.nocheck"].format(agent=f"`{name}`", closed=c.closed))

    rated = sum(1 for r in ratings.values() if r.rated)
    date = (today or datetime.now(timezone.utc)).strftime("%Y-%m-%d")
    out = [MARKER, f"## {t['title'].format(date=date)}", ""]
    if collection.channels:
        units = sum(c.closed for c in collection.channels.values())
        out.append(t["lead"].format(days=days, agents=len(collection.channels), units=units,
                                    rated=rated, unrated=len(collection.channels) - rated))
    else:
        out.append(t["lead.none"].format(days=days))
    out[-1] += " " + (t["lead.todo"].format(n=len(todos)) if todos else t["lead.todo0"])
    if gaps:
        out += ["", t["gaps"]]

    # 1. Map
    out += ["", f"### {t['map.h']}", ""]
    out.append(t["map.nomap" if agent_map.empty else "map.intro"].format(path=agent_map.source or MAP_PATH))
    out += ["", t["map.cols"], "|---|---|---|---|---|"]
    for name, a in analysis.agents.items():
        how = ", ".join(t[f"how.{h}"] for h in ("declared", "bot", "prefix", "default") if h in a["how"])
        last = a["last"].strftime("%Y-%m-%d") if a["last"] else "-"
        out.append(f"| `{name}` | {how} | {a['closed']} | {last} | {a['owner'] or t['owner.none']} |")
    for name in analysis.idle:
        out.append(f"| `{name}` | - | 0 | {t['idle.row'].format(days=days + hold_back)} | "
                   f"{agent_map.owner(name) or t['owner.none']} |")

    # 2. Trust
    out += ["", f"### {t['trust.h']}", "", t["trust.cols"], "|---|---|---|"]
    for name in names:
        c = collection.channels.get(name, ChannelCounts())
        r = ratings[name]
        what = t["what"].format(closed=c.closed, caught=c.caught, merged=c.closed - c.caught, escaped=c.escaped)
        if r.rated:
            status = t["status.rated"]
            if r.pd_escape is not None:
                what += t["what.bound"].format(up=_per_hundred(r.pd_escape.upper95, lang))
        elif c.closed < MIN_RATED:
            status = t["status.short"].format(closed=c.closed, min=MIN_RATED)
            what += t["what.short"].format(more=MIN_RATED - c.closed)
        else:
            status = t["status.gaps"]
        out.append(f"| `{name}` | {status} | {what} |")
    out += ["", ("**İlk PR’dan itibaren geçici sinyal** (bekleme süresindeki PR’lar dahil; geç düzeltmeler henüz görünmeyebilir):"
                 if lang == "tr" else "**Provisional signal from the first PR** (including held-back PRs; late fixes may not yet be visible):")]
    for name in names:
        out.append(f"- `{name}`: {describe(readiness(collection, name, hold_back), lang)}")
    out += ["", describe_quality(q, lang)]
    if collection.channels:
        out += [""] + beside_the_grade(collection.channels, lang)

    # 3. Decisions
    out += ["", f"### {t['todo.h']}", ""]
    out += [f"{i}. {x}" for i, x in enumerate(todos, 1)] if todos else [t["todo.none"]]
    if analysis.suggestion:
        out += ["", f"<details><summary>{t['suggest'].format(path=MAP_PATH, min=SUGGEST_MIN)}</summary>", "",
                "```json", json.dumps(analysis.suggestion, indent=2, ensure_ascii=False), "```", "", "</details>"]

    # Numbers
    out += ["", f"<details><summary>{t['details']}</summary>", "", t["details.cols"], "|---|---|---|---|---|---|---|"]
    for name, c in collection.channels.items():
        r = ratings[name]
        out.append(f"| `{name}` | {c.closed} | {c.caught} | {c.escaped} | {_pct(r.pd_defect.mean)} | "
                   f"{_pct(None if r.pd_escape is None else r.pd_escape.upper95)} | {t['yes'] if r.rated else t['no']} |")
    out += ["", t["window"].format(start=w.start.date(), end=w.end.date(), hold=hold_back),
            t["quality"].format(ua=q.units_attributed, ut=q.units_total, fl=q.fixes_linked, ft=q.fixes_total,
                                un=collection.unattributed_closed),
            t["method"].format(min=MIN_RATED, docs=DOCS), "", "</details>", "", f"<sub>{t['footer']} · {repo}</sub>", ""]
    return "\n".join(out)


def build_all(repo, collection, analysis, agent_map, hold_back, langs=("tr",), today=None) -> str:
    return "\n---\n\n".join(build(repo, collection, analysis, agent_map, hold_back, lang, today) for lang in langs)
