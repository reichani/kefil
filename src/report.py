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
        "todo.h": "3. What needs your decision",
        "todo.none": "Nothing needs your decision this week.",
        "todo.unmapped": "This work could not be tied to any agent: {items}. If it is an agent's work, add it to the map; if it is people's work, list it under `not_agents`. A suggested addition is below.",
