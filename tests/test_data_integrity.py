# SPDX-License-Identifier: Apache-2.0
"""Integrity tests for the published tables under data/ and benchmarks/.

Two kinds of check:

1. Checksums. Every CSV must be listed in data/SHA256SUMS with its current
   SHA-256. A table cannot change, appear or disappear without the manifest
   changing in the same pull request (`python scripts/make_manifest.py`).

2. Consistency. Every published rate must be reproducible from the published
   counts with the engine's own formulas (Jeffreys prior, 95% upper bound,
   no rating below 30 closed pull requests). A table edited by hand, or built
   with a different method, fails here.

Discrepancies that are already published are listed in KNOWN_DISCREPANCIES
with the reason. They are left in the data as published and are corrected in
the next release of that table. The test also fails if a listed discrepancy
disappears, so the list never goes stale.
"""
import csv
import importlib.util
import os
import statistics
import sys
import unittest
from collections import Counter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from risk_engine import MIN_RATED, jeffreys  # noqa: E402

MANIFEST = os.path.join(ROOT, "data", "SHA256SUMS")
AIDEV_CHANNELS = "benchmarks/aidev/channels_2026Q1_anonymized.csv"
AIDEV_SUMMARY = "benchmarks/aidev/agent_summary_2026Q1.csv"
P01_CHANNELS = "data/participants/p01/channels_2026-12-06.csv"
P01_REV1 = "data/participants/p01/channels_2026-12-06_rev1.csv"

# Published values are rounded to 4 decimals. Allow half a unit in the last
# place plus a little for round-half-even versus round-half-up.
ROUNDED = 0.5e-4 + 1e-9
# Medians in the AIDev summary were taken over unrounded channel rates.
MEDIAN_TOL = 2e-4

# (file, channel, column) -> reason. Keep in step with the table's README.
# The original p01 file is kept unchanged as the record of what was published;
# channels_2026-12-06_rev1.csv corrects it and must reproduce exactly.
KNOWN_DISCREPANCIES = {
    (P01_CHANNELS, "C01", "pd_defect_mean"):
        "published 0.1107 corresponds to 15 caught of 139; the caught column says 13 "
        "(0.0964): the source counted (caught + escaped), i.e. PD fail. Corrected in rev1.",
    (P01_CHANNELS, "ALL", "pd_defect_mean"):
        "published 0.1726 corresponds to 48 caught of 280; the caught column says 46 "
        "(0.1655): same cause as C01 (PD fail). Corrected in rev1.",
    (P01_CHANNELS, "ALL", "pd_escape_up95"):
        "published 0.0232 corresponds to 2 escaped of about 237 merged; the merged column "
        "says 234 (0.0235). Not reproducible from the published counts. Corrected in rev1.",
}


def _rows(rel_path):
    with open(os.path.join(ROOT, rel_path), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _load_manifest_tool():
    spec = importlib.util.spec_from_file_location(
        "make_manifest", os.path.join(ROOT, "scripts", "make_manifest.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestChecksums(unittest.TestCase):
    def setUp(self):
        self.tool = _load_manifest_tool()
        self.listed = {}
        with open(MANIFEST, encoding="utf-8") as f:
            for line in f:
                digest, path = line.rstrip("\n").split("  ", 1)
                self.listed[path] = digest

    def test_every_table_is_listed(self):
        self.assertEqual(sorted(self.listed), self.tool.published_tables(),
                         "data/SHA256SUMS is out of date: run python scripts/make_manifest.py")

    def test_every_checksum_matches(self):
        for path, digest in self.listed.items():
            with self.subTest(path=path):
                self.assertEqual(self.tool.sha256(path), digest,
                                 f"{path} changed without updating data/SHA256SUMS")


class TestConsistency(unittest.TestCase):
    def setUp(self):
        self.found = set()

    def check(self, rel_path, channel, column, published, computed, tol=ROUNDED):
        """Assert that a published value reproduces, unless it is a listed discrepancy."""
        if published == "" and computed is None:
            return
        ok = computed is not None and published != "" and abs(float(published) - computed) <= tol
        key = (rel_path, channel, column)
        if key in KNOWN_DISCREPANCIES:
            if not ok:
                self.found.add(key)
            return
        self.assertTrue(ok, f"{rel_path} {channel} {column}: published {published!r}, "
                            f"computed {computed!r}")

    def test_aidev_channels(self):
        for r in _rows(AIDEV_CHANNELS):
            c, m, k = int(r["closed"]), int(r["merged"]), int(r["caught"])
            ch = r["channel"]
            self.assertEqual(c - k, m, f"{AIDEV_CHANNELS} {ch}: merged != closed - caught")
            self.assertEqual(r["rated"] == "True", c >= MIN_RATED, f"{AIDEV_CHANNELS} {ch}: rated")
            self.check(AIDEV_CHANNELS, ch, "pd_defect", r["pd_defect"], jeffreys(k, c).mean)
            for esc, col in [(int(r["esc_strict"]), "pd_escape_strict"),
                             (int(r["esc_broad"]), "pd_escape_broad")]:
                est = jeffreys(esc, m) if m else None
                self.check(AIDEV_CHANNELS, ch, col, r[col], est and est.mean)
                self.check(AIDEV_CHANNELS, ch, col + "_up95", r[col + "_up95"], est and est.upper95)

    def test_aidev_summary(self):
        rated = [r for r in _rows(AIDEV_CHANNELS) if r["rated"] == "True"]
        for s in _rows(AIDEV_SUMMARY):
            agent = s["agent"]
            rows = rated if agent == "ALL" else [r for r in rated if r["agent"] == agent]
            self.assertTrue(rows, f"{AIDEV_SUMMARY}: no rated channels for {agent}")
            totals = Counter(rated_channels=len(rows))
            for r in rows:
                for col in ("closed", "merged", "caught"):
                    totals[col] += int(r[col])
                totals["escaped_strict"] += int(r["esc_strict"])
                totals["escaped_broad"] += int(r["esc_broad"])
            for col, value in totals.items():
                self.assertEqual(int(s[col]), value, f"{AIDEV_SUMMARY} {agent} {col}")
            for col, src in [("median_pd_defect", "pd_defect"),
                             ("median_pd_escape_broad", "pd_escape_broad"),
                             ("median_pd_escape_broad_up95", "pd_escape_broad_up95")]:
                median = statistics.median(float(r[src]) for r in rows if r[src] != "")
                self.check(AIDEV_SUMMARY, agent, col, s[col], median, tol=MEDIAN_TOL)

    def _check_p01(self, rel_path):
        rows = _rows(rel_path)
        channels = [r for r in rows if r["channel"] != "ALL"]
        for r in rows:
            c, m, k, e = (int(r[x]) for x in ("closed", "merged", "caught", "escaped"))
            ch = r["channel"]
            self.assertEqual(c - k, m, f"{rel_path} {ch}: merged != closed - caught")
            self.check(rel_path, ch, "pd_defect_mean", r["pd_defect_mean"], jeffreys(k, c).mean)
            if "pd_fail_mean" in r:
                self.check(rel_path, ch, "pd_fail_mean", r["pd_fail_mean"], jeffreys(k + e, c).mean)
            est = jeffreys(e, m) if m else None
            self.check(rel_path, ch, "pd_escape_mean", r["pd_escape_mean"], est and est.mean)
            self.check(rel_path, ch, "pd_escape_up95", r["pd_escape_up95"], est and est.upper95)
            if ch != "ALL" and "rated" in r:
                self.assertEqual(r["rated"], str(c >= MIN_RATED), f"{rel_path} {ch}: rated")
            if ch != "ALL" and "rating" in r and c < MIN_RATED:
                self.assertEqual(r["rating"], "NR", f"{rel_path} {ch}: below {MIN_RATED} must be NR")
        total = next(r for r in rows if r["channel"] == "ALL")
        for col in ("closed", "merged", "caught", "escaped"):
            self.assertEqual(int(total[col]), sum(int(r[col]) for r in channels),
                             f"{rel_path} ALL {col} is not the sum of the channels")

    def test_participant_01(self):
        self._check_p01(P01_CHANNELS)

    def test_participant_01_rev1_reproduces_exactly(self):
        self._check_p01(P01_REV1)
        self.assertFalse([k for k in KNOWN_DISCREPANCIES if k[0] == P01_REV1],
                         "rev1 must not carry known discrepancies")

    def test_participant_counts_are_never_changed_by_kefil(self):
        # Counts belong to the participant, who produces and approves them.
        # A revision may recompute rates; it may not change a count.
        keys = ("channel", "role", "window_start", "window_end", "closed", "merged", "caught", "escaped")
        approved = [{k: r[k] for k in keys} for r in _rows(P01_CHANNELS)]
        revised = [{k: r[k] for k in keys} for r in _rows(P01_REV1)]
        self.assertEqual(approved, revised)

    def test_known_discrepancies_are_current(self):
        for t in (self.test_aidev_channels, self.test_aidev_summary, self.test_participant_01):
            t()
        resolved = set(KNOWN_DISCREPANCIES) - self.found
        self.assertFalse(resolved, f"these listed discrepancies now reproduce; remove them "
                                   f"from KNOWN_DISCREPANCIES: {sorted(resolved)}")

if __name__ == "__main__":
    unittest.main()
