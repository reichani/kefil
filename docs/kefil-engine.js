// SPDX-License-Identifier: Apache-2.0
// Kefil risk engine, browser and Node build.
//
// A line-by-line port of src/risk_engine.py. tests/test_js_engine.py runs both
// on the same 13 x 13 grid as the golden test and fails if any constant or any
// output differs, so this file cannot drift from the Python engine silently.
// No dependencies, no network access.
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.Kefil = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // Constants (documented in docs/RISK-ENGINE.md)
  var JEFFREYS_A = 0.5;
  var JEFFREYS_B = 0.5;
  var UPPER_QUANTILE = 0.95;
  var MIN_RATED = 30;
  var SIZE_REF_LINES = 2000;
  var FILES_REF = 20;
  var NO_TEST_PENALTY = 0.10;
  var CRITICAL_CVSS = 9.0;

  var RATING_BANDS = [
    [0.02, "AAA"], [0.04, "AA"], [0.07, "A"], [0.12, "BBB"],
    [0.20, "BB"], [0.32, "B"], [0.45, "C"], [Infinity, "D"]
  ];

  var DECISION_BY_RATING = {
    AAA: "LIGHT_REVIEW", AA: "LIGHT_REVIEW",
    A: "STANDARD_REVIEW", BBB: "STANDARD_REVIEW",
    BB: "STRICT_HUMAN_GATE", B: "STRICT_HUMAN_GATE",
    C: "STRICT_HUMAN_GATE", D: "STRICT_HUMAN_GATE"
  };

  var DEFAULT_PATH_CLASSES = [
    ["R4", 0.90, [".github/workflows/*", ".github/actions/*", ".github/codeowners", "codeowners",
                  "docs/codeowners", ".github/dependabot.yml", ".github/dependabot.yaml",
                  ".gitlab-ci.yml", ".gitlab/*", ".circleci/*", "jenkinsfile", "*/jenkinsfile",
                  "*.env", ".env.*", "*/.env.*", "*secret*", "*credential*",
                  "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "*/id_rsa*", "id_ed25519*", "*/id_ed25519*",
                  ".npmrc", "*/.npmrc", ".pypirc", "*/.pypirc", ".netrc", "*/.netrc"]],
    ["R3", 0.70, ["auth/*", "*/auth/*", "payments/*", "*/payments/*", "billing/*", "*/billing/*",
                  "migrations/*", "*/migrations/*", "infra/*", "*/infra/*"]],
    ["R2", 0.45, ["src/*", "lib/*", "app/*", "api/*", "*/api/*", "package.json", "requirements*.txt",
                  "pyproject.toml", "go.mod", "Cargo.toml", "*.lock"]],
    ["R1", 0.20, ["*"]]
  ];
  var BLOCKING_CLASSES = ["R4"];

  var TEST_PATTERNS = ["test/*", "tests/*", "*/test/*", "*/tests/*", "*_test.*", "test_*", "*/test_*",
                       "*.test.*", "*.spec.*", "__tests__/*", "*/__tests__/*"];
  var DOC_PATTERNS = ["*.md", "*.mdx", "*.rst", "*.txt", "docs/*", "*/docs/*"];

  // Statistics ---------------------------------------------------------------

  // log Gamma by Lanczos (g = 7, n = 9); relative error about 1e-15.
  var LANCZOS = [0.99999999999980993, 676.5203681218851, -1259.1392167224028,
    771.32342877765313, -176.61502916214059, 12.507343278686905,
    -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7];

  function lgamma(x) {
    if (x < 0.5) {
      return Math.log(Math.PI / Math.abs(Math.sin(Math.PI * x))) - lgamma(1 - x);
    }
    x -= 1;
    var a = LANCZOS[0];
    var t = x + 7.5;
    for (var i = 1; i < 9; i++) a += LANCZOS[i] / (x + i);
    return 0.5 * Math.log(2 * Math.PI) + (x + 0.5) * Math.log(t) - t + Math.log(a);
  }

  function betacf(a, b, x) {
    var tiny = 1e-300, eps = 3e-16;
    var qab = a + b, qap = a + 1, qam = a - 1;
    var c = 1, d = 1 - qab * x / qap;
    d = 1 / (Math.abs(d) > tiny ? d : tiny);
    var h = d;
    for (var m = 1; m < 1000; m++) {
      var m2 = 2 * m;
      var aa = m * (b - m) * x / ((qam + m2) * (a + m2));
      d = 1 + aa * d; d = 1 / (Math.abs(d) > tiny ? d : tiny);
      c = 1 + aa / c; c = Math.abs(c) > tiny ? c : tiny;
      h *= d * c;
      aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2));
      d = 1 + aa * d; d = 1 / (Math.abs(d) > tiny ? d : tiny);
      c = 1 + aa / c; c = Math.abs(c) > tiny ? c : tiny;
      var delta = d * c;
      h *= delta;
      if (Math.abs(delta - 1) < eps) break;
    }
    return h;
  }

  function betaCdf(x, a, b) {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    var front = Math.exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * Math.log(x) + b * Math.log1p(-x));
    if (x < (a + 1) / (a + b + 2)) return front * betacf(a, b, x) / a;
    return 1 - front * betacf(b, a, 1 - x) / b;
  }

  function betaPpf(q, a, b) {
    var lo = 0, hi = 1;
    for (var i = 0; i < 60; i++) {
      var mid = (lo + hi) / 2;
      if (betaCdf(mid, a, b) < q) lo = mid; else hi = mid;
    }
    return (lo + hi) / 2;
  }

  function jeffreys(events, trials) {
    if (trials < 0 || events < 0 || events > trials) throw new Error("need 0 <= events <= trials");
    var a = events + JEFFREYS_A, b = trials - events + JEFFREYS_B;
    return { events: events, trials: trials, mean: a / (a + b), upper95: betaPpf(UPPER_QUANTILE, a, b) };
  }

  // Inputs -------------------------------------------------------------------

  function checkInt(v, name) {
    if (typeof v !== "number" || !isFinite(v) || Math.floor(v) !== v) throw new Error(name + " must be a whole number");
  }

  function channelHistory(closed, caught, escaped) {
    checkInt(closed, "closed"); checkInt(caught, "caught"); checkInt(escaped, "escaped");
    if (Math.min(closed, caught, escaped) < 0) throw new Error("counts must be non-negative");
    if (caught > closed || escaped > closed - caught) throw new Error("caught <= closed and escaped <= merged");
    return { closed: closed, caught: caught, escaped: escaped, merged: closed - caught };
  }

  // Channel layer --------------------------------------------------------------

  function rateChannel(h) {
    return {
      rated: h.closed >= MIN_RATED,
      pd_defect: jeffreys(h.caught, h.closed),
      pd_escape: h.merged > 0 ? jeffreys(h.escaped, h.merged) : null,
      pd_fail: jeffreys(h.caught + h.escaped, h.closed)
    };
  }

  // Pull-request layer ---------------------------------------------------------

  // Python fnmatch semantics for the patterns used here: "*" matches anything
  // (including "/"), "?" one character, everything else literally.
  var patternCache = {};
  function patternRegex(pat) {
    if (!patternCache[pat]) {
      var re = "";
      for (var i = 0; i < pat.length; i++) {
        var ch = pat[i];
        if (ch === "*") re += "[\\s\\S]*";
        else if (ch === "?") re += "[\\s\\S]";
        else re += ch.replace(/[.+^${}()|[\]\\]/g, "\\$&");
      }
      patternCache[pat] = new RegExp("^" + re + "$");
    }
    return patternCache[pat];
  }

  // Same as Python's _normalize: posixpath.normpath on the repository-relative path.
  function normalize(path) {
    var p = path.replace(/\\/g, "/").replace(/^\/+/, "");
    if (!p) return "";
    var out = [];
    p.split("/").forEach(function (seg) {
      if (seg === "" || seg === ".") return;
      if (seg === ".." && out.length && out[out.length - 1] !== "..") out.pop();
      else out.push(seg);
    });
    return out.join("/").toLowerCase();
  }

  function match(path, patterns) {
    var p = normalize(path);
    for (var i = 0; i < patterns.length; i++) {
      if (patternRegex(patterns[i].toLowerCase()).test(p)) return true;
    }
    return false;
  }

  function pathClass(files, classes) {
    classes = classes || DEFAULT_PATH_CLASSES;
    var best = ["R1", 0.20];
    files.forEach(function (f) {
      for (var i = 0; i < classes.length; i++) {
        if (match(f, classes[i][2])) {
          if (classes[i][1] > best[1]) best = [classes[i][0], classes[i][1]];
          break;
        }
      }
    });
    return best;
  }

  function testsMissing(files) {
    var code = files.filter(function (f) { return !match(f, TEST_PATTERNS) && !match(f, DOC_PATTERNS); });
    var tests = files.filter(function (f) { return match(f, TEST_PATTERNS); });
    return code.length > 0 && tests.length === 0;
  }

  function exposure(change) {
    var lines = Math.max(change.lines_changed, 0);
    var size = Math.min(1, Math.log10(1 + lines) / Math.log10(1 + SIZE_REF_LINES));
    var breadth = Math.min(1, change.files.length / FILES_REF);
    var ead = 0.5 * size + 0.5 * breadth;
    if (testsMissing(change.files)) ead += NO_TEST_PENALTY;
    return Math.min(1, ead);
  }

  function ratingFor(el) {
    for (var i = 0; i < RATING_BANDS.length; i++) {
      if (el < RATING_BANDS[i][0]) return RATING_BANDS[i][1];
    }
    return "D";
  }

  function fmt1(x) { return (Math.round(x * 10) / 10).toFixed(1); }

  function evaluatePr(history, change, classes) {
    var channel = rateChannel(history);
    var ead = exposure(change);
    var pc = pathClass(change.files, classes);
    var cls = pc[0], lgd = pc[1];
    var pdUp = channel.pd_fail.upper95;
    var reasons = [];
    var el = channel.rated ? pdUp * ead * lgd : null;
    var rating = el !== null ? ratingFor(el) : "NR";
    var cvss = change.new_dependency_cvss || [];
    var critical = cvss.filter(function (c) { return c >= CRITICAL_CVSS; });
    if (critical.length) {
      reasons.push("new dependency with CVSS " + fmt1(Math.max.apply(null, critical)) + " (>= " + fmt1(CRITICAL_CVSS) + ")");
    }
    if (BLOCKING_CLASSES.indexOf(cls) >= 0) reasons.push("agent change touches " + cls + " paths");
    var out = { pd_fail_upper95: pdUp, ead: ead, lgd: lgd, path_class: cls };
    if (reasons.length) {
      return Object.assign(out, { decision: "BLOCK", rating: rating, expected_loss: el, reasons: reasons });
    }
    if (!channel.rated) {
      reasons.push("channel has " + history.closed + " closed PRs (< " + MIN_RATED + "); not rated");
      return Object.assign(out, { decision: "HUMAN_REVIEW_REQUIRED", rating: "NR", expected_loss: null, reasons: reasons });
    }
    return Object.assign(out, { decision: DECISION_BY_RATING[rating], rating: rating, expected_loss: el, reasons: reasons });
  }

  return {
    JEFFREYS_A: JEFFREYS_A, JEFFREYS_B: JEFFREYS_B, UPPER_QUANTILE: UPPER_QUANTILE, MIN_RATED: MIN_RATED,
    SIZE_REF_LINES: SIZE_REF_LINES, FILES_REF: FILES_REF, NO_TEST_PENALTY: NO_TEST_PENALTY,
    CRITICAL_CVSS: CRITICAL_CVSS, RATING_BANDS: RATING_BANDS, DECISION_BY_RATING: DECISION_BY_RATING,
    DEFAULT_PATH_CLASSES: DEFAULT_PATH_CLASSES, BLOCKING_CLASSES: BLOCKING_CLASSES,
    TEST_PATTERNS: TEST_PATTERNS, DOC_PATTERNS: DOC_PATTERNS,
    jeffreys: jeffreys, channelHistory: channelHistory, rateChannel: rateChannel,
    pathClass: pathClass, testsMissing: testsMissing, exposure: exposure, ratingFor: ratingFor,
    evaluatePr: evaluatePr
  };
});
