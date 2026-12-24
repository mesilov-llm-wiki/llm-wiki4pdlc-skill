"""Checks and counters that the add-on owns; links and the glossary belong to the base kit."""
import unittest

from tests.support import PdlcCliTestCase


class DecisionLintTest(PdlcCliTestCase):
    def test_accepts_valid_decision_filename(self):
        self.write("knowledge/decisions/2026-09-valid-decision.md", "# Решение\n")

        result = self.run_cli("lint")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("0 блокирующих ошибок", result.stdout)

    def test_rejects_invalid_decision_month(self):
        self.write("knowledge/decisions/2026-13-invalid.md", "# Решение\n")

        result = self.run_cli("lint")

        self.assertEqual(result.returncode, 1)
        self.assertIn("E_DECISION_NAME", result.stdout)
        self.assertIn("knowledge/decisions/2026-13-invalid.md", result.stdout)

    def test_rejects_non_kebab_decision_filename(self):
        self.write("knowledge/decisions/Bad_Name.md", "# Решение\n")

        result = self.run_cli("lint")

        self.assertEqual(result.returncode, 1)
        self.assertIn("E_DECISION_NAME", result.stdout)

    def test_does_not_apply_decision_rule_outside_decisions(self):
        self.write("knowledge/domains/topic/Bad_Name.md", "# Знание\n")

        result = self.run_cli("lint")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class CanonicalTitleLintTest(PdlcCliTestCase):
    def test_rejects_duplicate_h1_inside_same_domain(self):
        self.write("knowledge/domains/video/one.md", "# Одинаковый заголовок\n")
        self.write("knowledge/domains/video/two.md", "#  одинаковый   заголовок \n")

        result = self.run_cli("lint")

        self.assertEqual(result.returncode, 1)
        self.assertIn("E_DOMAIN_H1_DUPLICATE", result.stdout)
        self.assertIn("knowledge/domains/video/one.md", result.stdout)
        self.assertIn("knowledge/domains/video/two.md", result.stdout)

    def test_allows_same_h1_in_different_domains(self):
        self.write("knowledge/domains/video/page.md", "# Общий заголовок\n")
        self.write("knowledge/domains/users/page.md", "# Общий заголовок\n")

        result = self.run_cli("lint")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_ignores_h1_inside_fenced_code(self):
        self.write("knowledge/domains/video/one.md", "# Первый\n\n```\n# Второй\n```\n")
        self.write("knowledge/domains/video/two.md", "# Второй\n")

        result = self.run_cli("lint")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class LintBoundaryTest(PdlcCliTestCase):
    def test_broken_link_is_left_to_the_base_kit(self):
        self.write("knowledge/source.md", "[Нет](missing.md)\n")

        result = self.run_cli("lint")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("E_LINK_MISSING", result.stdout)
        self.assertIn("bin/wiki/lint", result.stdout)

    def test_lint_and_status_reject_arguments_and_removed_fix_mode(self):
        for command, arguments in (("lint", ("--fix",)), ("lint", ("--dry-run",)), ("status", ("x",))):
            with self.subTest(command=command, arguments=arguments):
                result = self.run_cli(command, *arguments)
                self.assertEqual(result.returncode, 2)
                self.assertIn("Использование", result.stderr)

    def test_help_names_the_base_commands(self):
        result = self.run_cli("lint", "--help")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("bin/wiki/lint", result.stdout)

    def test_commands_write_nothing(self):
        self.write("knowledge/decisions/2026-09-choice.md", "# Решение\n")
        before = sorted(path.relative_to(self.root) for path in self.root.rglob("*"))

        for command in ("lint", "status"):
            self.assertEqual(self.run_cli(command).returncode, 0)

        self.assertEqual(sorted(path.relative_to(self.root) for path in self.root.rglob("*")), before)


class StatusCommandTest(PdlcCliTestCase):
    def test_prints_layer_counts_in_stable_order(self):
        self.write("knowledge/domains/video/page.md", "# Домен\n")
        self.write("knowledge/product/page.md", "# Продукт\n")
        self.write("knowledge/sales/page.md", "# Продажи\n")
        self.write("knowledge/architecture/page.md", "# Архитектура\n")
        self.write("knowledge/decisions/2026-09-choice.md", "# Решение\n")
        self.write("knowledge/inbox/idea.md", "# Идея\n")

        result = self.run_cli("status")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        labels = [
            "Доменные страницы: 1",
            "Представление architecture: 1",
            "Представление product: 1",
            "Представление sales: 1",
            "Решения: 1",
            "Страницы входящих идей: 1",
        ]
        offsets = [result.stdout.index(label) for label in labels]
        self.assertEqual(offsets, sorted(offsets))


if __name__ == "__main__":
    unittest.main()
