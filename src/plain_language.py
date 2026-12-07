# SPDX-License-Identifier: Apache-2.0
"""Plain-language explanation of a Kefil result, in English and Turkish.

The risk engine returns codes (LIGHT_REVIEW, AA, R3). People need a sentence:
what to do now, and why. This module turns an engine result into

  - a decision title and one action sentence,
  - at most three reasons, most important first,
  - a technical details table for those who want it,
  - a link to the guide that says what to do next,

and renders it as the Markdown comment Kefil posts on a pull request.

docs/kefil-explain.js is the browser copy used by the calculator;
tests/test_plain_language.py fails if the two produce different text.
Standard library only.
"""
from __future__ import annotations

import math

from risk_engine import (CRITICAL_CVSS, DOC_PATTERNS, MIN_ATTRIBUTION_PCT, MIN_CAUSE_LINKED_PCT, MIN_RATED,
                         MIN_WINDOW_DAYS, TEST_PATTERNS, ChannelHistory, DataQuality, PullRequestChange, _match,
                         evaluate_pr, path_class, rate_channel)

GUIDE_URL = {
    "en": "https://github.com/reichani/kefil/blob/main/docs/GUIDE.md",
    "tr": "https://github.com/reichani/kefil/blob/main/docs/GUIDE.tr.md",
}
GUIDE_ANCHOR = {
    "LIGHT_REVIEW": "light-review", "STANDARD_REVIEW": "standard-review",
    "STRICT_HUMAN_GATE": "strict-human-gate", "HUMAN_REVIEW_REQUIRED": "not-rated-nr", "BLOCK": "block",
}
LARGE_EAD = 0.6
MAX_REASONS = 3

MESSAGES = {
    "en": {
        "title.LIGHT_REVIEW": "A light review is enough",
        "action.LIGHT_REVIEW": "Skim the change; if the tests pass, you can merge it.",
        "title.STANDARD_REVIEW": "Standard review",
        "action.STANDARD_REVIEW": "Someone should read the change line by line before merging.",
        "title.STRICT_HUMAN_GATE": "Strict human gate",
        "action.STRICT_HUMAN_GATE": ("Someone who knows this area should read the change and approve it explicitly. "
                                     "If it is large, ask the agent to split it."),
        "title.HUMAN_REVIEW_REQUIRED": "This agent cannot be rated yet",
        "action.HUMAN_REVIEW_REQUIRED": "Its history is too short for a rating. Someone should read every change.",
        "title.BLOCK": "Stop",
        "action.BLOCK": "An agent should not make this change. A person should make it, or take explicit ownership of it.",
        "reason.cvss": "A new dependency has a critical vulnerability (CVSS {cvss}).",
        "reason.r4": "It touches automation, repository control or secrets.",
        "reason.nr": "This agent has {closed} closed pull requests in the period; a rating needs at least {min}.",
        "title.NR_DATA": "Not enough information to rate this agent",
        "action.NR_DATA": "Kefil is missing information it needs for a reliable rating. Someone should read every change until it is filled in.",
        "reason.gap.window": "The period is {days} days; at least {min} are needed so that problems found later can show.",
        "reason.gap.attribution": "Only {part} of {total} closed pieces of work in the period can be tied to who made them; at least {pct}% are needed. An Agent: or Ajan: line in each agent pull request fixes this.",
        "reason.gap.causes": "Only {part} of {total} fixes say which change they fix; at least {pct}% are needed. A Cause: or Neden: line in each fix pull request fixes this.",
        "reason.r3": "It touches a sensitive area: sign-in, payments, database migrations or infrastructure.",
        "reason.notests": "Code changes, but no test was added or changed.",
        "reason.history": ("About {mean} in every 100 of this agent's pull requests are sent back in review "
                           "or need a fix later; {up} at worst."),
        "reason.size": "The change is {lines} lines in {files} {file_word}{large}.",
        "file_one": "file",
        "file_many": "files",
        "large": " (a large change)",
        "fewer_than_one": "fewer than 1",
        "why": "Why",
        "details": "Technical details",
        "rating": "Rating",
        "el": "Expected loss (EL)",
        "pd": "Probability of failure, 95% upper bound",
        "ead": "Exposure (EAD)",
        "lgd": "Loss given failure (LGD)",
        "path": "Path class",
        "footer": "Kefil does not decide; you do.",
        "guide": "What to do next",
    },
    "tr": {
        "title.LIGHT_REVIEW": "Hafif inceleme yeterli",
        "action.LIGHT_REVIEW": "Değişikliğe göz atın; testler geçiyorsa birleştirebilirsiniz.",
        "title.STANDARD_REVIEW": "Standart inceleme",
        "action.STANDARD_REVIEW": "Birleştirmeden önce bir kişi değişikliği satır satır okumalı.",
        "title.STRICT_HUMAN_GATE": "Sıkı insan kapısı",
        "action.STRICT_HUMAN_GATE": ("Bu alanı bilen bir kişi değişikliği okumalı ve açıkça onaylamalı. "
                                     "Değişiklik büyükse ajandan küçük parçalara bölmesini isteyin."),
        "title.HUMAN_REVIEW_REQUIRED": "Bu ajan henüz derecelendirilemiyor",
        "action.HUMAN_REVIEW_REQUIRED": "Geçmişi bir derece için yeterli değil. Her değişikliği bir kişi okumalı.",
        "title.BLOCK": "Durdurun",
        "action.BLOCK": "Bu değişikliği ajan yapmamalı. Bir kişi kendisi yapmalı ya da değişikliği açıkça üstlenmeli.",
        "reason.cvss": "Yeni bir bağımlılıkta kritik güvenlik açığı var (CVSS {cvss}).",
        "reason.r4": "Otomasyona, repo denetim dosyalarına ya da gizli anahtarlara dokunuyor.",
        "reason.nr": "Bu ajanın bu dönemde {closed} kapanan PR'ı var; derece için en az {min} gerekir.",
        "title.NR_DATA": "Bu ajanı derecelendirmek için bilgi yeterli değil",
        "action.NR_DATA": "Kefil'in güvenilir bir derece için gereken bilgisi eksik. Bilgi tamamlanana kadar her değişikliği bir kişi okumalı.",
        "reason.gap.window": "Dönem {days} gün; sonradan çıkan sorunların görünmesi için en az {min} gün gerekir.",
        "reason.gap.attribution": "Dönemde sonuçlanan {total} işten yalnız {part} tanesinin kimin yaptığı belli; en az %{pct} gerekir. Ajan PR'larına Agent: ya da Ajan: satırı eklemek bunu çözer.",
        "reason.gap.causes": "{total} düzeltmeden yalnız {part} tanesi hangi değişikliği düzelttiğini söylüyor; en az %{pct} gerekir. Düzeltme PR'larına Cause: ya da Neden: satırı eklemek bunu çözer.",
        "reason.r3": "Hassas bir alana dokunuyor: giriş, ödeme, veritabanı geçişi ya da altyapı.",
        "reason.notests": "Kod değişiyor ama test eklenmemiş ya da değişmemiş.",
        "reason.history": ("Bu ajanın her 100 PR'ından yaklaşık {mean} tanesi incelemede geri dönüyor "
                           "ya da sonradan düzeltme istiyor; en kötü durumda {up} tanesi."),
        "reason.size": "Değişiklik {files} {file_word} {lines} satır{large}.",
        "file_one": "dosyada",
        "file_many": "dosyada",
        "large": " (büyük bir değişiklik)",
        "fewer_than_one": "1'den az",
        "why": "Neden",
        "details": "Teknik ayrıntılar",
        "rating": "Derece",
        "el": "Beklenen kayıp (EL)",
        "pd": "Hata olasılığı, %95 üst sınır",
        "ead": "Maruziyet (EAD)",
        "lgd": "Hata hâlinde kayıp (LGD)",
        "path": "Yol sınıfı",
        "footer": "Kefil karar vermez; kararı siz verirsiniz.",
        "guide": "Şimdi ne yapmalıyım",
    },
}


def _round_half_up(x: float, digits: int) -> float:
    f = 10 ** digits
    return math.floor(x * f + 0.5) / f


def _fixed(x: float, digits: int) -> str:
    return f"{_round_half_up(x, digits):.{digits}f}"


def _per_hundred(x: float, lang: str) -> str:
    n = int(math.floor(x * 100 + 0.5))
    return str(n) if n >= 1 else MESSAGES[lang]["fewer_than_one"]


def _tests_missing(files: list[str]) -> bool:
    code = [f for f in files if not _match(f, TEST_PATTERNS) and not _match(f, DOC_PATTERNS)]
    tests = [f for f in files if _match(f, TEST_PATTERNS)]
    return bool(code) and not tests


def _gap_text(m: dict, gap: str, q: DataQuality) -> str:
    if gap == "window":
        return m["reason.gap.window"].format(days=q.window_days, min=MIN_WINDOW_DAYS)
    if gap == "attribution":
        return m["reason.gap.attribution"].format(part=q.units_attributed, total=q.units_total, pct=MIN_ATTRIBUTION_PCT)
    return m["reason.gap.causes"].format(part=q.fixes_linked, total=q.fixes_total, pct=MIN_CAUSE_LINKED_PCT)


def explain(history: ChannelHistory, change: PullRequestChange, lang: str = "en",
            quality: DataQuality | None = None) -> dict:
    """Structured plain-language explanation of evaluate_pr for one change."""
    if lang not in MESSAGES:
        raise ValueError(f"unsupported language: {lang}")
    m = MESSAGES[lang]
    r = evaluate_pr(history, change, quality=quality)
    channel = rate_channel(history, quality)
    cls = path_class(change.files)[0]

    candidates = []
    critical = [c for c in change.new_dependency_cvss if c >= CRITICAL_CVSS]
    if critical:
        candidates.append(m["reason.cvss"].format(cvss=_fixed(max(critical), 1)))
    if cls == "R4":
        candidates.append(m["reason.r4"])
    if history.closed < MIN_RATED:
        candidates.append(m["reason.nr"].format(closed=history.closed, min=MIN_RATED))
    candidates.extend(_gap_text(m, g, quality) for g in channel.gaps)
    if cls == "R3":
        candidates.append(m["reason.r3"])
    if _tests_missing(change.files):
        candidates.append(m["reason.notests"])
    if channel.rated:
        candidates.append(m["reason.history"].format(mean=_per_hundred(channel.pd_fail.mean, lang),
                                                     up=_per_hundred(channel.pd_fail.upper95, lang)))
    n_files = len(change.files)
    candidates.append(m["reason.size"].format(lines=max(change.lines_changed, 0), files=n_files,
                                              file_word=m["file_one"] if n_files == 1 else m["file_many"],
                                              large=m["large"] if r.ead >= LARGE_EAD else ""))

    # A channel with enough history but missing information gets its own title.
    key = "NR_DATA" if r.decision == "HUMAN_REVIEW_REQUIRED" and history.closed >= MIN_RATED else r.decision
    return {
        "lang": lang,
        "decision": r.decision,
        "rating": r.rating,
        "title": m[f"title.{key}"],
        "action": m[f"action.{key}"],
        "reasons": candidates[:MAX_REASONS],
        "details": [
            [m["rating"], r.rating],
            [m["el"], "-" if r.expected_loss is None else _fixed(r.expected_loss, 3)],
            [m["pd"], _fixed(r.pd_fail_upper95, 3)],
            [m["ead"], _fixed(r.ead, 3)],
            [m["lgd"], _fixed(r.lgd, 2)],
            [m["path"], r.path_class],
        ],
        "guide_url": f"{GUIDE_URL[lang]}#{GUIDE_ANCHOR[r.decision]}",
    }


def render_markdown(e: dict) -> str:
    """The pull-request comment, in GitHub Markdown."""
    m = MESSAGES[e["lang"]]
    lines = [f"### Kefil: {e['title']}", "", e["action"], "", f"{m['why']}:", ""]
    lines += [f"{i}. {reason}" for i, reason in enumerate(e["reasons"], 1)]
    lines += ["", f"<details><summary>{m['details']}</summary>", "", "| | |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in e["details"]]
    lines += ["", "</details>", "", f"<sub>{m['footer']} [{m['guide']}]({e['guide_url']})</sub>", ""]
    return "\n".join(lines)


def render_comment(history: ChannelHistory, change: PullRequestChange, langs=("tr", "en"),
                   quality: DataQuality | None = None) -> str:
    """One comment with each requested language, separated by a rule."""
    return "\n---\n\n".join(render_markdown(explain(history, change, lang, quality)) for lang in langs)
