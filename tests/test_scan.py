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


def commit(name, email="ayse@example.com", login=None, message="SECRET"):
    who = {"name": name, "email": email}
    return {"commit": {"author": who, "committer": who, "message": message},
            "author": {"login": login} if login else None, "committer": None}


class FakeGH:
    def __init__(self, repo, prs=(), fail=False, map_text=None, tree=TREE, commits=()):
        self.repo, self.prs, self.fail, self.map_text = repo, list(prs), fail, map_text
        self.tree, self.commits = tree, list(commits)

    def _request(self, method, path, params=None, payload=None, raw=False):
        if self.fail:
            raise APIError("GitHub refused the request (403)")
        if path == f"/repos/{self.repo}":
            return {"default_branch": "main"}
        if "/git/trees/" in path:
            return {"tree": [{"path": p, "type": "blob"} for p in self.tree]}
        if path == f"/repos/{self.repo}/commits":
            return self.commits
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

    def test_direct_pushes_by_an_agent_are_seen(self):
        commits = [commit("Claude", "noreply@anthropic.com"), commit("Ayse Test", message="x\n\nCo-Authored-By: Claude "
                   "Opus <noreply@anthropic.com>\n"), commit("Ayse Test"), commit("Claude Test")]
        s = scan.scan_repo(FakeGH("o/r", tree=["README.md"], commits=commits), WINDOW)
        self.assertEqual(s.commit_agents, {"Claude": 2})          # a person called Claude is not an agent
        self.assertTrue(s.agent_work)
        tr, en = (scan.render([s], 90, lang, today=NOW) for lang in ("tr", "en"))
        self.assertIn("`Claude` (2)", tr)
        self.assertIn("Bu ajanlara bağlanan bir PR görülmedi", tr)
        self.assertIn("önerecek bir dal adı ya da bot hesabı henüz görülmedi", tr)
        self.assertNotIn("Aşağıdaki öneriyi", tr)
        self.assertIn("No pull request could be tied to these agents", en)
        for text in (tr, en):
            self.assertNotIn("Ayse", text)
            self.assertNotIn("SECRET", text)
            self.assertNotIn("@", text)

    def test_commit_identities(self):
        copilot = commit("Copilot", "198982749+Copilot@users.noreply.github.com")
        bot = commit("devin-ai-integration[bot]", login="devin-ai-integration[bot]")
        generated = commit("Ayse Test", message="x\n\n\U0001F916 Generated with [Claude Code](https://claude.com/claude-code)")
        other = commit("dependabot[bot]", login="dependabot[bot]")
        self.assertEqual(scan.count_commit_agents([copilot, bot, bot, generated, other, {}]),
                         {"Devin": 2, "Claude": 1, "GitHub Copilot": 1})
        self.assertEqual(scan.count_commit_agents(None), {})

    def test_default_agent_branches_count_as_agent_work_before_they_are_mapped(self):
        prs = [pr(i, 20, f"claude/is-{i}") for i in range(12)]
        s = scan.scan_repo(FakeGH("o/r", prs, tree=["README.md"]), WINDOW)
        text = scan.render([s], 90, "tr", today=NOW)
        self.assertIn("1 tanesinde ajan izi var", text)
        self.assertIn("haritada olmayan PR'lar: `claude/` (12)", text)
        self.assertIn('"claude/": "claude"', text)
        self.assertIn("Haritası olmayan ve ajan izi bulunan depolar: `o/r`", text)

    def test_peoples_branches_are_listed_but_not_called_agent_work(self):
        prs = [pr(i, 20, f"feature/is-{i}") for i in range(5)]
        s = scan.scan_repo(FakeGH("o/r", prs, tree=["README.md"]), WINDOW)
        text = scan.render([s], 90, "tr", today=NOW)
        self.assertFalse(s.agent_work)
        self.assertIn("Hiçbir ajana bağlanamayan işler: `feature/` (5)", text)
        self.assertIn("Ajan bulunamadı", text)
        self.assertNotIn("```json", text)

    def test_no_agent_is_said_plainly(self):
        s = scan.scan_repo(FakeGH("o/r", tree=["README.md"]), WINDOW)
        tr, en = (scan.render([s], 90, lang, today=NOW) for lang in ("tr", "en"))
        self.assertIn("Ajan bulunamadı. Bu, ajan olmadığı anlamına gelmez", tr)
        self.assertNotIn("Ajan izi olan her depoda harita var", tr)
        self.assertIn("No agent was found. This does not mean there is none", en)
        self.assertNotIn("Every repository with agent work has a map", en)

    def test_unread_repositories_are_unknown_not_clean(self):
        bad = scan.scan_repo(FakeGH("o/bad", fail=True), WINDOW)
        text = scan.render([bad], 90, "tr", today=NOW)
        self.assertIn("Taranamayan depolar: `o/bad`", text)
        self.assertNotIn("Ajan bulunamadı", text)
        self.assertNotIn("Ajan izi olan her depoda harita var", text)
        good = scan.scan_repo(FakeGH("o/good", map_text="{}"), WINDOW)
        text = scan.render([bad, good], 90, "tr", today=NOW)
        self.assertIn("Ajan izi olan her depoda harita var. Taranamayan depolar: `o/bad`", text)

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
