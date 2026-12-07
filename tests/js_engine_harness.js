// SPDX-License-Identifier: Apache-2.0
// Reads {"channels": [[closed, caught, escaped], ...], "changes": [[label, files, lines, cvss], ...],
//        "quality": [{label, history, fields, change: [files, lines, cvss]}, ...]}
// on stdin and prints the browser engine's constants and outputs as JSON, in
// the same shape as scripts/make_golden.py. Used by tests/test_js_engine.py.
"use strict";
const path = require("path");
const K = require(path.join(__dirname, "..", "docs", "kefil-engine.js"));

let input = "";
process.stdin.on("data", (d) => { input += d; });
process.stdin.on("end", () => {
  const spec = JSON.parse(input);
  const est = (e) => (e === null ? null : { events: e.events, trials: e.trials, mean: e.mean, upper95: e.upper95 });
  const channels = spec.channels.map(([c, k, e]) => {
    const r = K.rateChannel(K.channelHistory(c, k, e));
    return { history: [c, k, e], rated: r.rated, pd_defect: est(r.pd_defect), pd_escape: est(r.pd_escape), pd_fail: est(r.pd_fail) };
  });
  const prs = [];
  spec.channels.forEach(([c, k, e]) => {
    spec.changes.forEach(([label, files, lines, cvss]) => {
      const r = K.evaluatePr(K.channelHistory(c, k, e), { files, lines_changed: lines, new_dependency_cvss: cvss });
      prs.push({
        history: [c, k, e], change: label, decision: r.decision, rating: r.rating,
        pd_fail_upper95: r.pd_fail_upper95, ead: r.ead, lgd: r.lgd, path_class: r.path_class,
        expected_loss: r.expected_loss, reasons: r.reasons,
      });
    });
  });
  const constants = {
    JEFFREYS_A: K.JEFFREYS_A, JEFFREYS_B: K.JEFFREYS_B, UPPER_QUANTILE: K.UPPER_QUANTILE, MIN_RATED: K.MIN_RATED,
    SIZE_REF_LINES: K.SIZE_REF_LINES, FILES_REF: K.FILES_REF, NO_TEST_PENALTY: K.NO_TEST_PENALTY,
    CRITICAL_CVSS: K.CRITICAL_CVSS,
    MIN_WINDOW_DAYS: K.MIN_WINDOW_DAYS, MIN_ATTRIBUTION_PCT: K.MIN_ATTRIBUTION_PCT,
    MIN_CAUSE_LINKED_PCT: K.MIN_CAUSE_LINKED_PCT,
    RATING_BANDS: K.RATING_BANDS.map(([u, r]) => [u === Infinity ? null : u, r]),
    DECISION_BY_RATING: K.DECISION_BY_RATING,
    DEFAULT_PATH_CLASSES: K.DEFAULT_PATH_CLASSES,
    BLOCKING_CLASSES: [...K.BLOCKING_CLASSES].sort(),
    TEST_PATTERNS: K.TEST_PATTERNS, DOC_PATTERNS: K.DOC_PATTERNS,
  };
  const quality = (spec.quality || []).map(({ label, history: [c, k, e], fields, change }) => {
    const h = K.channelHistory(c, k, e);
    const ch = K.rateChannel(h, fields);
    const r = K.evaluatePr(h, { files: change[0], lines_changed: change[1], new_dependency_cvss: change[2] }, undefined, fields);
    return {
      case: label, history: [c, k, e], quality: fields, rated: ch.rated, gaps: ch.gaps,
      decision: r.decision, rating: r.rating, expected_loss: r.expected_loss, reasons: r.reasons,
    };
  });
  process.stdout.write(JSON.stringify({ constants, channels, pull_requests: prs, quality }));
});
