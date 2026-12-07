# SPDX-License-Identifier: Apache-2.0
"""The browser engine (docs/kefil-engine.js) must equal the Python engine.

Runs both on the golden grid (13 channel histories x 13 changes) and compares
every constant and every output at the golden test's precision. Needs Node.js,
which GitHub's ubuntu runners include; locally the test is skipped without it,
but CI sets KEFIL_REQUIRE_NODE=1 so it can never be skipped there.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
NODE = shutil.which("node")
REQUIRE = os.environ.get("KEFIL_REQUIRE_NODE") == "1"


def _generator():
    spec = importlib.util.spec_from_file_location("make_golden", os.path.join(ROOT, "scripts", "make_golden.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestBrowserEngineEqualsPython(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not NODE:
            if REQUIRE:
                raise RuntimeError("KEFIL_REQUIRE_NODE=1 but node was not found")
            raise unittest.SkipTest("node not installed")
        gen = _generator()
        cls.python = gen.build()
        spec = {"channels": gen.CHANNELS,
                "changes": [[label, files, lines, cvss] for label, files, lines, cvss in gen.CHANGES],
                "quality": [{"label": label, "history": list(h), "fields": fields,
                             "change": [gen.quality_change(label).files, gen.quality_change(label).lines_changed,
                                        gen.quality_change(label).new_dependency_cvss]}
                            for label, h, fields in gen.QUALITY_CASES]}
        out = subprocess.run([NODE, os.path.join(ROOT, "tests", "js_engine_harness.js")],
                             input=json.dumps(spec), capture_output=True, text=True, check=True, timeout=60)
        cls.js = json.loads(out.stdout)
        cls.places = gen.DIGITS - 1

    def same(self, expected, actual, where):
        if isinstance(expected, float) or isinstance(actual, float):
            self.assertIsNotNone(actual, where)
            self.assertIsNotNone(expected, where)
            self.assertAlmostEqual(expected, actual, places=self.places, msg=where)
        elif isinstance(expected, dict):
            self.assertEqual(sorted(expected), sorted(actual), where)
            for k in expected:
                self.same(expected[k], actual[k], f"{where}.{k}")
        elif isinstance(expected, list):
            self.assertEqual(len(expected), len(actual), where)
            for i, (e, a) in enumerate(zip(expected, actual)):
                self.same(e, a, f"{where}[{i}]")
        else:
            self.assertEqual(expected, actual, where)

    def test_constants(self):
        self.same(self.python["constants"], self.js["constants"], "constants")

    def test_channel_layer(self):
        self.same(self.python["channels"], self.js["channels"], "channels")

    def test_pull_request_layer(self):
        self.same(self.python["pull_requests"], self.js["pull_requests"], "pull_requests")

    def test_data_sufficiency(self):
        self.same(self.python["quality"], self.js["quality"], "quality")


if __name__ == "__main__":
    unittest.main()
