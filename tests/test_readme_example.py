# SPDX-License-Identifier: Apache-2.0
"""The code example in README.md must run and print what it says it prints."""
import contextlib
import io
import os
import re
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))


class TestReadmeExample(unittest.TestCase):
    def test_example_runs_and_matches_its_comments(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            text = f.read()
        block = text.split("<!-- README-EXAMPLE-START -->")[1].split("<!-- README-EXAMPLE-END -->")[0]
        code = block.split("```python\n")[1].split("```")[0]
        expected = [m.group(1).strip() for m in re.finditer(r"^print\(.*\)\s+# (.+)$", code, flags=re.M)]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(compile(code, "README example", "exec"), {})
        self.assertEqual(out.getvalue().splitlines(), expected)


if __name__ == "__main__":
    unittest.main()
