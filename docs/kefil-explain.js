// SPDX-License-Identifier: Apache-2.0
// Plain-language explanation of a Kefil result (browser and Node build).
//
// Browser copy of src/plain_language.py. tests/test_plain_language.py runs both
// on the golden grid in English and Turkish and fails if any text differs.
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory(require("./kefil-engine.js"));
  } else {
    root.KefilExplain = factory(root.Kefil);
  }
})(typeof self !== "undefined" ? self : this, function (K) {
  "use strict";

  var GUIDE_URL = {
    en: "https://github.com/reichani/kefil/blob/main/docs/GUIDE.md",
    tr: "https://github.com/reichani/kefil/blob/main/docs/GUIDE.tr.md"
  };
  var GUIDE_ANCHOR = {
    LIGHT_REVIEW: "light-review", STANDARD_REVIEW: "standard-review",
    STRICT_HUMAN_GATE: "strict-human-gate", HUMAN_REVIEW_REQUIRED: "not-rated-nr", BLOCK: "block"
  };
  var LARGE_EAD = 0.6;
  var MAX_REASONS = 3;

  var MESSAGES = {
    en: {
      "title.LIGHT_REVIEW": "A light review is enough",
      "action.LIGHT_REVIEW": "Skim the change; if the tests pass, you can merge it.",
      "title.STANDARD_REVIEW": "Standard review",
      "action.STANDARD_REVIEW": "Someone should read the change line by line before merging.",
      "title.STRICT_HUMAN_GATE": "Strict human gate",
      "action.STRICT_HUMAN_GATE": "Someone who knows this area should read the change and approve it explicitly. If it is large, ask the agent to split it.",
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
      "reason.history": "About {mean} in every 100 of this agent's pull requests are sent back in review or need a fix later; {up} at worst.",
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
      "guide": "What to do next"
    },
    tr: {
      "title.LIGHT_REVIEW": "Hafif inceleme yeterli",
      "action.LIGHT_REVIEW": "Değişikliğe göz atın; testler geçiyorsa birleştirebilirsiniz.",
      "title.STANDARD_REVIEW": "Standart inceleme",
      "action.STANDARD_REVIEW": "Birleştirmeden önce bir kişi değişikliği satır satır okumalı.",
      "title.STRICT_HUMAN_GATE": "Sıkı insan kapısı",
      "action.STRICT_HUMAN_GATE": "Bu alanı bilen bir kişi değişikliği okumalı ve açıkça onaylamalı. Değişiklik büyükse ajandan küçük parçalara bölmesini isteyin.",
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
      "reason.history": "Bu ajanın her 100 PR'ından yaklaşık {mean} tanesi incelemede geri dönüyor ya da sonradan düzeltme istiyor; en kötü durumda {up} tanesi.",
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
      "guide": "Şimdi ne yapmalıyım"
    }
  };

  function format(template, values) {
    return template.replace(/\{(\w+)\}/g, function (_, k) { return String(values[k]); });
  }
  function roundHalfUp(x, digits) { var f = Math.pow(10, digits); return Math.floor(x * f + 0.5) / f; }
  function fixed(x, digits) { return roundHalfUp(x, digits).toFixed(digits); }
  function perHundred(x, lang) {
    var n = Math.floor(x * 100 + 0.5);
    return n >= 1 ? String(n) : MESSAGES[lang].fewer_than_one;
  }

  function gapText(m, gap, quality) {
    var q = K.dataQuality(quality);
    if (gap === "window") return format(m["reason.gap.window"], { days: q.window_days, min: K.MIN_WINDOW_DAYS });
    if (gap === "attribution") {
      return format(m["reason.gap.attribution"], { part: q.units_attributed, total: q.units_total, pct: K.MIN_ATTRIBUTION_PCT });
    }
    return format(m["reason.gap.causes"], { part: q.fixes_linked, total: q.fixes_total, pct: K.MIN_CAUSE_LINKED_PCT });
  }

  function explain(history, change, lang, quality) {
    lang = lang || "en";
    if (!MESSAGES[lang]) throw new Error("unsupported language: " + lang);
    var m = MESSAGES[lang];
    var r = K.evaluatePr(history, change, undefined, quality);
    var channel = K.rateChannel(history, quality);
    var cls = K.pathClass(change.files)[0];
    var cvss = change.new_dependency_cvss || [];
    var critical = cvss.filter(function (c) { return c >= K.CRITICAL_CVSS; });

    var candidates = [];
    if (critical.length) candidates.push(format(m["reason.cvss"], { cvss: fixed(Math.max.apply(null, critical), 1) }));
    if (cls === "R4") candidates.push(m["reason.r4"]);
    if (history.closed < K.MIN_RATED) candidates.push(format(m["reason.nr"], { closed: history.closed, min: K.MIN_RATED }));
    channel.gaps.forEach(function (g) { candidates.push(gapText(m, g, quality)); });
    if (cls === "R3") candidates.push(m["reason.r3"]);
    if (K.testsMissing(change.files)) candidates.push(m["reason.notests"]);
    if (channel.rated) {
      candidates.push(format(m["reason.history"], {
        mean: perHundred(channel.pd_fail.mean, lang), up: perHundred(channel.pd_fail.upper95, lang)
      }));
    }
    var nFiles = change.files.length;
    candidates.push(format(m["reason.size"], {
      lines: Math.max(change.lines_changed, 0), files: nFiles,
      file_word: nFiles === 1 ? m.file_one : m.file_many,
      large: r.ead >= LARGE_EAD ? m.large : ""
    }));

    // A channel with enough history but missing information gets its own title.
    var key = r.decision === "HUMAN_REVIEW_REQUIRED" && history.closed >= K.MIN_RATED ? "NR_DATA" : r.decision;
    return {
      lang: lang,
      decision: r.decision,
      rating: r.rating,
      title: m["title." + key],
      action: m["action." + key],
      reasons: candidates.slice(0, MAX_REASONS),
      details: [
        [m.rating, r.rating],
        [m.el, r.expected_loss === null ? "-" : fixed(r.expected_loss, 3)],
        [m.pd, fixed(r.pd_fail_upper95, 3)],
        [m.ead, fixed(r.ead, 3)],
        [m.lgd, fixed(r.lgd, 2)],
        [m.path, r.path_class]
      ],
      guide_url: GUIDE_URL[lang] + "#" + GUIDE_ANCHOR[r.decision]
    };
  }

  function renderMarkdown(e) {
    var m = MESSAGES[e.lang];
    var lines = ["### Kefil: " + e.title, "", e.action, "", m.why + ":", ""];
    e.reasons.forEach(function (reason, i) { lines.push((i + 1) + ". " + reason); });
    lines.push("", "<details><summary>" + m.details + "</summary>", "", "| | |", "|---|---|");
    e.details.forEach(function (row) { lines.push("| " + row[0] + " | " + row[1] + " |"); });
    lines.push("", "</details>", "", "<sub>" + m.footer + " [" + m.guide + "](" + e.guide_url + ")</sub>", "");
    return lines.join("\n");
  }

  return { MESSAGES: MESSAGES, explain: explain, renderMarkdown: renderMarkdown };
});
