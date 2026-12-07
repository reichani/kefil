# SPDX-License-Identifier: Apache-2.0
"""Tests for the plain-language explanation and the pull-request comment.

1. Behaviour: decisions get the right title, at most three reasons, the most
   important reason first, and a working guide anchor.
2. Parity: the browser copy (docs/kefil-explain.js) produces exactly the same
   text as src/plain_language.py on the golden grid, in English and Turkish.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from plain_language import GUIDE_ANCHOR, MESSAGES, explain, render_comment, render_markdown  # noqa: E402
from risk_engine import ChannelHistory, DataQuality, PullRequestChange  # noqa: E402

NODE = shutil.which("node")
REQUIRE = os.environ.get("KEFIL_REQUIRE_NODE") == "1"

GOOD = ChannelHistory(139, 13, 2)
WEAK = ChannelHistory(91, 30, 0)
NEW = ChannelHistory(20, 1, 0)


class TestExplanation(unittest.TestCase):
    def test_messages_have_the_same_keys_in_every_language(self):
        self.assertEqual(sorted(MESSAGES["en"]), sorted(MESSAGES["tr"]))

    def test_block_puts_the_blocking_reason_first(self):
        e = explain(GOOD, PullRequestChange([".github/workflows/deploy.yml"], 12), "en")
        self.assertEqual(e["decision"], "BLOCK")
        self.assertEqual(e["reasons"][0], MESSAGES["en"]["reason.r4"])

    def test_critical_dependency_comes_before_everything(self):
        e = explain(NEW, PullRequestChange([".github/workflows/x.yml", "package.json"], 10, [9.8]), "tr")
        self.assertIn("CVSS 9.8", e["reasons"][0])

    def test_not_rated_says_how_many_are_needed(self):
        e = explain(NEW, PullRequestChange(["src/a.py", "tests/test_a.py"], 30), "en")
        self.assertEqual(e["decision"], "HUMAN_REVIEW_REQUIRED")
        self.assertIn("20 closed pull requests", e["reasons"][0])
        self.assertIn("at least 30", e["reasons"][0])

    def test_missing_information_gets_its_own_title_and_says_how_to_fix_it(self):
        q = DataQuality(window_days=90, units_total=100, units_attributed=62, fixes_total=4, fixes_linked=1)
        e = explain(GOOD, PullRequestChange(["src/a.py", "tests/test_a.py"], 30), "tr", q)
        self.assertEqual(e["decision"], "HUMAN_REVIEW_REQUIRED")
        self.assertEqual(e["title"], MESSAGES["tr"]["title.NR_DATA"])
        self.assertIn("100 işten yalnız 62", e["reasons"][0])
        self.assertIn("Ajan:", e["reasons"][0])
        self.assertIn("Neden:", e["reasons"][1])
        e = explain(NEW, PullRequestChange(["src/a.py", "tests/test_a.py"], 30), "en", DataQuality(window_days=30))
        self.assertEqual(e["title"], MESSAGES["en"]["title.HUMAN_REVIEW_REQUIRED"])
        self.assertEqual(len([r for r in e["reasons"] if "30 days" in r]), 1)

    def test_missing_tests_is_named(self):
        e = explain(WEAK, PullRequestChange(["src/core/engine.py"], 120), "en")
        self.assertIn(MESSAGES["en"]["reason.notests"], e["reasons"])

    def test_at_most_three_reasons(self):
        e = explain(NEW, PullRequestChange(["billing/x.py", ".env"] + [f"src/m{i}.py" for i in range(25)], 5000, [9.9]), "en")
        self.assertLessEqual(len(e["reasons"]), 3)

    def test_guide_links_point_to_existing_anchors(self):
        for lang, filename in (("en", "GUIDE.md"), ("tr", "GUIDE.tr.md")):
            with open(os.path.join(ROOT, "docs", filename), encoding="utf-8") as f:
                text = f.read()
            for decision, anchor in GUIDE_ANCHOR.items():
                with self.subTest(lang=lang, decision=decision):
                    self.assertIn(f'<a id="{anchor}"></a>', text)

    def test_comment_has_both_languages_and_never_suggests_merging_without_a_person(self):
        comment = render_comment(GOOD, PullRequestChange(["README.md"], 5))
        self.assertIn("### Kefil: Hafif inceleme yeterli", comment)
        self.assertIn("### Kefil: A light review is enough", comment)
        self.assertIn("Kefil does not decide; you do.", comment)
        self.assertNotRegex(comment.lower(), r"auto(matic(ally)?)?[- ]?merge")

    def test_markdown_shape(self):
        md = render_markdown(explain(WEAK, PullRequestChange(["src/a.py"], 40), "tr"))
        self.assertTrue(md.startswith("### Kefil: "))
        self.assertEqual(len(re.findall(r"^\d\. ", md, flags=re.M)), 3)


def _generator():
    spec = importlib.util.spec_from_file_location("make_golden", os.path.join(ROOT, "scripts", "make_golden.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


JS = r"""
const path = require("path");
const K = require(path.join(process.argv[1], "docs", "kefil-engine.js"));
const X = require(path.join(process.argv[1], "docs", "kefil-explain.js"));
let input = "";
process.stdin.on("data", (d) => { input += d; });
process.stdin.on("end", () => {
  const spec = JSON.parse(input);
  const out = [];
  for (const lang of ["en", "tr"]) {
    for (const [c, k, e] of spec.channels) {
      for (const [label, files, lines, cvss] of spec.changes) {
        const ex = X.explain(K.channelHistory(c, k, e), { files, lines_changed: lines, new_dependency_cvss: cvss }, lang);
        out.push({ explanation: ex, markdown: X.renderMarkdown(ex) });
      }
    }
    for (const q of spec.quality) {
      const [c, k, e] = q.history;
      const ex = X.explain(K.channelHistory(c, k, e), { files: q.change[0], lines_changed: q.change[1], new_dependency_cvss: q.change[2] }, lang, q.fields);
      out.push({ explanation: ex, markdown: X.renderMarkdown(ex) });
    }
  }
  process.stdout.write(JSON.stringify({ messages: X.MESSAGES, out }));
});
"""


class TestBrowserExplanationEqualsPython(unittest.TestCase):
    def test_same_text_on_the_golden_grid(self):
        if not NODE:
            if REQUIRE:
                self.fail("KEFIL_REQUIRE_NODE=1 but node was not found")
            self.skipTest("node not installed")
        gen = _generator()
        quality = [(label, h, fields, gen.quality_change(label)) for label, h, fields in gen.QUALITY_CASES]
        spec = {"channels": gen.CHANNELS,
                "changes": [[label, files, lines, cvss] for label, files, lines, cvss in gen.CHANGES],
                "quality": [{"history": list(h), "fields": f, "change": [ch.files, ch.lines_changed, ch.new_dependency_cvss]}
                            for _l, h, f, ch in quality]}
        res = subprocess.run([NODE, "-e", JS, ROOT], input=json.dumps(spec),
                             capture_output=True, text=True, check=True, timeout=60)
        js = json.loads(res.stdout)
        self.assertEqual(js["messages"], MESSAGES)
        i = 0
        for lang in ("en", "tr"):
            for c, k, e in gen.CHANNELS:
                for label, files, lines, cvss in gen.CHANGES:
                    py = explain(ChannelHistory(c, k, e), PullRequestChange(files, lines, cvss), lang)
                    with self.subTest(lang=lang, history=(c, k, e), change=label):
                        self.assertEqual(js["out"][i]["explanation"], py)
                        self.assertEqual(js["out"][i]["markdown"], render_markdown(py))
                    i += 1
            for label, h, fields, ch in quality:
                py = explain(ChannelHistory(*h), ch, lang, DataQuality(**fields))
                with self.subTest(lang=lang, quality=label):
                    self.assertEqual(js["out"][i]["explanation"], py)
                    self.assertEqual(js["out"][i]["markdown"], render_markdown(py))
                i += 1


if __name__ == "__main__":
    unittest.main()
