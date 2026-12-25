"""Protected paths must reach every host, not only .embraion/policy.yaml."""

from __future__ import annotations

import io
import json
import tempfile
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from embraion.cli import _project_setup_state, main
from embraion.common import framework_root, read_json, read_yaml, write_json, write_yaml
from embraion.policy import path_matches
from embraion.project import (
    CLAUDE_CORE_RULES, CLAUDE_SETTINGS, COPILOT_CORE_RULES, _projection_state_path, init_project, install,
    projection_is_verified, projection_plan,
)
from embraion.protected_paths import GUARD_FILES, SHELL_GUARD_HOOK, claude_edit_rules, protected_patterns

GUARDS = [f"Edit(/{path})" for path in GUARD_FILES]


class ProtectedPathsTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name).resolve()
        init_project(self.project, name="Consumer")
        self.settings = self.project / CLAUDE_SETTINGS

    def protect(self, *patterns: str) -> None:
        path = self.project / ".embraion/policy.yaml"
        policy = read_yaml(path)
        policy["sources"]["protected"] = list(patterns)
        write_yaml(path, policy)

    def ask(self) -> list[str]:
        return json.loads(self.settings.read_text(encoding="utf-8"))["permissions"]["ask"]

    def ledger(self) -> dict:
        return read_json(_projection_state_path(self.project, "claude-code"))

    def test_every_host_loads_the_protected_paths_at_startup(self) -> None:
        self.protect("billing/**")
        for host in ("claude-code", "codex", "copilot"):
            install(host, self.project)
        config = tomllib.loads((self.project / ".codex/config.toml").read_text(encoding="utf-8"))
        texts = {
            "claude-code": (self.project / CLAUDE_CORE_RULES).read_text(encoding="utf-8"),
            "copilot": (self.project / COPILOT_CORE_RULES).read_text(encoding="utf-8"),
            "codex": config["developer_instructions"],
        }
        for host, text in texts.items():
            with self.subTest(host=host):
                self.assertIn("## Protected paths", text)
                self.assertIn("- `billing/**`", text)
                self.assertIn("embraion enforcement check --local", text)

    def test_codex_writers_get_the_paths_and_readers_do_not(self) -> None:
        self.protect("billing/**")
        install("codex", self.project)
        for path in (self.project / ".codex/agents").glob("*.toml"):
            profile = tomllib.loads(path.read_text(encoding="utf-8"))
            with self.subTest(agent=path.stem):
                self.assertEqual(profile["sandbox_mode"] == "workspace-write",
                                 "`billing/**`" in profile["developer_instructions"])

    def test_output_is_unchanged_without_protected_paths(self) -> None:
        install("claude-code", self.project)
        self.assertNotIn("Protected paths", (self.project / CLAUDE_CORE_RULES).read_text(encoding="utf-8"))
        self.assertFalse(self.settings.exists())
        self.assertNotIn("managed-permissions", self.ledger())
        self.assertNotIn("permissions", self.ledger()["managed-components"])

    def test_claude_asks_before_protected_edits_and_keeps_user_settings(self) -> None:
        user = {"env": {"KEEP": "1"}, "permissions": {"allow": ["Edit"], "deny": ["Read(.env)"],
                                                       "ask": ["Bash(git push *)"]}}
        write_json(self.settings, user)
        self.protect("billing/**")
        self.assertEqual([CLAUDE_SETTINGS], [item for item in projection_plan(
            "claude-code", self.project)["update"]])
        install("claude-code", self.project)
        self.assertEqual(["Bash(git push *)", "Edit(/billing/**)", *GUARDS], self.ask())
        installed = json.loads(self.settings.read_text(encoding="utf-8"))
        self.assertEqual(user["env"], installed["env"])
        self.assertEqual(user["permissions"]["allow"], installed["permissions"]["allow"])
        self.assertEqual(user["permissions"]["deny"], installed["permissions"]["deny"])
        self.assertEqual({"PreToolUse": [SHELL_GUARD_HOOK]}, installed["hooks"])
        before = self.settings.read_bytes()
        install("claude-code", self.project)
        self.assertEqual(before, self.settings.read_bytes())

    def test_missing_rule_is_drift_even_without_a_ledger(self) -> None:
        self.protect("billing/**")
        install("claude-code", self.project)
        self.assertTrue(projection_is_verified(projection_plan("claude-code", self.project)))
        _projection_state_path(self.project, "claude-code").unlink()
        self.assertTrue(projection_is_verified(projection_plan("claude-code", self.project)))
        write_json(self.settings, {"permissions": {"ask": GUARDS}})
        self.assertFalse(projection_is_verified(projection_plan("claude-code", self.project)))

    def test_unprotecting_removes_only_recorded_rules_and_never_prunes_settings(self) -> None:
        self.protect("billing/**", "LICENSE")
        write_json(self.settings, {"permissions": {"ask": ["Edit(/mine/**)"]}})
        install("claude-code", self.project)
        self.protect("LICENSE")
        install("claude-code", self.project, prune=True)
        self.assertEqual(["Edit(/mine/**)", "Edit(/LICENSE)", *GUARDS], self.ask())
        self.protect()
        self.assertFalse(projection_is_verified(projection_plan("claude-code", self.project)))
        install("claude-code", self.project, prune=True)
        self.assertEqual(["Edit(/mine/**)"], self.ask())
        self.assertNotIn(CLAUDE_SETTINGS, self.ledger()["files"])
        self.assertNotIn("managed-permissions", self.ledger())
        self.assertTrue(projection_is_verified(projection_plan("claude-code", self.project)))

    def test_retired_rules_do_not_create_a_settings_file(self) -> None:
        self.protect("billing/**")
        install("claude-code", self.project)
        self.settings.unlink()
        self.protect()
        install("claude-code", self.project)
        self.assertFalse(self.settings.exists())

    def test_rules_do_not_mark_hooks_as_installed(self) -> None:
        self.protect("billing/**")
        install("claude-code", self.project)
        ledger = self.ledger()
        self.assertIn("permissions", ledger["managed-components"])
        self.assertNotIn("hooks", ledger["managed-components"])
        self.assertNotIn("managed-hooks", ledger)
        self.assertNotIn(CLAUDE_SETTINGS, ledger["files"])

    def test_explicit_components_leave_existing_rules_alone(self) -> None:
        self.protect("billing/**")
        install("claude-code", self.project)
        before = self.settings.read_bytes()
        install("claude-code", self.project, components=["agents", "skills"])
        self.assertEqual(before, self.settings.read_bytes())
        self.assertEqual(["Edit(/billing/**)", *GUARDS], self.ledger()["managed-permissions"])

    def test_malformed_settings_are_a_conflict_and_stay_untouched(self) -> None:
        self.protect("billing/**")
        self.settings.parent.mkdir(parents=True, exist_ok=True)
        for content in ("{broken", "[]", '{"permissions": []}', '{"permissions": {"ask": "Edit"}}'):
            with self.subTest(content=content):
                self.settings.write_text(content, encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "Settings were preserved"):
                    install("claude-code", self.project, force=True)
                self.assertEqual(content, self.settings.read_text(encoding="utf-8"))

    def test_rules_belong_only_to_the_project_root(self) -> None:
        self.protect("billing/**")
        nested = self.project / "vendor/copy"
        nested.mkdir(parents=True)
        install("claude-code", nested)
        self.assertFalse((nested / CLAUDE_SETTINGS).exists())
        with self.assertRaisesRegex(RuntimeError, "project root"):
            install("claude-code", nested, components=["permissions"])

    def test_invalid_protected_list_fails_closed(self) -> None:
        path = self.project / ".embraion/policy.yaml"
        policy = read_yaml(path)
        policy["sources"]["protected"] = "billing/**"
        write_yaml(path, policy)
        with self.assertRaisesRegex(RuntimeError, "sources.protected"):
            protected_patterns(self.project)

    def test_an_unreadable_policy_stops_the_installation_and_keeps_the_protection(self) -> None:
        self.protect("billing/**")
        install("claude-code", self.project)
        settings = self.settings.read_bytes()
        for content, message in (("- x\n", "expected a mapping"), ("", "expected a mapping"),
                                 ("a: [unclosed\n", "policy.yaml")):
            with self.subTest(content=content):
                (self.project / ".embraion/policy.yaml").write_text(content, encoding="utf-8")
                output = io.StringIO()
                with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                        redirect_stdout(output), redirect_stderr(output):
                    self.assertEqual(2, main(["install", "--host", "claude-code", "--destination", str(self.project)]))
                self.assertIn(message, output.getvalue())
                self.assertEqual(settings, self.settings.read_bytes())


class ClaudeRuleTranslationTests(unittest.TestCase):
    def test_wildcards_that_cross_folders_are_widened(self) -> None:
        cases = {
            "billing/**": ["billing/**"],
            "./LICENSE": ["LICENSE"],
            "*.sql": ["**/*.sql"],
            "src/*.py": ["src/**/*.py"],
            "assets*/raw": ["assets*/**/raw"],
            "app/(auth)/**": ["app/(auth)/**"],
            "db/v*-final.sql": ["db/v*-final.sql", "db/v*/**/*-final.sql"],
            "db/a*b*c*d*e": ["db/**"],
            "/billing/": ["billing"],
            "db?x": ["db*x", "db*/**/*x"],
            "db/a[!0-9]b": ["db/a*b", "db/a*/**/*b"],
            "db/v[0-9]": ["db/v[0-9]"],
        }
        for pattern, expected in cases.items():
            with self.subTest(pattern=pattern):
                self.assertEqual([*(f"Edit(/{item})" for item in expected), *GUARDS],
                                 claude_edit_rules([pattern]))

    def test_the_policy_really_lets_a_wildcard_cross_folders(self) -> None:
        # The widening above exists only because of this policy behavior.
        for path, pattern in (("a/b.sql", "*.sql"), ("src/a/b.py", "src/*.py"),
                              ("db/v1/x-final.sql", "db/v*-final.sql"), ("assets1/x/raw", "assets*/raw"),
                              ("db/x", "db?x"), ("db/a/b", "db/a[!0-9]b")):
            with self.subTest(pattern=pattern):
                self.assertTrue(path_matches(path, [pattern]))


class ProjectSetupHintTests(unittest.TestCase):
    def install(self, project: Path, host: str) -> str:
        output = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                redirect_stdout(output), redirect_stderr(output):
            self.assertEqual(0, main(["install", "--host", host, "--destination", str(project)]))
        return output.getvalue()

    def doctor(self, project: Path, code: int = 0) -> str:
        output = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                patch("embraion.cli.find_project_root", return_value=project), redirect_stdout(output):
            self.assertEqual(code, main(["doctor"]))
        return output.getvalue()

    def test_install_and_doctor_report_unfinished_setup_until_the_project_is_configured(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary).resolve()
            init_project(project, name="Consumer")
            for host in ("claude-code", "codex", "copilot"):
                with self.subTest(host=host):
                    text = self.install(project, host)
                    self.assertIn("Project setup: not finished", text)
                    skill = text.split("procedure: ", 1)[1].splitlines()[0]
                    self.assertTrue(Path(skill).is_file(), skill)
            before = self.doctor(project)
            self.assertIn("[TODO] Project setup: not finished", before)
            self.assertNotIn("Everything looks good.", before)
            path = project / ".embraion/validation.yaml"
            validation = read_yaml(path)
            validation["profiles"]["fast"] = ["python -m unittest"]
            write_yaml(path, validation)
            self.assertNotIn("not finished", self.install(project, "claude-code"))
            self.assertIn("Everything looks good.", self.doctor(project))

    def test_unreadable_or_missing_configuration_is_reported_and_never_crashes(self) -> None:
        cases = ((".embraion/knowledge.yaml", "a: [unclosed\n"), (".embraion/validation.yaml", "a: [unclosed\n"),
                 (".embraion/knowledge.yaml", "slots: 5\n"))
        for name, content in cases:
            with self.subTest(name=name, content=content), tempfile.TemporaryDirectory() as temporary:
                project = Path(temporary).resolve()
                init_project(project, name="Consumer")
                (project / name).write_text(content, encoding="utf-8")
                self.assertNotIn("Project setup", self.install(project, "claude-code"))
                self.assertEqual("unknown", _project_setup_state(project))
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary).resolve()
            self.assertEqual("not-installed", _project_setup_state(project))
            text = self.doctor(project)
            self.assertIn("EmbrAIon is not installed in this project", text)
            self.assertNotIn("Everything looks good.", text)

    def test_doctor_reports_malformed_configuration_instead_of_crashing(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary).resolve()
            init_project(project, name="Consumer")
            (project / ".embraion/validation.yaml").write_text("a: [unclosed\n", encoding="utf-8")
            text = self.doctor(project, code=1)
            self.assertIn("[ERROR] .embraion/validation.yaml", text)
            self.assertIn("Project setup: unknown", text)
            self.assertNotIn("Everything looks good.", text)

    def test_public_setup_page_sends_an_agent_to_the_bootstrap_procedure(self) -> None:
        for name in ("README.md", "README.ru.md", "docs/getting-started/first-project.md",
                     "docs/getting-started/first-project.ru.md", "docs/getting-started/installation.md",
                     "docs/getting-started/installation.ru.md"):
            with self.subTest(page=name):
                self.assertIn("project-bootstrap/SKILL.md",
                              (framework_root() / name).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
