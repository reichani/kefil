# SPDX-License-Identifier: Apache-2.0
"""The agent intake on the calculator page (docs/kefil-intake.js).

Checks the question flow (which step follows which answers), that every
question, option and scan checklist exists in both languages, and that the
page loads the intake. Needs Node.js like the browser-engine test; CI sets
KEFIL_REQUIRE_NODE=1 so it cannot be skipped there.
"""
import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
NODE = shutil.which("node")
REQUIRE = os.environ.get("KEFIL_REQUIRE_NODE") == "1"

JS = r"""
const path = require("path");
const I = require(path.join(process.argv[1], "docs", "kefil-intake.js"));
const cases = JSON.parse(process.argv[2]);
process.stdout.write(JSON.stringify({
  steps: cases.map((a) => I.nextStep(a)),
  TOOLS: I.TOOLS, COUNTS: I.COUNTS, AREAS: I.AREAS, DEFAULT_AREAS: I.DEFAULT_AREAS, TEXT: I.TEXT,
}));
"""

CASES = [
    ({"tools": [], "count": None, "scan": None}, {"askScan": False, "outcome": None}),
    ({"tools": ["chatgpt"], "count": "none", "scan": None}, {"askScan": False, "outcome": "none"}),
    ({"tools": ["chatgpt", "automation"], "count": "1_3", "scan": None}, {"askScan": False, "outcome": "known"}),
    ({"tools": ["chatgpt"], "count": "unknown", "scan": None}, {"askScan": True, "outcome": None}),
    ({"tools": ["unknown"], "count": "4_10", "scan": None}, {"askScan": True, "outcome": None}),
    ({"tools": [], "count": "unknown", "scan": True}, {"askScan": True, "outcome": "scan"}),
    ({"tools": [], "count": "unknown", "scan": False}, {"askScan": True, "outcome": "no_scan"}),
]


class TestIntake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not NODE:
            if REQUIRE:
                raise RuntimeError("KEFIL_REQUIRE_NODE=1 but node was not found")
            raise unittest.SkipTest("node not installed")
        out = subprocess.run([NODE, "-e", JS, ROOT, json.dumps([c for c, _ in CASES])],
                             capture_output=True, text=True, check=True, timeout=60)
        cls.r = json.loads(out.stdout)

    def test_flow(self):
        for (answers, expected), got in zip(CASES, self.r["steps"]):
            with self.subTest(answers=answers):
                self.assertEqual(got, expected)

    def test_both_languages_cover_everything(self):
        text = self.r["TEXT"]
        self.assertEqual(sorted(text), ["en", "tr"])
        for lang in ("tr", "en"):
            t = text[lang]
            with self.subTest(lang=lang):
                self.assertEqual(sorted(t["tools"]), sorted(self.r["TOOLS"]))
                self.assertEqual(sorted(t["counts"]), sorted(self.r["COUNTS"]))
                self.assertEqual(sorted(t["areas"]), sorted(self.r["AREAS"]))
                self.assertEqual(sorted(t["outcome"]), ["known", "no_scan", "none", "scan"])
                for area in self.r["AREAS"]:
                    steps = t["areas"][area]["steps"]
                    self.assertTrue(3 <= len(steps) <= 5, (lang, area))
                    self.assertEqual(len(steps), len(text["en" if lang == "tr" else "tr"]["areas"][area]["steps"]))
        self.assertEqual(sorted(text["tr"]), sorted(text["en"]))
        self.assertTrue(set(self.r["DEFAULT_AREAS"]) <= set(self.r["AREAS"]))

    def test_page_loads_intake_without_network(self):
        with open(os.path.join(ROOT, "docs", "index.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn('<script src="kefil-intake.js"></script>', html)
        self.assertIn('id="intake"', html)
        with open(os.path.join(ROOT, "docs", "kefil-intake.js"), encoding="utf-8") as f:
            code = f.read()
        for forbidden in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "localStorage", "import("):
            self.assertNotIn(forbidden, code)


if __name__ == "__main__":
    unittest.main()
