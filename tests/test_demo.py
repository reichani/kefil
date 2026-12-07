# SPDX-License-Identifier: Apache-2.0
"""The synthetic demo and the calculator's examples are generated, not hand-edited.

Fails if examples/demo/ or the examples embedded in docs/calculator.js differ
from what `python scripts/make_demo.py` produces from examples/demo/demo.json,
and checks that the demo is labelled synthetic and covers every decision.
"""
import html
import importlib.util
import json
import os
import re
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _tool():
    spec = importlib.util.spec_from_file_location("make_demo", os.path.join(ROOT, "scripts", "make_demo.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestDemo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = _tool()
        cls.expected = cls.tool.build()

    def test_generated_files_are_current(self):
        for rel, text in self.expected.items():
            with self.subTest(path=rel):
                with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
                    self.assertEqual(f.read(), text, f"{rel} is out of date: run python scripts/make_demo.py")

    def test_no_stray_comment_files(self):
        folder = os.path.join(ROOT, "examples", "demo", "comments")
        on_disk = {f"examples/demo/comments/{n}" for n in os.listdir(folder)}
        expected = {p for p in self.expected if p.startswith("examples/demo/comments/")}
        self.assertEqual(on_disk, expected)

    def test_labelled_synthetic_everywhere(self):
        demo = self.tool.load()
        self.assertIn("SYNTHETIC", demo["_note"])
        self.assertIn("synthetic", demo["organization"].lower())
        for rel, text in self.expected.items():
            if rel.startswith("examples/"):
                with self.subTest(path=rel):
                    self.assertIn("ynthetic", text)

    def test_demo_covers_every_decision(self):
        demo = self.tool.load()
        from plain_language import explain
        from risk_engine import ChannelHistory, PullRequestChange
        agents = {a["id"]: a for a in demo["agents"]}
        decisions = set()
        for pr in demo["pull_requests"]:
            a = agents[pr["agent"]]
            decisions.add(explain(ChannelHistory(a["closed"], a["caught"], a["escaped"]),
                                  PullRequestChange(pr["files"], pr["lines"], pr["cvss"]))["decision"])
        self.assertEqual(decisions, {"LIGHT_REVIEW", "STANDARD_REVIEW", "STRICT_HUMAN_GATE",
                                     "HUMAN_REVIEW_REQUIRED", "BLOCK"})


class TestCalculatorPage(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "docs", "index.html"), encoding="utf-8") as f:
            self.html = f.read()

    def test_page_blocks_all_network_access(self):
        self.assertIn("connect-src 'none'", self.html)
        self.assertIn("default-src 'none'", self.html)
        self.assertNotIn("<script>", self.html)  # no inline scripts
        for name in ("kefil-engine.js", "kefil-explain.js", "calculator.js"):
            with open(os.path.join(ROOT, "docs", name), encoding="utf-8") as f:
                code = f.read()
            for forbidden in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "import("):
                with self.subTest(file=name, call=forbidden):
                    self.assertNotIn(forbidden, code)

    def test_visitor_finds_what_it_is_and_what_to_do_next(self):
        with open(os.path.join(ROOT, "docs", "calculator.js"), encoding="utf-8") as f:
            js = f.read()
        for key in ("lead", "advanced", "step1", "step2", "step3", "status", "cta_title", "cta_linkedin", "cta_issue", "cta_repo"):
            with self.subTest(key=key):
                self.assertIn(f'data-i18n="{key}"', self.html)
                self.assertEqual(js.count(f"      {key}: "), 2, f"{key} must exist in both languages")
        for link in ("https://www.linkedin.com/in/reichanimpram",
                     "https://github.com/reichani/kefil/issues/new?template=try-kefil.md"):
            self.assertIn(link, self.html)
        self.assertIn("scrollIntoView", js)
        self.assertIn('<details class="card advanced" id="advanced">', self.html)
        for text in (js, self.html):
            self.assertNotIn("mid-December", text)
            self.assertNotIn("Aralık ortasında", text)

    def test_static_page_text_matches_turkish_strings(self):
        """Link previews and readers without JavaScript see the static HTML, so it must
        say exactly what the script shows in Turkish, the page's default language."""
        with open(os.path.join(ROOT, "docs", "calculator.js"), encoding="utf-8") as f:
            js = f.read()
        tr_block = js[js.index("    tr: {"):js.index("    en: {")]
        strings = {m.group(1): json.loads('"' + m.group(2) + '"')
                   for m in re.finditer(r'^      (\w+): "((?:[^"\\]|\\.)*)",?$', tr_block, re.M)}
        found = re.findall(r'<(\w+)[^>]*\bdata-i18n="(\w+)"[^>]*>([^<]*)</\1>', self.html)
        self.assertGreater(len(found), 20)
        for _tag, key, text in found:
            with self.subTest(key=key):
                self.assertIn(key, strings)
                self.assertEqual(html.unescape(text), strings[key])

    def test_page_sections_are_balanced(self):
        self.assertEqual(self.html.count("<section"), self.html.count("</section>"))

    def test_examples_embedded_are_valid_json(self):
        with open(os.path.join(ROOT, "docs", "calculator.js"), encoding="utf-8") as f:
            text = f.read()
        start = text.index("/*DEMO-START*/") + len("/*DEMO-START*/")
        payload = json.loads(text[start:text.index("/*DEMO-END*/")])
        self.assertEqual(len(payload["agents"]), 3)


if __name__ == "__main__":
    unittest.main()
