# SPDX-License-Identifier: Apache-2.0
"""Keep docs/ontology.json well formed and in step with the code and docs/ONTOLOGY.md."""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import make_ontology_md  # noqa: E402
import risk_engine  # noqa: E402
import trailers  # noqa: E402

DATA = json.loads((ROOT / "docs" / "ontology.json").read_text(encoding="utf-8"))
CONCEPTS = {c["id"]: c for c in DATA["concepts"]}
GROUPS = set(make_ontology_md.GROUP_TITLES)


class Structure(unittest.TestCase):
    def test_ids_unique_and_well_formed(self):
        ids = [c["id"] for c in DATA["concepts"]]
        self.assertEqual(len(ids), len(set(ids)))
        for i in ids:
            self.assertRegex(i, r"^[a-z][a-z0-9_]*$")

    def test_required_fields(self):
        for c in DATA["concepts"]:
            with self.subTest(c["id"]):
                self.assertIn(c["group"], GROUPS)
                self.assertIn(c["status"], DATA["statuses"])
                self.assertTrue(c["label"]["en"])
                self.assertTrue(c["definition"].strip())
                self.assertIn("credit_risk", c)
                if c["label"].get("tr") is None:
                    self.assertEqual(c["status"], "open_decision")
                    self.assertTrue(c["label"].get("tr_candidates"))

    def test_sources_exist(self):
        for c in DATA["concepts"]:
            with self.subTest(c["id"]):
                src = c["source"]
                if src.startswith("https://"):
                    self.assertEqual(c["group"], "neighbours")
                    self.assertIn(c["read"], {"full text", "abstract only", "secondary"})
                else:
                    self.assertTrue((ROOT / src).is_file(), src)

    def test_relations_point_to_concepts(self):
        for c in DATA["concepts"]:
            for r in c["relations"]:
                with self.subTest(c["id"], relation=r):
                    self.assertIn(r["predicate"], DATA["predicates"])
                    self.assertIn(r["object"], CONCEPTS)
                    self.assertNotEqual(r["object"], c["id"])

    def test_count_invariants_are_stated(self):
        def has(s, p, o):
            return {"predicate": p, "object": o} in CONCEPTS[s]["relations"]

        self.assertTrue(has("caught", "subset_of", "closed"))
        self.assertTrue(has("merged", "subset_of", "closed"))
        self.assertTrue(has("merged", "disjoint_with", "caught"))
        self.assertTrue(has("escaped", "subset_of", "merged"))


class AgreesWithCode(unittest.TestCase):
    def test_trailer_keys(self):
        self.assertEqual({k.lower() for k in CONCEPTS["agent_line"]["keys"]}, set(trailers.AGENT_KEYS))
        self.assertEqual({k.lower() for k in CONCEPTS["cause_line"]["keys"]}, set(trailers.CAUSE_KEYS))
        self.assertEqual(set(CONCEPTS["human_declaration"]["values"]), trailers.HUMAN_VALUES)

    def test_thresholds_and_parameters(self):
        for c in DATA["concepts"]:
            if "threshold" in c:
                with self.subTest(c["id"]):
                    t = c["threshold"]
                    self.assertEqual(getattr(risk_engine, t["constant"]), t["value"])
            for name, value in c.get("parameters", {}).items():
                with self.subTest(c["id"], parameter=name):
                    self.assertEqual(getattr(risk_engine, name), value)

    def test_path_classes(self):
        engine = {name: lgd for name, lgd, _ in risk_engine.DEFAULT_PATH_CLASSES}
        self.assertEqual(CONCEPTS["path_class"]["classes"], engine)

    def test_decisions(self):
        expected = {"BLOCK", "HUMAN_REVIEW_REQUIRED"} | set(risk_engine.DECISION_BY_RATING.values())
        self.assertEqual(set(CONCEPTS["decision"]["values"]), expected)


class Markdown(unittest.TestCase):
    def test_tables_up_to_date(self):
        current = (ROOT / "docs" / "ONTOLOGY.md").read_text(encoding="utf-8")
        self.assertEqual(current, make_ontology_md.updated_markdown(),
                         "run: python scripts/make_ontology_md.py")

    def test_every_concept_listed(self):
        text = (ROOT / "docs" / "ONTOLOGY.md").read_text(encoding="utf-8")
        for i in CONCEPTS:
            self.assertRegex(text, re.escape(f"`{i}`"))


if __name__ == "__main__":
    unittest.main()
