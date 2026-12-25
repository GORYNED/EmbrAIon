from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from embraion.check import planned_checks
from embraion.cli import main
from embraion.common import read_json, read_yaml, write_yaml
from embraion.host_files import installed_host_files, outdated_host_files
from embraion.project import init_project, install
from embraion.routing_authority import audit_routing_authority


class _Project(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name).resolve()
        init_project(self.project, name="Host files")
        previous = Path.cwd()
        os.chdir(self.project)
        self.addCleanup(os.chdir, previous)

    def run_cli(self, *argv: str) -> tuple[int, str]:
        output = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                redirect_stdout(output), redirect_stderr(output):
            code = main(list(argv))
        return code, output.getvalue()


class HostFilesTests(_Project):
    def make_older(self, host: str, relative: str, text: str = "older generated text\n") -> Path:
        """Turn one generated file into the unmodified output of an earlier version."""
        target = self.project / relative
        target.write_text(text, encoding="utf-8")
        path = self.project / f".embraion/state/projections/{host}/root.json"
        record = read_json(path)
        record["files"][relative] = hashlib.sha256(target.read_bytes()).hexdigest()
        path.write_text(json.dumps(record), encoding="utf-8")
        return target

    def test_current_and_absent_installations_are_not_reported(self) -> None:
        self.assertEqual([], outdated_host_files(self.project))
        install("codex", self.project)
        self.assertEqual(["codex"], [row["host"] for row in installed_host_files(self.project)])
        self.assertEqual([], outdated_host_files(self.project))

    def test_older_files_are_reported_until_the_named_command_runs(self) -> None:
        install("copilot", self.project)
        self.make_older("copilot", ".github/skills/review/SKILL.md")
        rows = outdated_host_files(self.project)
        self.assertEqual("embraion install --host copilot --destination .", rows[0]["command"])
        self.assertEqual(1, rows[0]["files"])
        for command in ("status", "doctor"):
            with self.subTest(command=command):
                self.assertIn("GitHub Copilot files are out of date (1). Run: " + rows[0]["command"],
                              self.run_cli(command)[1])
        self.assertEqual(0, self.run_cli(*rows[0]["command"].split()[1:])[0])
        self.assertEqual([], outdated_host_files(self.project))

    def test_partial_and_merged_selections_are_kept_in_the_command(self) -> None:
        install("codex", self.project, components=["config", "agents"], config_mode="merge")
        self.assertEqual("embraion install --host codex --destination . --component config --component agents "
                         "--config-mode merge", installed_host_files(self.project)[0]["command"])

    def test_a_path_protected_after_installation_makes_every_host_outdated(self) -> None:
        for host in ("codex", "copilot", "claude-code"):
            install(host, self.project)
        path = self.project / ".embraion/policy.yaml"
        policy = read_yaml(path)
        policy["sources"]["protected"] = ["migrations/**"]
        write_yaml(path, policy)
        rows = {row["host"]: row for row in outdated_host_files(self.project)}
        self.assertEqual({"codex", "copilot", "claude-code"}, set(rows))
        self.assertIn("permissions", rows["claude-code"]["components"])
        self.assertEqual("embraion install --host claude-code --destination .", rows["claude-code"]["command"])

    def test_obsolete_generated_files_are_removed_by_the_command(self) -> None:
        install("copilot", self.project)
        self.make_older("copilot", ".github/skills/review/SKILL.md")
        (self.project / ".github/skills/retired").mkdir()
        self.make_older("copilot", ".github/skills/retired/SKILL.md")
        command = outdated_host_files(self.project)[0]["command"]
        self.assertTrue(command.endswith("--prune"), command)
        self.assertEqual(0, self.run_cli(*command.split()[1:])[0])
        self.assertFalse((self.project / ".github/skills/retired/SKILL.md").exists())

    def test_an_edited_file_is_a_conflict_and_not_outdated(self) -> None:
        install("codex", self.project)
        (self.project / ".agents/skills/review/SKILL.md").write_text("edited\n", encoding="utf-8")
        self.assertEqual([], outdated_host_files(self.project))

    def test_check_fails_with_the_command_for_an_undeclared_outdated_host(self) -> None:
        install("copilot", self.project)
        self.assertNotIn("projection-copilot", [item["id"] for item in planned_checks(self.project)])
        self.make_older("copilot", ".github/skills/review/SKILL.md")
        code, output = self.run_cli("check")
        self.assertEqual(1, code)
        self.assertIn("FAIL  projection-copilot", output)
        self.assertIn("Run: embraion install --host copilot --destination .", output)

    def test_a_declared_outdated_host_is_checked_once(self) -> None:
        path = self.project / ".embraion/policy.yaml"
        policy = read_yaml(path)
        policy["projection"] = {"copilot": {"components": ["agents", "skills"]}}
        write_yaml(path, policy)
        install("copilot", self.project)
        self.make_older("copilot", ".github/skills/review/SKILL.md")
        checks = [item for item in planned_checks(self.project) if item["id"].startswith("projection-")]
        self.assertEqual(1, len(checks))
        self.assertIn("embraion install", checks[0]["hint"])
        self.assertNotIn("edited file", checks[0]["hint"])
        (self.project / ".github/skills/planning/SKILL.md").write_text("edited\n", encoding="utf-8")
        hint = next(item["hint"] for item in planned_checks(self.project) if item["id"] == "projection-copilot")
        self.assertIn("review 1 edited file(s): embraion projection diff --host copilot --destination .", hint)

    def test_routing_audit_explains_a_differing_generated_file_and_still_fails(self) -> None:
        install("codex", self.project)
        relative = ".agents/skills/routing-configuration/SKILL.md"
        target = self.project / relative
        text = target.read_text(encoding="utf-8") + "\n```yaml\nmodel: example-a\nmodel: example-b\n```\n"
        self.make_older("codex", relative, text)
        findings = audit_routing_authority(self.project, paths=[target])
        self.assertEqual(1, len(findings))
        self.assertIn("embraion install --host codex", findings[0]["reason"])
        manual = self.project / "notes.md"
        manual.write_text("```yaml\nmodel: example-a\n```\n", encoding="utf-8")
        self.assertEqual("duplicate concrete routing fact",
                         audit_routing_authority(self.project, paths=[manual])[0]["reason"])

    def test_update_lists_the_reinstall_commands(self) -> None:
        from embraion import __version__

        install("copilot", self.project)
        self.make_older("copilot", ".github/skills/review/SKILL.md")
        lock = type("Lock", (), {"release": "r", "asset": "a", "digest": "d"})()
        for current, expected in ((__version__, f"Framework version: {__version__} (unchanged)"),
                                  ("99.0.0", f"Updated framework version: {__version__} -> 99.0.0")):
            with self.subTest(current=current), \
                    patch("embraion.cli.update_project", return_value=(__version__, current)), \
                    patch("embraion.cli.read_project_artifact_lock", return_value=lock):
                code, output = self.run_cli("update")
            self.assertEqual(0, code)
            self.assertIn(expected, output)
            self.assertIn("- embraion install --host copilot --destination .", output)


class BrokenYamlTests(_Project):
    """Broken project files give one readable error that names the file and line."""

    def test_commands_name_the_broken_file_and_line_without_a_traceback(self) -> None:
        cases = {
            ".embraion/policy.yaml": (["policy", "show"], ["check"]),
            ".embraion/validation.yaml": (["validation", "list"], ["validation", "run", "fast"]),
        }
        for name, commands in cases.items():
            path = self.project / name
            original = path.read_text(encoding="utf-8")
            path.write_text("schema-version: 1\nsecret-looking: [unclosed\n", encoding="utf-8")
            for command in commands:
                with self.subTest(name=name, command=command):
                    code, output = self.run_cli(*command)
                    self.assertEqual(2, code)
                    self.assertIn(Path(name).name + ", line ", output)
                    self.assertIn("not valid YAML", output)
                    self.assertNotIn("secret-looking", output)
            path.write_text(original, encoding="utf-8")

    def test_a_broken_manifest_is_named_while_the_pinned_version_is_resolved(self) -> None:
        (self.project / ".embraion/project.yaml").write_text("a: [unclosed\n", encoding="utf-8")
        output = io.StringIO()
        with redirect_stderr(output):
            self.assertEqual(2, main(["check"]))
        self.assertIn("project.yaml, line ", output.getvalue())

    def test_status_still_works_with_a_broken_policy(self) -> None:
        (self.project / ".embraion/policy.yaml").write_text("a: [unclosed\n", encoding="utf-8")
        code, output = self.run_cli("status", "--json")
        self.assertEqual(0, code)
        self.assertIsNone(json.loads(output)["outdated-host-files"])

    def test_doctor_reports_an_unreadable_file_as_an_error(self) -> None:
        (self.project / ".embraion/validation.yaml").write_text("a: [unclosed\n", encoding="utf-8")
        code, output = self.run_cli("doctor")
        self.assertEqual(1, code)
        self.assertIn("[ERROR] .embraion/validation.yaml: File is not valid YAML", output)


if __name__ == "__main__":
    unittest.main()
