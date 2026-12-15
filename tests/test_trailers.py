# SPDX-License-Identifier: Apache-2.0
"""Kefil reads the agent and cause lines a team already writes, in English or Turkish."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from trailers import parse  # noqa: E402


class TestTrailers(unittest.TestCase):
    def test_english_and_turkish_agent_lines(self):
        self.assertEqual(parse("x", "Fix\n\nAgent: docs-helper").agent, "docs-helper")
        self.assertEqual(parse("x", "Düzeltme\n\nAjan: claude-gelistirme\n").agent, "claude-gelistirme")
        self.assertEqual(parse("x", "AJAN:  gorev-gunluk ").agent, "gorev-gunluk")

    def test_a_person_can_declare_the_change_as_human(self):
        t = parse("x", "Ajan: insan")
        self.assertIsNone(t.agent)
        self.assertTrue(t.declared_human)
        self.assertTrue(t.attributed)

    def test_no_line_is_not_attributed(self):
        t = parse("Update README", "Small wording change.")
        self.assertFalse(t.attributed)
        self.assertFalse(t.is_fix)

    def test_cause_lines_in_both_languages_and_links(self):
        self.assertEqual(parse("x", "Cause: #12").causes, (12,))
        self.assertEqual(parse("x", "Neden: #438, #440").causes, (438, 440))
        self.assertEqual(parse("x", "Neden: https://github.com/o/r/pull/77").causes, (77,))

    def test_unknown_cause_is_a_fix_but_not_linked(self):
        t = parse("x", "Ajan: claude-gelistirme\nNeden: bilinmiyor")
        self.assertTrue(t.is_fix)
        self.assertFalse(t.linked)

    def test_github_revert_pull_requests(self):
        t = parse('Revert "Add date picker"', "Reverts reichani/kefil#41")
        self.assertTrue(t.linked)
        self.assertEqual(t.causes, (41,))
        t = parse('Revert "Add date picker"', "This reverts commit 3d0bf6a1.")
        self.assertTrue(t.is_fix)
        self.assertFalse(t.linked)

    def test_unfilled_placeholders_are_ignored(self):
        t = parse("x", "Agent: <name>\nCause: <#number>")
        self.assertIsNone(t.agent)
        self.assertFalse(t.attributed)
        self.assertFalse(t.is_fix)
        t = parse("x", "Agent: <name>\nAgent: dev\nCause: #7")
        self.assertEqual((t.agent, t.causes), ("dev", (7,)))

    def test_key_must_start_a_line(self):
        self.assertIsNone(parse("x", "See the Agent: field in the docs").agent)
        self.assertFalse(parse("x", "The root cause: unclear").is_fix)


if __name__ == "__main__":
    unittest.main()
