"""Scenario tests for the Kefil risk engine.

Each scenario asserts one decision and one rating. The expected numbers can be
reproduced by hand from docs/RISK-ENGINE.md. Standard library only:
    python -m unittest discover -s tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from risk_engine import (  # noqa: E402
    ChannelHistory, PullRequestChange, beta_cdf, beta_ppf, evaluate_pr,
    exposure, jeffreys, path_class, rate_channel, rating_for,
)


class TestStatistics(unittest.TestCase):
    def test_beta_ppf_inverts_cdf(self):
        for a, b in [(0.5, 0.5), (1.5, 39.5), (12.5, 28.5), (2.5, 900.5)]:
            q = beta_ppf(0.95, a, b)
            self.assertAlmostEqual(beta_cdf(q, a, b), 0.95, places=10)

    def test_jeffreys_known_values(self):
        # Reference values computed independently with scipy.stats.beta.
        est = jeffreys(1, 40)
        self.assertAlmostEqual(est.mean, 1.5 / 41, places=12)
        self.assertAlmostEqual(est.upper95, 0.0936, places=4)
        self.assertAlmostEqual(jeffreys(0, 0).upper95, 0.9938, places=4)

    def test_zero_events_is_not_zero_risk(self):
        est = jeffreys(0, 100)
        self.assertGreater(est.upper95, 0.018)

    def test_invalid_counts(self):
        with self.assertRaises(ValueError):
            ChannelHistory(closed=10, caught=11, escaped=0)
        with self.assertRaises(ValueError):
            ChannelHistory(closed=10, caught=5, escaped=6)


class TestBuildingBlocks(unittest.TestCase):
    def test_rating_bands(self):
        self.assertEqual(rating_for(0.0199), "AAA")
        self.assertEqual(rating_for(0.02), "AA")
        self.assertEqual(rating_for(0.069), "A")
        self.assertEqual(rating_for(0.119), "BBB")
        self.assertEqual(rating_for(0.199), "BB")
        self.assertEqual(rating_for(0.319), "B")
        self.assertEqual(rating_for(0.449), "C")
        self.assertEqual(rating_for(0.45), "D")

    def test_data_quality_must_be_consistent(self):
        from risk_engine import DataQuality
        with self.assertRaises(ValueError):
            DataQuality(units_total=10)
        with self.assertRaises(ValueError):
            DataQuality(units_total=10, units_attributed=11)
        with self.assertRaises(ValueError):
            DataQuality(window_days=-1)

    def test_missing_information_never_raises_a_rating(self):
        from risk_engine import DataQuality
        h = ChannelHistory(139, 13, 2)
        change = PullRequestChange(["src/a.py", "tests/test_a.py"], 30)
        self.assertEqual(evaluate_pr(h, change).decision, "LIGHT_REVIEW")
        r = evaluate_pr(h, change, quality=DataQuality(fixes_total=5, fixes_linked=2))
        self.assertEqual((r.decision, r.rating), ("HUMAN_REVIEW_REQUIRED", "NR"))
        self.assertIn("2 of 5 fixes", r.reasons[0])

    def test_path_classes(self):
        self.assertEqual(path_class([".github/workflows/ci.yml"]), ("R4", 0.90))
        self.assertEqual(path_class(["./auth/session.py"]), ("R3", 0.70))
        self.assertEqual(path_class(["src/app.py", "README.md"]), ("R2", 0.45))
        self.assertEqual(path_class(["README.md"]), ("R1", 0.20))

    def test_r4_covers_repository_control_and_key_files(self):
        for f in [".github/CODEOWNERS", "CODEOWNERS", ".github/dependabot.yml", ".gitlab-ci.yml",
                  ".circleci/config.yml", "Jenkinsfile", ".env", ".env.local", "config/.env.production",
                  "certs/server.pem", "deploy/id_rsa", ".npmrc", "web/.npmrc", ".pypirc"]:
            with self.subTest(f=f):
                self.assertEqual(path_class([f]), ("R4", 0.90))

    def test_paths_are_normalized_before_matching(self):
        for f in [".github//workflows/x.yml", "src/../.github/workflows/x.yml", "./.github/./workflows/x.yml",
                  "/.env", ".github\\workflows\\x.yml", ".GitHub/Workflows/X.yml"]:
            with self.subTest(f=f):
                self.assertEqual(path_class([f]), ("R4", 0.90))
        self.assertEqual(path_class(["docs/../README.md"]), ("R1", 0.20))

    def test_secret_file_names_in_turkish_and_english(self):
        for f in ["config/sifre.json", "config/şifre.json", "config/ŞİFRE.json", "s\u0327ifre.json", "parola.txt",
                  "PAROLA.TXT", "ofis/parolalar.xlsx", "config/db-sifreleri.yaml", "gizli/anahtar.json",
                  "kimlik_bilgileri.json", "api-anahtarı.txt", "passwords.txt", "config/password.json", "api_key.txt",
                  "service-account.json", "keys/prod-service_account-1.json", ".htpasswd", "app/release.keystore",
                  "infra/terraform.tfstate"]:
            with self.subTest(f=f):
                self.assertEqual(path_class([f]), ("R4", 0.90))

    def test_texts_and_code_about_passwords_are_not_blocked(self):
        for f in ["src/sifre_sifirla.py", "src/reset_password.py", "docs/sifre-politikasi.md", "docs/gizlilik.md",
                  "locales/forgot-password.json", "design/tokens.json", "anahtar-kelimeler.json", "ui/password.tsx"]:
            with self.subTest(f=f):
                self.assertNotEqual(path_class([f])[0], "R4")

    def test_turkish_folders_for_sensitive_areas(self):
        for f in ["odeme/a.py", "src/ödeme/a.py", "ÖDEME/a.py", "o\u0308deme/a.py", "faturalar/a.py", "kimlik/giris.py",
                  "giriş/form.ts", "oturum/a.ts", "yetkilendirme/a.py", "veritabanı/goc.sql", "altyapı/main.tf"]:
            with self.subTest(f=f):
                self.assertEqual(path_class([f]), ("R3", 0.70))
        for f in ["kurumsal-kimlik/logo.svg", "görüş/a.txt", "yetkinlik/a.md"]:
            with self.subTest(f=f):
                self.assertEqual(path_class([f]), ("R1", 0.20))

    def test_no_test_penalty_only_for_code(self):
        docs_only = exposure(PullRequestChange(["README.md"], 10))
        code_no_test = exposure(PullRequestChange(["src/a.py"], 10))
        code_with_test = exposure(PullRequestChange(["src/a.py", "tests/test_a.py"], 10))
        self.assertAlmostEqual(code_no_test - docs_only, 0.10, places=12)
        self.assertGreater(code_with_test, docs_only)
        self.assertLess(code_with_test, code_no_test)

    def test_channel_layer_minimum_sample(self):
        self.assertFalse(rate_channel(ChannelHistory(29, 0, 0)).rated)
        self.assertTrue(rate_channel(ChannelHistory(30, 0, 0)).rated)


class TestScenarios(unittest.TestCase):
    def test_scn_01_reliable_agent_small_tested_change(self):
        r = evaluate_pr(
            ChannelHistory(closed=40, caught=1, escaped=0),
            PullRequestChange(["docs/architecture.md", "src/utils/format.py", "tests/test_format.py"], 28),
        )
        self.assertEqual((r.decision, r.rating), ("LIGHT_REVIEW", "AAA"))
        self.assertAlmostEqual(r.expected_loss, 0.0125, places=4)

    def test_scn_02_new_agent_is_not_rated_and_needs_a_human(self):
        r = evaluate_pr(
            ChannelHistory(closed=0, caught=0, escaped=0),
            PullRequestChange(["src/api/routes.py", "tests/test_routes.py"], 140),
        )
        self.assertEqual((r.decision, r.rating), ("HUMAN_REVIEW_REQUIRED", "NR"))
        self.assertIsNone(r.expected_loss)

    def test_scn_03_untested_refactor_touching_billing(self):
        r = evaluate_pr(
            ChannelHistory(closed=60, caught=6, escaped=1),
            PullRequestChange(["billing/invoice.py"] + [f"src/core/c{i}.py" for i in range(11)], 480),
        )
        self.assertEqual((r.decision, r.rating), ("STANDARD_REVIEW", "BBB"))
        self.assertEqual(r.path_class, "R3")
        self.assertAlmostEqual(r.expected_loss, 0.1117, places=4)

    def test_scn_04_weak_history_touching_auth(self):
        r = evaluate_pr(
            ChannelHistory(closed=40, caught=8, escaped=4),
            PullRequestChange(["auth/oauth.py"] + [f"src/s{i}.py" for i in range(9)], 390),
        )
        self.assertEqual((r.decision, r.rating), ("STRICT_HUMAN_GATE", "B"))
        self.assertAlmostEqual(r.expected_loss, 0.2220, places=4)

    def test_scn_05_critical_cve_blocks_regardless_of_score(self):
        r = evaluate_pr(
            ChannelHistory(closed=40, caught=4, escaped=2),
            PullRequestChange(["package.json", "migrations/004_users.sql"], 110, new_dependency_cvss=[9.8]),
        )
        self.assertEqual(r.decision, "BLOCK")
        self.assertEqual(r.rating, "BBB")  # reported, but does not decide
        self.assertTrue(any("CVSS 9.8" in reason for reason in r.reasons))

    def test_scn_06_agent_touching_workflows_is_blocked(self):
        r = evaluate_pr(
            ChannelHistory(closed=200, caught=10, escaped=1),
            PullRequestChange([".github/workflows/deploy.yml"], 12),
        )
        self.assertEqual(r.decision, "BLOCK")
        self.assertEqual(r.path_class, "R4")

    def test_no_decision_is_ever_auto_merge(self):
        decisions = {"LIGHT_REVIEW", "STANDARD_REVIEW", "STRICT_HUMAN_GATE",
                     "HUMAN_REVIEW_REQUIRED", "BLOCK"}
        for closed, caught, escaped in [(30, 0, 0), (500, 0, 0), (1000, 1, 0)]:
            r = evaluate_pr(ChannelHistory(closed, caught, escaped), PullRequestChange(["README.md"], 1))
            self.assertIn(r.decision, decisions)
            self.assertNotIn("MERGE", r.decision)


if __name__ == "__main__":
    unittest.main()
