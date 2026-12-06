// SPDX-License-Identifier: Apache-2.0
// Kefil calculator page. Runs entirely in the browser; makes no network calls
// (the page's Content-Security-Policy forbids them).
(function () {
  "use strict";
  var K = window.Kefil;
  var X = window.KefilExplain;
  var I = window.KefilIntake;

  // Synthetic demo, identical to examples/demo/demo.json (checked by tests/test_demo.py).
  var DEMO = /*DEMO-START*/{"_note":"SYNTHETIC example data. Invented for demonstration; it describes no real organization, agent or pull request.","organization":"A three-person design studio (synthetic)","window":"90 days","agents":[{"id":"docs-helper","name":{"en":"Experienced agent","tr":"Deneyimli ajan"},"desc":{"en":"Long record, few mistakes","tr":"Uzun geçmiş, az hata"},"closed":180,"caught":12,"escaped":1},{"id":"shop-assistant","name":{"en":"Struggling agent","tr":"Zorlanan ajan"},"desc":{"en":"Often sent back in review","tr":"İncelemede sık geri dönüyor"},"closed":75,"caught":22,"escaped":3},{"id":"new-helper","name":{"en":"New agent","tr":"Yeni ajan"},"desc":{"en":"Only a few weeks of history","tr":"Yalnız birkaç haftalık geçmiş"},"closed":18,"caught":2,"escaped":0}],"pull_requests":[{"n":1,"agent":"docs-helper","title":"Fix image upload size check","files":["src/gallery/upload.py","tests/test_upload.py"],"lines":64,"cvss":[]},{"n":2,"agent":"docs-helper","title":"Update the contributing guide","files":["CONTRIBUTING.md","docs/setup.md"],"lines":40,"cvss":[]},{"n":3,"agent":"shop-assistant","title":"Change how discounts are applied at checkout","files":["src/checkout/cart.py","billing/invoice.py"],"lines":260,"cvss":[]},{"n":4,"agent":"shop-assistant","title":"Add a CSV export to the orders page","files":["src/orders/export.py","tests/test_export.py","src/orders/views.py"],"lines":150,"cvss":[]},{"n":5,"agent":"new-helper","title":"Speed up the deploy workflow","files":[".github/workflows/deploy.yml"],"lines":9,"cvss":[]},{"n":6,"agent":"new-helper","title":"Add a date-picker package","files":["package.json","package-lock.json","src/forms/date.js"],"lines":420,"cvss":[9.8]},{"n":7,"agent":"new-helper","title":"Fix a typo on the about page","files":["site/about.html"],"lines":2,"cvss":[]}]}/*DEMO-END*/;

  var T = {
    tr: {
      title: "Kefil hesaplayıcı",
      subtitle: "Yapay zekâ ajanınıza ne kadar güvenebilirsiniz?",
      lead: "Kefil, yapay zekâ ajanınızın geçmişine bakar ve açtığı her değişikliğin ne kadar dikkatle incelenmesi gerektiğini söyler.",
      advanced: "Gelişmiş: ajanın bir değişikliğini değerlendirin",
      step1: "Kullandığınız yapay zekâ araçlarıyla ilgili iki soruyu cevaplayın.",
      step2: "Bir örnek ajan seçin ya da kendi ajanınızın bir dönemdeki iş sayılarını girin.",
      step3: "Kararı ve nedenlerini okuyun.",
      status: "Erken aşama, ücretsiz ve açık kaynak. Ekibinizle birlikte denemek isterseniz yazın.",
      cta_title: "Kefil'i kendi ajanlarınızda mı istiyorsunuz?",
      cta_hint: "Ücretsiz ve kurulum yok. Ajanlarınızın listesini ve her biri için bir dönemdeki iş sayılarını (sonuçlanan, etkisinden önce yakalanan, etkisinden sonra kaçan) ya da reponuzun adresini gönderin; ajan haritanızı ve bir sayfalık raporu size dönelim. Kod ya da içerik paylaşmanız gerekmez.",
      cta_linkedin: "LinkedIn'den yazın",
      cta_issue: "GitHub'da pilot formu",
      cta_repo: "Projeyi takip edin",
      privacy: "Bu sayfa hiçbir veri göndermez. Hesap tamamen tarayıcınızda yapılır; sayfanın güvenlik politikası dış bağlantıyı kapatır.",
      examples: "Örnekle başlayın",
      examples_hint: "Uydurma verilerle üç örnek ajan. Birini seçin, sayılar kendiliğinden dolsun.",
      history: "Ajanın geçmişi",
      history_hint: "Ajanın belirli bir dönemdeki işleri. Öneri: son 90 gün, en yeni 7 gün hariç; sonradan çıkan sorunların görünmesi için en yeni işlerin biraz beklemesi gerekir.",
      closed: "Sonuçlanan iş",
      closed_help: "Dönem içinde sonuçlanan işlerin tamamı: birleşen ve birleşmeden kapatılan PR'lar, ya da onaylanan ve reddedilen taslaklar",
      caught: "Etkisinden önce yakalanan",
      caught_help: "Sonuçlananlardan hiç etkisini göstermeyenler: birleşmeden kapatılan PR'lar ya da reddedilen taslaklar. Geri gönderilip sonra birleşen iş birleşen sayılır.",
      escaped: "Etkisinden sonra kaçan",
      escaped_help: "Birleşen işlerden, etkisini gösterdikten sonra düzeltme ya da geri alma gerektirenler",
      howto: "Bu sayıları nasıl bulurum?",
      howto_body:
        "<p>GitHub'da reponuzun <b>Pull requests</b> sayfasındaki arama kutusunu kullanın. <code>AJAN</code> yerine ajanın kullanıcı adını yazın (bot hesaplarında <code>app/AD</code>). Örnekteki tarihler 90 günlük bir dönemdir ve en yeni 7 günü dışarıda bırakır; kendi döneminize göre değiştirin.</p>" +
        "<p><b>Sonuçlanan:</b> <code>is:pr is:closed author:AJAN closed:2026-08-31..2026-11-29</code></p>" +
        "<p><b>Etkisinden önce yakalanan:</b> <code>is:pr is:unmerged is:closed author:AJAN closed:2026-08-31..2026-11-29</code></p>" +
        "<p><b>Etkisinden sonra kaçan:</b> bu dönemde birleşen PR'lardan hangilerinin sonradan bir düzeltme ya da geri alma PR'ı gerektirdiğini sayın. Kesin bilmiyorsanız bildiğiniz kadarını yazın; Kefil temkinli bir üst sınır kullanır.</p>",
      change: "Bir değişiklik",
      optional: "isteğe bağlı",
      change_hint: "Ajanın açtığı bir PR'ı değerlendirmek için.",
      files: "Değişen dosyalar",
      files_help: "Her satıra bir dosya yolu, örneğin src/app.py",
      lines: "Değişen satır sayısı",
      lines_help: "Eklenen ve silinen satırların toplamı",
      cvss: "Yeni bağımlılığın CVSS puanı",
      cvss_help: "Yeni bir paket eklendiyse ve bilinen bir açığı varsa; yoksa boş bırakın",
      channel_result: "Ajanın durumu",
      rated: "Dereceli",
      not_rated: "Derecesiz (NR)",
      to_go: "Derece için {n} sonuçlanan iş daha gerekiyor.",
      stat_defect: "her 100 sonuçlanan işten etkisinden önce yakalanan",
      stat_escape: "her 100 birleşen işten etkisinden sonra kaçan",
      stat_fail_up: "her 100 sonuçlanan işten en kötü durumda sorunlu çıkan (%95 üst sınır)",
      none: "yok",
      copy: "PR yorumu olarak kopyala",
      copied: "Kopyalandı",
      err_counts: "Sayılar tam sayı olmalı; yakalanan sonuçlanandan, kaçan da birleşenden (sonuçlanan eksi yakalanan) büyük olamaz.",
      err_cvss: "CVSS puanı 0 ile 10 arasında olmalı.",
      err_lines: "Değişiklik için dosya listesiyle birlikte satır sayısını da girin.",
      about: "Kefil, küçük ekiplerin yazma yetkisi verdiği yapay zekâ ajanlarını kredi riski yöntemiyle derecelendiren açık kaynak bir araçtır. Kefil karar vermez; kararı siz verirsiniz. Örnekler sentetiktir, gerçek bir kuruluşu anlatmaz.",
      repo: "Kaynak kod",
      guide: "Ne yapmalı rehberi",
      method: "Yöntem",
      guide_href: "https://github.com/reichani/kefil/blob/main/docs/GUIDE.tr.md"
    },
    en: {
      title: "Kefil calculator",
      subtitle: "How far can you trust your AI agent?",
      lead: "Kefil looks at your AI agent's track record and tells you how carefully each change it opens should be reviewed.",
      advanced: "Advanced: assess one change by the agent",
      step1: "Answer two questions about the AI tools you use.",
      step2: "Pick an example agent, or enter your own agent's counts for a period.",
      step3: "Read the decision and why.",
      status: "Early stage, free and open source. Want to try it with your team? Get in touch.",
      cta_title: "Want Kefil on your own agents?",
      cta_hint: "Free, nothing to install. Send a list of your agents with each one's counts for a period (closed, caught before taking effect, escaped after taking effect), or your repository address, and get your agent map and a one-page report back. No code or content needed.",
      cta_linkedin: "Message on LinkedIn",
      cta_issue: "Pilot form on GitHub",
      cta_repo: "Follow the project",
      privacy: "This page sends no data anywhere. Everything is computed in your browser; the page's security policy blocks outside connections.",
      examples: "Start with an example",
      examples_hint: "Three example agents with made-up data. Pick one and the numbers fill in by themselves.",
      history: "The agent's history",
      history_hint: "The agent's work over a period. Suggested: the last 90 days, leaving out the most recent 7, so that problems found later have time to show.",
      closed: "Closed units of work",
      closed_help: "Every unit of work that reached an outcome in the period: merged and closed-without-merging pull requests, or approved and rejected drafts",
      caught: "Caught before taking effect",
      caught_help: "Of those, the ones that never took effect: pull requests closed without merging, or rejected drafts. Work sent back and merged later counts as merged.",
      escaped: "Escaped after taking effect",
      escaped_help: "Of the merged units, the ones that needed a fix or a revert after taking effect",
      howto: "How do I find these numbers?",
      howto_body:
        "<p>Use the search box on your repository's <b>Pull requests</b> page. Replace <code>AGENT</code> with the agent's user name (for a bot account, <code>app/NAME</code>). The dates in the example are a 90-day period that leaves out the most recent 7 days; change them to your own period.</p>" +
        "<p><b>Closed:</b> <code>is:pr is:closed author:AGENT closed:2026-08-31..2026-11-29</code></p>" +
        "<p><b>Caught before taking effect:</b> <code>is:pr is:unmerged is:closed author:AGENT closed:2026-08-31..2026-11-29</code></p>" +
        "<p><b>Escaped after taking effect:</b> of the pull requests merged in this period, count those that later needed a fix or revert pull request. If you are not sure, enter what you know; Kefil uses a cautious upper bound.</p>",
      change: "A change",
      optional: "optional",
      change_hint: "To assess one pull request the agent opened.",
      files: "Changed files",
      files_help: "One file path per line, for example src/app.py",
      lines: "Lines changed",
      lines_help: "Lines added plus lines removed",
      cvss: "CVSS score of a new dependency",
      cvss_help: "Only if a new package was added and has a known vulnerability; otherwise leave empty",
      channel_result: "The agent's standing",
      rated: "Rated",
      not_rated: "Not rated (NR)",
      to_go: "{n} more closed units of work needed for a rating.",
      stat_defect: "in every 100 closed units caught before taking effect",
      stat_escape: "in every 100 merged units escaped after taking effect",
      stat_fail_up: "in every 100 closed units turn out defective at worst (95% upper bound)",
      none: "none",
      copy: "Copy as a pull-request comment",
      copied: "Copied",
      err_counts: "Counts must be whole numbers; caught cannot exceed closed, and escaped cannot exceed merged (closed minus caught).",
      err_cvss: "The CVSS score must be between 0 and 10.",
      err_lines: "For a change, enter the number of lines changed together with the file list.",
      about: "Kefil is an open-source tool that rates the AI agents small teams give write access to, using credit-risk methods. Kefil does not decide; you do. The examples are synthetic and describe no real organization.",
      repo: "Source code",
      guide: "What-to-do guide",
      method: "Method",
      guide_href: "https://github.com/reichani/kefil/blob/main/docs/GUIDE.md"
    }
  };

  var TONE = {
    LIGHT_REVIEW: "tone-ok", STANDARD_REVIEW: "tone-info", STRICT_HUMAN_GATE: "tone-warn",
    HUMAN_REVIEW_REQUIRED: "tone-warn", BLOCK: "tone-bad"
  };

  var lang = (navigator.language || "en").toLowerCase().indexOf("tr") === 0 ? "tr" : "en";
  var lastMarkdown = "";
  var $ = function (id) { return document.getElementById(id); };

  function el(tag, attrs, children) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    (children || []).forEach(function (c) { e.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return e;
  }

  function perHundred(x) {
    var n = Math.floor(x * 100 + 0.5);
    return n >= 1 ? String(n) : "<1";
  }

  function applyLanguage() {
    var t = T[lang];
    document.documentElement.lang = lang;
    document.title = t.title;
    document.querySelectorAll("[data-i18n]").forEach(function (n) { n.textContent = t[n.getAttribute("data-i18n")]; });
    // Static strings defined above only; no user input is ever inserted as HTML.
    document.querySelectorAll("[data-i18n-html]").forEach(function (n) { n.innerHTML = t[n.getAttribute("data-i18n-html")]; });
    document.querySelectorAll(".lang button").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-lang") === lang));
    });
    $("guide-link").href = t.guide_href;
    renderIntake();
    renderPresets();
    update();
  }

  function renderPresets() {
    var box = $("presets");
    box.textContent = "";
    DEMO.agents.forEach(function (a) {
      var b = el("button", { type: "button" }, [el("strong", {}, [a.name[lang]]), el("span", {}, [a.desc[lang]])]);
      b.addEventListener("click", function () { loadPreset(a.id); });
      box.appendChild(b);
    });
  }

  function loadPreset(id) {
    var a = DEMO.agents.filter(function (x) { return x.id === id; })[0];
    var pr = DEMO.pull_requests.filter(function (p) { return p.agent === id; })[0];
    $("closed").value = a.closed; $("caught").value = a.caught; $("escaped").value = a.escaped;
    $("files").value = pr.files.join("\n"); $("lines").value = pr.lines;
    $("cvss").value = pr.cvss.length ? Math.max.apply(null, pr.cvss) : "";
    $("advanced").open = true;
    update();
    // On a phone the result is far below the form: bring it into view.
    var target = $("pr-result").hidden ? $("channel-result") : $("pr-result");
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    target.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  }

  function intValue(id) {
    var v = $(id).value.trim();
    if (v === "") return null;
    var n = Number(v);
    return Number.isInteger(n) ? n : NaN;
  }

  function showError(msg) {
    $("error").textContent = msg;
    $("error").hidden = !msg;
  }

  function stat(num, label) {
    return el("div", { "class": "stat" }, [el("div", { "class": "num" }, [num]), el("div", { "class": "lbl" }, [label])]);
  }

  function update() {
    var t = T[lang];
    var c = intValue("closed"), k = intValue("caught"), e = intValue("escaped");
    $("channel-result").hidden = true;
    $("pr-result").hidden = true;
    showError("");
    if (c === null || k === null || e === null) return;
    var history;
    try {
      history = K.channelHistory(c, k, e);
    } catch (err) {
      showError(t.err_counts);
      return;
    }

    var ch = K.rateChannel(history);
    var body = $("channel-body");
    body.textContent = "";
    body.appendChild(el("span", { "class": "badge " + (ch.rated ? "tone-ok" : "tone-warn") }, [ch.rated ? t.rated : t.not_rated]));
    if (!ch.rated) body.appendChild(el("p", {}, [t.to_go.replace("{n}", String(K.MIN_RATED - history.closed))]));
    body.appendChild(el("div", { "class": "stats" }, [
      stat(perHundred(ch.pd_defect.mean), t.stat_defect),
      stat(ch.pd_escape ? perHundred(ch.pd_escape.mean) : t.none, t.stat_escape),
      stat(perHundred(ch.pd_fail.upper95), t.stat_fail_up)
    ]));
    $("channel-result").hidden = false;

    var files = $("files").value.split("\n").map(function (s) { return s.trim(); }).filter(Boolean);
    if (!files.length) return;
    var lines = intValue("lines");
    if (lines === null || isNaN(lines) || lines < 0) { showError(t.err_lines); return; }
    var cvssRaw = $("cvss").value.trim();
    var cvssNum = Number(cvssRaw);
    if (cvssRaw !== "" && (isNaN(cvssNum) || cvssNum < 0 || cvssNum > 10)) { showError(t.err_cvss); return; }
    // One decimal, as CVSS scores are published; keeps the browser and Python text identical.
    var cvss = cvssRaw === "" ? [] : [Math.round(cvssNum * 10) / 10];

    var change = { files: files, lines_changed: lines, new_dependency_cvss: cvss };
    var x = X.explain(history, change, lang);
    lastMarkdown = X.renderMarkdown(X.explain(history, change, "tr")) + "\n---\n\n" + X.renderMarkdown(X.explain(history, change, "en"));

    var box = $("decision");
    box.textContent = "";
    box.appendChild(el("span", { "class": "badge " + TONE[x.decision] }, [x.decision === "BLOCK" ? "\u2014" : x.rating]));
    box.appendChild(el("h3", {}, [x.title]));
    box.appendChild(el("p", { "class": "action" }, [x.action]));
    box.appendChild(el("p", {}, [X.MESSAGES[lang].why + ":"]));
    box.appendChild(el("ol", {}, x.reasons.map(function (r) { return el("li", {}, [r]); })));
    var table = el("table", {}, x.details.map(function (row) {
      return el("tr", {}, [el("td", {}, [row[0]]), el("td", {}, [row[1]])]);
    }));
    box.appendChild(el("details", {}, [el("summary", {}, [X.MESSAGES[lang].details]), table]));
    box.appendChild(el("p", {}, [
      X.MESSAGES[lang].footer + " ",
      el("a", { href: x.guide_url, rel: "noopener" }, [X.MESSAGES[lang].guide])
    ]));
    $("copied").hidden = true;
    $("pr-result").hidden = false;
  }


  // Agent intake: questions before the calculator, and scan checklists.
  // Answers stay in these variables; nothing is stored or sent.
  var intake = { tools: [], count: null, scan: null, areas: I.DEFAULT_AREAS.slice() };

  function choice(type, name, value, label, checked, onChange) {
    var input = el("input", { type: type, name: name, value: value });
    input.checked = checked;
    input.addEventListener("change", onChange);
    return el("label", { "class": "choice" }, [input, el("span", {}, [label])]);
  }

  function renderIntake() {
    var t = I.TEXT[lang];
    $("intake-title").textContent = t.title;
    $("intake-hint").textContent = t.hint;
    $("q1").textContent = t.q1;
    $("q2").textContent = t.q2;
    $("q4").textContent = t.q4;
    $("q5").textContent = t.q5;
    $("scan-yes").textContent = t.yes;
    $("scan-no").textContent = t.no;
    $("print-checklist").textContent = t.print;

    var q1 = $("q1-choices"); q1.textContent = "";
    I.TOOLS.forEach(function (id) {
      q1.appendChild(choice("checkbox", "tools", id, t.tools[id], intake.tools.indexOf(id) >= 0, function (ev) {
        if (ev.target.checked) intake.tools.push(id);
        else intake.tools = intake.tools.filter(function (x) { return x !== id; });
        updateIntake();
      }));
    });
    var q2 = $("q2-choices"); q2.textContent = "";
    I.COUNTS.forEach(function (id) {
      q2.appendChild(choice("radio", "count", id, t.counts[id], intake.count === id, function () {
        intake.count = id; intake.scan = null; updateIntake();
      }));
    });
    var q5 = $("q5-choices"); q5.textContent = "";
    I.AREAS.forEach(function (id) {
      q5.appendChild(choice("checkbox", "areas", id, t.areas[id].name, intake.areas.indexOf(id) >= 0, function (ev) {
        if (ev.target.checked) intake.areas.push(id);
        else intake.areas = intake.areas.filter(function (x) { return x !== id; });
        updateIntake();
      }));
    });
    updateIntake();
  }

  function updateIntake() {
    var t = I.TEXT[lang];
    var step = I.nextStep(intake);
    $("q4-block").hidden = !step.askScan;
    $("scan-yes").setAttribute("aria-pressed", String(intake.scan === true));
    $("scan-no").setAttribute("aria-pressed", String(intake.scan === false));
    $("q5-block").hidden = step.outcome !== "scan";
    $("intake-outcome").hidden = !step.outcome;
    $("intake-outcome").textContent = step.outcome ? t.outcome[step.outcome] : "";
    var box = $("checklists"); box.textContent = "";
    var showLists = step.outcome === "scan";
    if (showLists) {
      I.AREAS.forEach(function (id) {
        if (intake.areas.indexOf(id) < 0) return;
        var a = t.areas[id];
        box.appendChild(el("div", { "class": "checklist" }, [
          el("h3", {}, [a.name]),
          el("p", { "class": "hint" }, [a.why]),
          el("ol", {}, a.steps.map(function (s) { return el("li", {}, [s]); }))
        ]));
      });
    }
    $("print-checklist").hidden = !showLists || !intake.areas.length;
  }

  $("scan-yes").addEventListener("click", function () { intake.scan = true; updateIntake(); });
  $("scan-no").addEventListener("click", function () {
    intake.scan = false; updateIntake();
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    $("presets").scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "center" });
  });
  $("print-checklist").addEventListener("click", function () { window.print(); });

  document.querySelectorAll(".lang button").forEach(function (b) {
    b.addEventListener("click", function () { lang = b.getAttribute("data-lang"); applyLanguage(); });
  });
  ["closed", "caught", "escaped", "files", "lines", "cvss"].forEach(function (id) {
    $(id).addEventListener("input", update);
  });
  $("form").addEventListener("submit", function (ev) { ev.preventDefault(); });
  $("copy").addEventListener("click", function () {
    if (!navigator.clipboard) return;
    navigator.clipboard.writeText(lastMarkdown).then(function () { $("copied").hidden = false; });
  });

  applyLanguage();
})();
