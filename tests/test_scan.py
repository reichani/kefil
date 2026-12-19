# SPDX-License-Identifier: Apache-2.0
"""Repository scan (src/scan.py, docs/AGENT-MAP.md: Scanning repositories)."""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agent_map as amap  # noqa: E402
import scan  # noqa: E402
from collector import APIError, Window  # noqa: E402

NOW = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)
WINDOW = Window.lookback(90, 7, now=NOW)

TREE = ["CLAUDE.md", "AGENTS.md", "src/app.py", ".claude/agents/writer.md", ".claude/agents/reviewer.md",
        ".claude/agents/sub/x.md", ".github/copilot-instructions.md", ".github/workflows/ci.yml",
        ".github/workflows/agent.yml", ".github/workflows/nightly.yaml", ".github/kefil-map.json"]

WF = {
    ".github/workflows/ci.yml": "on: [push]\njobs:\n  t:\n    steps:\n      - run: pytest\n# claude would be nice\n",
    ".github/workflows/agent.yml": ("on:\n  issue_comment:\npermissions:\n  contents: write\njobs:\n  a:\n"
                                    "    steps:\n      - uses: anthropics/claude-code-action@v1\n"),
    ".github/workflows/nightly.yaml": ("on:\n  schedule:\n    - cron: '0 3 * * *'\njobs:\n  n:\n    steps:\n"
                                       "      - run: npx @openai/codex exec 'tidy'\n      - run: gh pr create --fill\n"),
}


def pr(number, days_ago, branch="", body=""):
    t = (NOW - timedelta(days=days_ago)).isoformat()
    return {"number": number, "title": "SECRET", "body": body, "labels": [], "user": {"login": "u", "type": "User"},
            "head": {"ref": branch}, "closed_at": t, "merged_at": t, "updated_at": t}


class FakeGH:
    def __init__(self, repo, prs=(), fail=False, map_text=None):
        self.repo, self.prs, self.fail, self.map_text = repo, list(prs), fail, map_text

    def _request(self, method, path, params=None, payload=None, raw=False):
        if self.fail:
            raise APIError("GitHub refused the request (403)")
        if path == f"/repos/{self.repo}":
            return {"default_branch": "main"}
        if "/git/trees/" in path:
            return {"tree": [{"path": p, "type": "blob"} for p in TREE]}
        raise AssertionError(path)

    def file_text(self, path, ref):
        if path == amap.MAP_PATH:
            return self.map_text
        return WF.get(path)

    def closed_pulls_since(self, since):
        return self.prs


class TestClassify(unittest.TestCase):
    def test_tree(self):
        ins, defs, wfs = scan.classify_tree(TREE)
        self.assertIn("CLAUDE.md (Claude Code)", ins)
        self.assertIn("AGENTS.md (AGENTS.md (Codex and others))", ins)
        self.assertIn(".github/copilot-instructions.md (GitHub Copilot)", ins)
        self.assertEqual(defs, {"Claude Code subagent": ["reviewer", "writer"]})   # nested file ignored
        self.assertEqual(len(wfs), 3)

    def test_workflows(self):
        self.assertIsNone(scan.classify_workflow("ci.yml", WF[".github/workflows/ci.yml"]))   # comment only
        a = scan.classify_workflow("agent.yml", WF[".github/workflows/agent.yml"])
        self.assertEqual((a.ai, a.scheduled, a.writes), (["Claude Code Action"], False, True))
        n = scan.classify_workflow("n.yaml", WF[".github/workflows/nightly.yaml"])
        self.assertEqual((n.ai, n.scheduled, n.writes), (["OpenAI Codex"], True, True))


class TestScan(unittest.TestCase):
    def test_repo_with_work_and_no_map(self):
        prs = [pr(i, 10 + i, "bot-x/run") for i in range(4)] + [pr(50, 20, "a", "Agent: writer")]
        s = scan.scan_repo(FakeGH("o/r", prs), WINDOW)
        self.assertIsNone(s.error)
        self.assertTrue(s.has_map)          # the tree lists the file
        self.assertEqual(len(s.workflows), 2)
        self.assertEqual(s.analysis.agents["writer"]["closed"], 1)
        self.assertEqual(scan.suggested_map(s), {"version": 1, "branch_prefixes": {"bot-x/": "bot-x"}})
        text = scan.render([s], 90, "tr", today=NOW)
        self.assertIn("Tanımlı olup PR geçmişinde adı geçmeyen: `reviewer`", text)
        self.assertIn("zamanlanmış", text)
        self.assertNotIn("SECRET", text)
        en = scan.render([s], 90, "en", today=NOW)
        self.assertIn("Workflows that call an AI model or agent", en)

    def test_summary_counts_the_agents_the_detail_lists(self):
        # One agent closed work inside the window; another only in the held-back days.
        prs = [pr(i, 10 + i, "a", "Agent: writer") for i in range(3)] + [pr(60, 2, "b", "Agent: late")]
        s = scan.scan_repo(FakeGH("o/r", prs), WINDOW)
        self.assertEqual(s.analysis.agents["late"]["closed"], 0)
        en = scan.render([s], 90, "en", today=NOW)
        self.assertIn("| `o/r` | 1 |", en)
        self.assertIn("`writer` (3)", en)
        self.assertNotIn("`late`", en.split("Agents opening pull requests (last")[1].split(".")[0])

    def test_errors_are_reported_not_raised(self):
        s = scan.scan_repo(FakeGH("o/r", fail=True), WINDOW)
        self.assertIn("403", s.error)
        self.assertIn("Could not scan", scan.render([s], 90, "en", today=NOW))

    def test_list_repos_filters(self):
        class G:
            def __init__(self, repo):
                pass

            def _request(self, method, path, params=None, **k):
                if path.startswith("/orgs/"):
                    raise APIError("404")
                if path == "/user/repos" and params.get("page") == 1:
                    return [{"full_name": "me/a", "owner": {"login": "me"}},
                            {"full_name": "me/old", "owner": {"login": "me"}, "archived": True},
                            {"full_name": "me/f", "owner": {"login": "me"}, "fork": True},
                            {"full_name": "other/b", "owner": {"login": "other"}}]
                return []
        self.assertEqual(scan.list_repos(G, "me"), ["me/a"])
        self.assertEqual(scan.list_repos(G, "me", include_archived=True, include_forks=True), ["me/a", "me/f", "me/old"])


if __name__ == "__main__":
    unittest.main()
