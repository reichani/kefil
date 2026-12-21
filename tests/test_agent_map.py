# SPDX-License-Identifier: Apache-2.0
"""Agent map (analyse, map) and the plain-language report (docs/AGENT-MAP.md)."""
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agent_map as amap  # noqa: E402
import report  # noqa: E402
from collector import Window, count_channels  # noqa: E402
import kefil_cli  # noqa: E402

NOW = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)
WINDOW = Window.lookback(90, 7, now=NOW)


def pr(number, days_ago, branch="", body="", merged=True, bot=None):
    closed = NOW - timedelta(days=days_ago)
    user = {"login": bot, "type": "Bot"} if bot else {"login": "someone", "type": "User"}
    return {"number": number, "title": f"t{number}", "body": body, "labels": [], "user": user,
            "head": {"ref": branch}, "closed_at": closed.isoformat(),
            "merged_at": closed.isoformat() if merged else None, "updated_at": closed.isoformat()}


MAP = amap.parse_map({
    "version": 1,
    "branch_prefixes": {"content/": "writer", "content-plan/": "planner", "claude/": "dev"},
    "bots": {"renovate[bot]": "renovate"},
    "not_agents": ["dependabot/", "owner-patch"],
    "owners": {"writer": "Editor", "dev": "Founder", "idle-one": "Founder"},
}, source=".github/kefil-map.json")


class TestMapFile(unittest.TestCase):
    def test_longest_prefix_wins(self):
        self.assertEqual(MAP.resolve("content-plan/x", None), ("planner", "prefix"))
        self.assertEqual(MAP.resolve("content/x", None), ("writer", "prefix"))

    def test_bot_and_not_agents(self):
        self.assertEqual(MAP.resolve("renovate/x", "renovate[bot]"), ("renovate", "bot"))
        self.assertEqual(MAP.resolve("dependabot/npm/x", "dependabot[bot]"), (None, "not-agent"))
        self.assertEqual(MAP.resolve("owner-patch-1", None), (None, "not-agent"))
        self.assertEqual(MAP.resolve("feature/x", None), (None, "none"))

    def test_default_agent(self):
        m = amap.parse_map({"default_agent": "dev"})
        self.assertEqual(m.resolve("anything/x", None), ("dev", "default"))
        self.assertEqual(m.resolve("", None), (None, "none"))

    def test_invalid_maps_are_refused(self):
        for bad in ({"branch_prefix": {}}, {"version": 2}, {"branch_prefixes": {"a/": "Bad Name!"}},
                    {"owners": {"dev": "x\ny"}}, {"not_agents": "dependabot/"}, []):
            with self.assertRaises(amap.MapError):
                amap.parse_map(bad)
        with self.assertRaises(amap.MapError):
            amap.load_map_text("{not json")

    def test_default_owner(self):
        m = amap.parse_map({"owners": {"a": "Editor"}, "default_owner": "Founder"})
        self.assertEqual((m.owner("a"), m.owner("b")), ("Editor", "Founder"))
        self.assertEqual(m.agents(), ["a"])            # default_owner names no agent
        with self.assertRaises(amap.MapError):
            amap.parse_map({"default_owner": "a | b"})

    def test_no_file_is_an_empty_map(self):
        self.assertTrue(amap.load_map_text(None).empty)


class TestAliases(unittest.TestCase):
    ALIASED = amap.parse_map({"aliases": {"claude": "dev"}, "branch_prefixes": {"claude/": "dev"},
                              "owners": {"dev": "Founder"}})

    def test_alias_counts_as_the_agent_it_names(self):
        prs = [pr(1, 20, "x", body="Agent: dev"), pr(2, 21, "y", body="Agent: claude"),
               pr(3, 22, "claude/z"), pr(4, 23, "w", body="Agent: other")]
        col = count_channels(prs, WINDOW, agent_map=self.ALIASED)
        self.assertEqual(sorted(col.channels), ["dev", "other"])
        self.assertEqual(col.channels["dev"].closed, 3)
        a = amap.analyse(prs, self.ALIASED, window=WINDOW)
        self.assertEqual(a.agents["dev"]["closed"], 3)
        self.assertNotIn("claude", a.agents)
        # Without the map the two spellings stay two channels, as before.
        self.assertEqual(sorted(count_channels(prs, WINDOW).channels), ["claude", "dev", "other"])

    def test_alias_helpers(self):
        self.assertEqual(self.ALIASED.canonical("claude"), "dev")
        self.assertEqual(self.ALIASED.canonical("dev"), "dev")
        self.assertIsNone(self.ALIASED.canonical(None))
        self.assertEqual(self.ALIASED.agents(), ["dev"])
        self.assertFalse(amap.parse_map({"aliases": {"a": "b"}}).empty)

    def test_invalid_aliases_are_refused(self):
        for bad in ({"aliases": {"a": "a"}}, {"aliases": {"a": "b", "b": "c"}}, {"aliases": ["a"]},
                    {"aliases": {"a": "Bad Name!"}}, {"aliases": {"a": "b"}, "owners": {"a": "x"}},
                    {"aliases": {"a": "b"}, "branch_prefixes": {"x/": "a"}}):
            with self.assertRaises(amap.MapError):
                amap.parse_map(bad)

    def test_repository_map_is_valid(self):
        path = os.path.join(os.path.dirname(__file__), "..", amap.MAP_PATH)
        with open(path, encoding="utf-8") as f:
            m = amap.load_map_text(f.read(), amap.MAP_PATH)
        self.assertEqual(m.canonical("claude"), "claude-gelistirme")
        self.assertEqual(m.agents(), ["claude-gelistirme", "gemini"])
        self.assertEqual(m.resolve("gemini/x", None), ("gemini", "prefix"))


class TestLineCheck(unittest.TestCase):
    M = amap.parse_map({"aliases": {"claude": "dev"}, "branch_prefixes": {"claude/": "dev"},
                        "owners": {"writer": "Editor"}})

    def levels(self, p, m=None):
        return [level for level, _ in amap.check_lines(p, m or self.M)]

    def test_known_agent_and_person_pass(self):
        self.assertEqual(self.levels(pr(1, 1, "x", body="Agent: dev")), [])
        self.assertEqual(self.levels(pr(2, 1, "x", body="Agent: none")), [])
        self.assertEqual(self.levels(pr(3, 1, "dependabot/x", bot="dependabot[bot]")), [])

    def test_missing_line_warns_and_says_how_the_map_counts_it(self):
        found = amap.check_lines(pr(1, 1, "claude/x"), self.M)
        self.assertEqual([lv for lv, _ in found], ["warning"])
        self.assertIn("No `Agent:` line", found[0][1])
        self.assertIn("counts it as `dev` (prefix)", found[0][1])
        self.assertEqual(self.levels(pr(2, 1, "feature/x")), ["warning"])
        self.assertEqual(self.levels(pr(3, 1, "x", body="Agent: <name>")), ["warning"])

    def test_required_agent_line_is_an_error(self):
        found = amap.check_lines(pr(1, 1, "feature/x", body="Agent: <name>\nCause: <#number>"), self.M,
                                 require_agent=True)
        self.assertEqual([lv for lv, _ in found], ["error"])
        self.assertIn("still the template's placeholder", found[0][1])
        found = amap.check_lines(pr(2, 1, "claude/x"), self.M, require_agent=True)
        self.assertEqual([lv for lv, _ in found], ["error"])
        self.assertIn("No `Agent:` line", found[0][1])
        # A declared agent or person, a bot and work outside agents still pass; other findings stay warnings.
        for p in (pr(3, 1, "x", body="Agent: dev"), pr(4, 1, "x", body="Agent: none"),
                  pr(5, 1, "dependabot/x", bot="dependabot[bot]")):
            self.assertEqual(amap.check_lines(p, self.M, require_agent=True), [])
        self.assertEqual([lv for lv, _ in amap.check_lines(pr(6, 1, "x", body="Agent: helper"), self.M,
                                                           require_agent=True)], ["warning"])
        self.assertEqual(amap.check_lines(pr(7, 1, "release/x"), amap.parse_map({"not_agents": ["release/"]}),
                                          require_agent=True), [])

    def test_unknown_name_warns_and_alias_is_a_notice(self):
        found = amap.check_lines(pr(1, 1, "x", body="Agent: claude-dev"), self.M)
        self.assertEqual(found[0][0], "warning")
        self.assertIn("`dev`, `writer`", found[0][1])
        self.assertEqual(self.levels(pr(2, 1, "x", body="Agent: claude")), ["notice"])
        # Without a map no name is unknown; only a missing line is reported.
        self.assertEqual(self.levels(pr(3, 1, "x", body="Agent: anything"), amap.AgentMap()), [])

    def test_fix_without_a_number_warns(self):
        self.assertEqual(self.levels(pr(1, 1, "x", body="Agent: dev\nCause: unknown")), ["warning"])
        self.assertEqual(self.levels(pr(2, 1, "x", body="Agent: dev\nNeden: #12")), [])
        self.assertEqual(self.levels(pr(3, 1, "x", body="Agent: dev\nCause: <#number>")), [])

    def test_description_is_never_printed(self):
        p = pr(1, 1, "x", body="SECRET\nAgent: Who Ever <b>")
        self.assertNotIn("SECRET", "".join(t for _, t in amap.check_lines(p, self.M)))


class TestAnalyseAndCount(unittest.TestCase):
    def setUp(self):
        self.prs = (
            [pr(100 + i, 10 + i, "content/s") for i in range(12)]
            + [pr(200, 20, "content/s", merged=False)]
            + [pr(300 + i, 15 + i, "feature/x") for i in range(4)]
            + [pr(400, 12, "dependabot/npm/a", bot="dependabot[bot]")]
            + [pr(500, 30, "x", body="Agent: helper")]
            + [pr(600, 3, "claude/new")]            # held back: last activity only
        )

    def test_analysis(self):
        a = amap.analyse(self.prs, MAP, window=WINDOW)
        self.assertEqual(a.agents["writer"]["closed"], 13)
        self.assertEqual(a.agents["dev"]["closed"], 0)          # only in the held-back days
        self.assertIsNotNone(a.agents["dev"]["last"])
        self.assertEqual(a.agents["helper"]["how"], {"declared"})
        self.assertEqual([(s.kind, s.key, s.closed) for s in a.unmapped], [("unmapped-prefix", "feature/", 4)])
        self.assertEqual(a.suggestion, {"branch_prefixes": {"feature/": "feature"}})
        self.assertEqual(a.idle, ["idle-one", "planner", "renovate"])
        self.assertEqual(a.no_owner, ["helper"])
        self.assertEqual(a.unattributed, 4)

    def test_counts_use_the_map(self):
        without = count_channels(self.prs, WINDOW)
        self.assertNotIn("writer", without.channels)
        with_map = count_channels(self.prs, WINDOW, agent_map=MAP)
        self.assertEqual((with_map.channels["writer"].closed, with_map.channels["writer"].caught), (13, 1))
        # The map raises attribution: dependabot is a declared non-agent, feature/ stays unattributed.
        self.assertEqual(with_map.unattributed_closed, 4)
        self.assertEqual(without.unattributed_closed, 17)

    def test_agent_line_wins_over_the_map(self):
        prs = [pr(700, 20, "content/x", body="Agent: other")]
        self.assertIn("other", count_channels(prs, WINDOW, agent_map=MAP).channels)
        prs = [pr(701, 20, "content/x", body="Agent: none")]
        self.assertEqual(count_channels(prs, WINDOW, agent_map=MAP).channels, {})


class TestReport(unittest.TestCase):
    def build(self, prs, lang="tr", m=MAP):
        col = count_channels(prs, WINDOW, agent_map=m)
        a = amap.analyse(prs, m, window=WINDOW)
        return report.build("o/r", col, a, m, 7, lang, today=NOW)

    def test_plain_language_sections(self):
        prs = [pr(100 + i, 10 + (i % 70), "content/s") for i in range(36)] + \
              [pr(200 + i, 12 + i, "content/s", merged=False) for i in range(4)]
        text = self.build(prs)
        self.assertTrue(text.startswith(report.MARKER))
        for h in ("## Kefil ajan raporu: 2026-12-14", "### 1. Kim çalıştı", "### 2. Ne kadar güvenilir",
                  "### 3. Sizden beklenenler", "<summary>Sayılar ve yöntem</summary>"):
            self.assertIn(h, text)
        self.assertIn("| `writer` | Ölçülebilir |", text)
        self.assertIn("her 100 işten en fazla", text)
        self.assertIn("`idle-one`", text)                 # idle agent listed as a decision
        self.assertIn("Kefil karar vermez", text)

    def test_short_history_is_not_a_verdict(self):
        text = self.build([pr(100 + i, 10 + i, "content/s") for i in range(5)], lang="en")
        self.assertIn("Not yet: 5/30 units", text)
        self.assertNotIn("at most", text.split("<details>")[0])
        self.assertIn("25 more units are needed", text)

    def test_nothing_stopped_is_a_question(self):
        text = self.build([pr(100 + i, 10 + i, "content/s") for i in range(12)], lang="en")
        self.assertIn("none of its 12 units was stopped", text)

    def test_suggestion_for_unmapped_work(self):
        text = self.build([pr(300 + i, 15 + i, "feature/x") for i in range(4)], lang="en")
        self.assertIn("could not be tied to any agent: `feature/` (4)", text)
        self.assertIn('"feature/": "feature"', text)

    def test_no_map(self):
        text = self.build([pr(1, 10, "x", body="Agent: a")], lang="en", m=amap.AgentMap())
        self.assertIn("no agent map yet", text)

    def test_no_titles_or_bodies_leak(self):
        prs = [pr(100, 10, "content/s", body="SECRET-BODY\nAgent: writer")]
        prs[0]["title"] = "SECRET-TITLE"
        text = self.build(prs) + self.build(prs, lang="en")
        self.assertNotIn("SECRET", text)


class TestCommandLine(unittest.TestCase):
    def run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = kefil_cli.main(argv)
        return code, buf.getvalue()

    def test_map_and_report_from_files(self):
        import tempfile
        prs = [pr(100 + i, 10 + i, "content/s") for i in range(3)]
        for p in prs:   # the command line uses the real clock
            p["closed_at"] = p["merged_at"] = p["updated_at"] = (datetime.now(timezone.utc) - timedelta(days=20)).isoformat()
        with tempfile.TemporaryDirectory() as d:
            src, mp = os.path.join(d, "prs.json"), os.path.join(d, "map.json")
            with open(src, "w") as f:
                json.dump(prs, f)
            with open(mp, "w") as f:
                json.dump({"branch_prefixes": {"content/": "writer"}}, f)
            code, out = self.run_cli(["map", "--repo", "o/r", "--input", src, "--map", mp, "--format", "json"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["agents"]["writer"]["closed"], 3)
            code, out = self.run_cli(["report", "--repo", "o/r", "--input", src, "--map", mp, "--lang", "tr,en"])
            self.assertEqual(code, 0)
            self.assertIn("Kefil ajan raporu", out)
            self.assertIn("Kefil agent report", out)
            code, _ = self.run_cli(["report", "--repo", "o/r", "--input", src, "--map", mp, "--lang", "xx"])
            self.assertEqual(code, 2)

    def test_check_reads_the_event_and_never_fails(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            ev, mp = os.path.join(d, "event.json"), os.path.join(d, "map.json")
            with open(mp, "w") as f:
                json.dump({"aliases": {"claude": "dev"}, "owners": {"dev": "Founder"}}, f)
            with open(ev, "w") as f:
                json.dump({"pull_request": pr(5, 1, "feature/x", body="Agent: helper")}, f)
            code, out = self.run_cli(["check", "--event", ev, "--map", mp])
            self.assertEqual(code, 0)
            self.assertIn("::warning title=Kefil lines::`Agent: helper` names an agent", out)
            with open(ev, "w") as f:
                json.dump({"pull_request": pr(6, 1, "feature/x", body="Agent: dev")}, f)
            code, out = self.run_cli(["check", "--event", ev, "--map", os.path.join(d, "missing.json")])
            self.assertEqual((code, "::" in out), (0, False))       # a missing map file is no map
            with open(mp, "w") as f:
                f.write('{"aliases": {"a": "a"}}')
            code, out = self.run_cli(["check", "--event", ev, "--map", mp])
            self.assertEqual(code, 0)
            self.assertIn("::warning title=Kefil agent map::", out)
            code, _ = self.run_cli(["check"])
            self.assertEqual(code, 2)

    def test_check_fails_on_a_missing_agent_line_only_when_required(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            ev, mp = os.path.join(d, "event.json"), os.path.join(d, "map.json")
            with open(mp, "w") as f:
                json.dump({"owners": {"dev": "Founder"}}, f)
            with open(ev, "w") as f:
                json.dump({"pull_request": pr(7, 1, "feature/x", body="Fix.\n\nAgent: <name>")}, f)
            code, out = self.run_cli(["check", "--event", ev, "--map", mp])
            self.assertEqual(code, 0)
            self.assertIn("::warning title=Kefil lines::", out)
            code, out = self.run_cli(["check", "--event", ev, "--map", mp, "--require-agent"])
            self.assertEqual(code, 1)
            self.assertIn("::error title=Kefil lines::", out)
            with open(ev, "w") as f:
                json.dump({"pull_request": pr(8, 1, "feature/x", body="Agent: dev")}, f)
            code, out = self.run_cli(["check", "--event", ev, "--map", mp, "--require-agent"])
            self.assertEqual((code, "::" in out), (0, False))


if __name__ == "__main__":
    unittest.main()
