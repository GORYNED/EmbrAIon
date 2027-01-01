from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import yaml

from embraion.check import planned_checks
from embraion.claude_guard import guard
from embraion.claude_hooks import managed_hooks
from embraion.cli import main
from embraion.common import read_json, read_yaml, write_yaml, yaml_error_text
from embraion.host_files import edited_host_files, edited_message, installed_host_files, leftover_scoped_message, outdated_host_files, relocated_records_message
from embraion.project import init_project, install, update_project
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
                self.assertIn(f"GitHub Copilot files are out of date ({rows[0]['paths'][0]}). Run: " + rows[0]["command"],
                              self.run_cli(command)[1])
        self.assertEqual(0, self.run_cli(*rows[0]["command"].split()[1:])[0])
        self.assertEqual([], outdated_host_files(self.project))

    def test_partial_and_merged_selections_are_kept_in_the_command(self) -> None:
        install("codex", self.project, components=["config", "agents"], config_mode="merge")
        self.assertEqual("embraion install --host codex --destination . --component config --component agents "
                         "--config-mode merge", installed_host_files(self.project)[0]["command"])

    def test_the_policy_selection_does_not_hide_other_installed_files(self) -> None:
        path = self.project / ".embraion/policy.yaml"
        policy = read_yaml(path)
        policy["projection"] = {"copilot": {"components": ["skills"]},
                                "claude-code": {"components": ["agents", "skills"]}}
        write_yaml(path, policy)
        for host in ("copilot", "claude-code"):
            install(host, self.project)
        self.assertEqual([], outdated_host_files(self.project))
        agent = next((self.project / ".github/agents").iterdir()).relative_to(self.project).as_posix()
        self.make_older("copilot", agent)
        policy["sources"]["protected"] = ["migrations/**"]
        write_yaml(path, policy)
        rows = {row["host"]: row for row in outdated_host_files(self.project)}
        self.assertEqual(["agents", "skills"], rows["copilot"]["components"])
        self.assertEqual(["agents", "skills", "permissions"], rows["claude-code"]["components"])
        code, output = self.run_cli("check")
        self.assertEqual(1, code)
        for host in rows:
            self.assertIn(f"FAIL  projection-{host}", output)
        for row in rows.values():
            self.assertEqual(0, self.run_cli(*row["command"].split()[1:])[0])
        self.assertEqual([], outdated_host_files(self.project))

    def test_a_merged_codex_config_stays_merged_whatever_the_policy_declares(self) -> None:
        install("codex", self.project, config_mode="merge")
        path = self.project / ".embraion/policy.yaml"
        policy = read_yaml(path)
        policy["projection"] = {"codex": {"components": ["config"], "config-mode": "replace"}}
        write_yaml(path, policy)
        self.assertIn("--config-mode merge", installed_host_files(self.project)[0]["command"])
        self.assertEqual([], outdated_host_files(self.project))

    def test_removed_scoped_assignments_do_not_hide_the_other_files(self) -> None:
        install("claude-code", self.project)
        path = self.project / ".embraion/state/projections/claude-code/root.json"
        record = read_json(path)
        record["managed-components"] += ["scoped-agents", "hooks"]
        path.write_text(json.dumps(record), encoding="utf-8")
        self.make_older("claude-code", ".claude/skills/review/SKILL.md")
        self.assertEqual(["embraion install --host claude-code --destination ."],
                         [row["command"] for row in outdated_host_files(self.project)])

    def test_hand_edits_fail_check_and_warn_in_doctor_without_declared_components(self) -> None:
        cases = {"claude-code": ".claude/rules/embraion-core.md", "copilot": ".github/skills/review/SKILL.md",
                 "codex": ".codex/agents/reviewer.toml"}
        for host, relative in cases.items():
            install(host, self.project)
            with (self.project / relative).open("a", encoding="utf-8") as stream:
                stream.write("hand edit\n")
        # A fresh checkout, as in CI, has no installation record.
        for record in ("local record", "no record"):
            if record == "no record":
                shutil.rmtree(self.project / ".embraion/state")
            for host, relative in cases.items():
                with self.subTest(record=record, host=host):
                    row = {item["host"]: item for item in edited_host_files(self.project)}[host]
                    self.assertEqual([relative], row["paths"])
                    self.assertTrue(row["command"].endswith("--force"))
                    code, output = self.run_cli("check")
                    self.assertEqual(1, code)
                    self.assertIn(f"FAIL  projection-{host}", output)
                    self.assertIn(relative, output)
                    self.assertIn(row["command"], output)
                    self.assertIn(row["command"], self.run_cli("doctor")[1])
        for row in edited_host_files(self.project):
            self.assertEqual(0, self.run_cli(*row["command"].split()[1:])[0])
        self.assertEqual([], edited_host_files(self.project))

    def test_own_files_and_line_endings_are_not_hand_edits(self) -> None:
        own = self.project / ".claude/skills/review/SKILL.md"
        own.parent.mkdir(parents=True)
        own.write_text("the project's own skill\n", encoding="utf-8")
        self.assertEqual([], edited_host_files(self.project))
        own.unlink()
        install("claude-code", self.project)
        own.write_bytes(own.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual([], edited_host_files(self.project))
        shutil.rmtree(self.project / ".embraion/state")
        self.assertEqual([], edited_host_files(self.project))

    def test_an_edited_file_that_is_no_longer_generated_is_to_be_deleted(self) -> None:
        install("copilot", self.project)
        old = self.project / ".github/skills/old-skill/SKILL.md"
        old.parent.mkdir()
        old.write_bytes(b"retired\r\n")
        path = self.project / ".embraion/state/projections/copilot/root.json"
        record = read_json(path)
        record["files"][".github/skills/old-skill/SKILL.md"] = hashlib.sha256(old.read_bytes()).hexdigest()
        path.write_text(json.dumps(record), encoding="utf-8")
        self.assertEqual([], edited_host_files(self.project))
        old.write_text("changed\n", encoding="utf-8")
        code, output = self.run_cli("check")
        self.assertEqual(1, code)
        self.assertIn("Delete these after the review, they are no longer generated: .github/skills/old-skill/SKILL.md",
                      output)

    def test_the_commands_for_an_edited_skill_of_a_merged_codex_install_work(self) -> None:
        install("codex", self.project, config_mode="merge")
        skill = self.project / ".agents/skills/review/SKILL.md"
        skill.write_text("changed\n", encoding="utf-8")
        row = edited_host_files(self.project)[0]
        self.assertNotIn("--config-mode", row["command"])
        # `projection diff` exits 1 while files differ, and restoring exits 0.
        for command, code in ((row["diff-command"], 1), (row["command"], 0)):
            self.assertIn(command, edited_message(row))
            self.assertEqual(code, self.run_cli(*command.split()[1:])[0], command)
        self.assertEqual([], edited_host_files(self.project))

    def test_a_damaged_codex_block_gets_no_command_that_cannot_work(self) -> None:
        install("codex", self.project, config_mode="merge")
        config = self.project / ".codex/config.toml"
        config.write_text(config.read_text(encoding="utf-8").replace("# <<< EmbrAIon managed: orchestration", ""),
                          encoding="utf-8")
        message = edited_message(edited_host_files(self.project)[0])
        self.assertIn("fix it by hand", message)
        self.assertNotIn("To restore them", message)

    def test_an_outdated_merged_codex_config_is_not_an_edit(self) -> None:
        install("codex", self.project, config_mode="merge")
        config = self.project / ".codex/config.toml"
        config.write_text(config.read_text(encoding="utf-8").replace("EmbrAIon", "EmbrAIon ", 2).replace(
            "EmbrAIon  managed", "EmbrAIon managed"), encoding="utf-8")
        path = self.project / ".embraion/state/projections/codex/root.json"
        record = read_json(path)
        record["files"][".codex/config.toml"] = hashlib.sha256(config.read_bytes()).hexdigest()
        path.write_text(json.dumps(record), encoding="utf-8")
        self.assertEqual([], edited_host_files(self.project))

    def test_check_names_an_edited_file_beside_outdated_ones(self) -> None:
        install("copilot", self.project)
        (self.project / ".github/skills/review/SKILL.md").write_text("changed\n", encoding="utf-8")
        (self.project / ".github/skills/debugging/SKILL.md").unlink()
        code, output = self.run_cli("check")
        self.assertEqual(1, code)
        self.assertIn("FAIL  projection-copilot:edited", output)
        self.assertIn("files were changed by hand: .github/skills/review/SKILL.md", output)

    def test_a_restore_command_warns_about_unrecorded_files_it_replaces(self) -> None:
        install("copilot", self.project)
        path = self.project / ".embraion/state/projections/copilot/root.json"
        record = read_json(path)
        del record["files"][".github/skills/debugging/SKILL.md"]
        path.write_text(json.dumps(record), encoding="utf-8")
        for name in ("debugging", "review"):
            (self.project / f".github/skills/{name}/SKILL.md").write_text("own\n", encoding="utf-8")
        row = edited_host_files(self.project)[0]
        self.assertEqual([".github/skills/review/SKILL.md"], row["paths"])
        self.assertIn("did not record: .github/skills/debugging/SKILL.md", edited_message(row))

    def test_a_merged_codex_config_fails_only_for_an_edited_managed_block(self) -> None:
        config = self.project / ".codex/config.toml"
        config.parent.mkdir(parents=True)
        config.write_text('model = "example-model"\n', encoding="utf-8")
        install("codex", self.project, config_mode="merge")
        shutil.rmtree(self.project / ".embraion/state")
        self.assertEqual([], edited_host_files(self.project))
        text = config.read_text(encoding="utf-8")
        config.write_text(text.replace("# >>> EmbrAIon managed: orchestration",
                                       "# >>> EmbrAIon managed: orchestration\nhand edit"), encoding="utf-8")
        rows = edited_host_files(self.project)
        self.assertEqual([".codex/config.toml"], rows[0]["paths"])
        self.assertIn("--config-mode merge", rows[0]["command"])
        self.assertEqual(0, self.run_cli(*rows[0]["command"].split()[1:])[0])
        self.assertEqual([], edited_host_files(self.project))
        self.assertIn('model = "example-model"', config.read_text(encoding="utf-8"))

    def declare(self, host: str, **values: object) -> None:
        path = self.project / ".embraion/policy.yaml"
        policy = read_yaml(path)
        policy["projection"] = {host: values}
        write_yaml(path, policy)

    def test_check_names_the_setting_for_a_merged_codex_config(self) -> None:
        config = self.project / ".codex/config.toml"
        config.parent.mkdir(parents=True)
        config.write_text('model = "example-model"\n', encoding="utf-8")
        install("codex", self.project, config_mode="merge")
        setting = "Set projection.codex.config-mode to merge in .embraion/policy.yaml."
        for values in ({"components": ["config"], "config-mode": "replace"}, {"components": ["config"]}):
            with self.subTest(values=values):
                self.declare("codex", **values)
                code, output = self.run_cli("check")
                self.assertEqual(1, code)
                self.assertIn(setting, output)
                self.assertNotIn("Other files differ too", output)
        # Another differing file is not hidden behind the setting.
        self.declare("codex", components=["config", "skills"])
        (self.project / ".agents/skills/review/SKILL.md").write_text("edited\n", encoding="utf-8")
        self.assertIn("Other files differ too: embraion projection diff --host codex", self.run_cli("check")[1])
        # A clean clone and CI have no installation record.
        self.declare("codex", components=["config"])
        (self.project / ".embraion/state/projections/codex/root.json").unlink()
        self.assertIn(setting, self.run_cli("check")[1])
        self.declare("codex", components=["config"], **{"config-mode": "merge"})
        output = self.run_cli("check")[1]
        self.assertIn("PASS  projection-codex", output)
        self.assertNotIn(setting, output)

    def test_an_edited_replaced_codex_config_does_not_suggest_merge(self) -> None:
        install("codex", self.project)
        self.declare("codex", components=["config"])
        config = self.project / ".codex/config.toml"
        config.write_text(config.read_text(encoding="utf-8").replace("= 3", "= 4"), encoding="utf-8")
        code, output = self.run_cli("check")
        self.assertEqual(1, code)
        self.assertNotIn("config-mode to merge", output)

    def test_a_broken_agents_file_fails_only_its_check(self) -> None:
        install("codex", self.project)
        self.declare("codex", components=["config", "agents"])
        (self.project / ".embraion/agents.yaml").write_text("a: [unclosed\n", encoding="utf-8")
        for recorded in (True, False):
            with self.subTest(recorded=recorded):
                if not recorded:
                    (self.project / ".embraion/state/projections/codex/root.json").unlink()
                code, output = self.run_cli("check")
                self.assertEqual(1, code)
                self.assertIn("FAIL  projection-codex", output)
                self.assertIn("security", output)

    def test_check_does_not_suggest_merge_when_merge_would_conflict(self) -> None:
        install("codex", self.project, config_mode="merge")
        self.declare("codex", components=["config"])
        (self.project / ".codex/config.toml").write_text("not toml [\n", encoding="utf-8")
        code, output = self.run_cli("check")
        self.assertEqual(1, code)
        self.assertNotIn("config-mode to merge", output)

    def test_check_names_a_host_that_cannot_be_compared_through_an_undeclared_component(self) -> None:
        from embraion.project import projection_plan

        install("copilot", self.project)
        self.declare("copilot", components=["skills"])

        def broken(host, destination, *, components=None, config_mode="replace"):
            if "agents" in components:
                raise RuntimeError("broken setting")
            return projection_plan(host, destination, components=components, config_mode=config_mode)

        with patch("embraion.host_files.projection_plan", side_effect=broken):
            code, output = self.run_cli("check")
        self.assertIn("PASS  projection-copilot", output)
        self.assertIn("[WARN] GitHub Copilot files could not be compared: broken setting", output)

    def test_files_left_by_removed_scoped_assignments_are_named_until_deleted(self) -> None:
        install("claude-code", self.project)
        agent = self.project / ".claude/agents/embraion--worker.md"
        metadata = self.project / ".claude/embraion-native.json"
        settings = self.project / ".claude/settings.json"
        agent.write_text("scoped\n", encoding="utf-8")
        metadata.write_text("{}\n", encoding="utf-8")
        # An entry of the project's own without "hooks" does not hide EmbrAIon's.
        hooks = managed_hooks()
        hooks["PreToolUse"].insert(0, {"matcher": "Bash"})
        settings.write_text(json.dumps({"hooks": hooks}), encoding="utf-8")
        for command in ("status", "doctor", "check"):
            with self.subTest(command=command):
                output = self.run_cli(command)[1]
                self.assertIn("delete .claude/agents/embraion--worker.md, .claude/embraion-native.json", output)
                self.assertIn("hooks from .claude/settings.json", output)
        agent.unlink()
        metadata.unlink()
        settings.write_text("{}\n", encoding="utf-8")
        for command in ("status", "doctor", "check"):
            with self.subTest(command=command):
                self.assertNotIn("are still installed", self.run_cli(command)[1])

    def test_scoped_files_with_their_assignments_are_not_left_over(self) -> None:
        (self.project / ".claude/agents").mkdir(parents=True)
        (self.project / ".claude/agents/embraion--worker.md").write_text("scoped\n", encoding="utf-8")
        (self.project / ".embraion/claude-native.yaml").write_text("bindings: {}\n", encoding="utf-8")
        self.assertIsNone(leftover_scoped_message(self.project))

    def test_check_names_the_folder_for_its_commands(self) -> None:
        install("copilot", self.project)
        self.make_older("copilot", ".github/skills/review/SKILL.md")
        folder = self.project / "src"
        folder.mkdir()
        os.chdir(folder)
        self.addCleanup(os.chdir, self.project)
        self.assertIn(f"Run the printed commands in {self.project}.", self.run_cli("check")[1])

    def test_commands_work_outside_the_project_root(self) -> None:
        install("copilot", self.project)
        self.make_older("copilot", ".github/skills/review/SKILL.md")
        folder = self.project / "src"
        folder.mkdir()
        os.chdir(folder)
        self.addCleanup(os.chdir, self.project)
        row = outdated_host_files(self.project)[0]
        self.assertEqual(".", row["destination"])
        self.assertIn(self.project.name, row["command"])
        install(row["host"], Path(row["command"].split("--destination ")[1].strip("'\"")))
        self.assertEqual([], outdated_host_files(self.project))
        self.assertFalse((folder / ".github").exists())

    def test_a_host_that_cannot_be_planned_is_not_silently_skipped(self) -> None:
        install("codex", self.project)
        with patch("embraion.host_files.projection_plan", side_effect=RuntimeError("broken setting")):
            code, output = self.run_cli("status")
        self.assertEqual(0, code)
        self.assertIn("[WARN] Codex files could not be compared: broken setting", output)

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

    def test_routing_audit_never_suggests_replacing_a_merged_codex_config(self) -> None:
        config = self.project / ".codex/config.toml"
        config.parent.mkdir(parents=True)
        config.write_text('model = "example-model"\n', encoding="utf-8")
        install("codex", self.project, config_mode="merge")
        relative = ".agents/skills/routing-configuration/SKILL.md"
        target = self.project / relative
        self.make_older("codex", relative, target.read_text(encoding="utf-8") + "\n```yaml\nmodel: example-a\n```\n")
        reasons = {item["path"]: item["reason"]
                   for item in audit_routing_authority(self.project, paths=[target, config])}
        self.assertIn("--config-mode merge", reasons[relative])
        self.assertNotIn("embraion install", reasons.get(".codex/config.toml", ""))
        # Without the installation record the selection is unknown.
        (self.project / ".embraion/state/projections/codex/root.json").unlink()
        reasons = {item["path"]: item["reason"]
                   for item in audit_routing_authority(self.project, paths=[target, config])}
        self.assertIn("embraion projection diff", reasons[relative])
        self.assertNotIn("embraion install", " ".join(reasons.values()))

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


class SettingsAndCopyTests(_Project):
    def protect(self) -> None:
        path = self.project / ".embraion/policy.yaml"
        policy = read_yaml(path)
        policy["sources"]["protected"] = ["billing/**"]
        write_yaml(path, policy)
        install("claude-code", self.project)

    def test_unreadable_claude_settings_are_named_and_fail_check(self) -> None:
        self.protect()
        settings = self.project / ".claude/settings.json"
        original = settings.read_bytes()
        for text in ("{ not json", "<<<<<<< ours\n{}\n=======\n{}\n>>>>>>> theirs\n", "[]"):
            settings.write_text(text, encoding="utf-8")
            code, output = self.run_cli("check")
            self.assertEqual(1, code, text)
            for command_output in (output, self.run_cli("status")[1], self.run_cli("doctor")[1]):
                self.assertIn(".claude/settings.json does not hold one JSON object", command_output)
        settings.write_bytes(original)
        self.assertEqual([], outdated_host_files(self.project))

    def test_broken_settings_fail_check_whatever_is_declared_or_recorded(self) -> None:
        self.protect()
        (self.project / ".claude/settings.json").write_text("{ not json", encoding="utf-8")
        policy_path = self.project / ".embraion/policy.yaml"
        policy = read_yaml(policy_path)
        policy["projection"] = {"claude-code": {"components": ["agents", "skills"]}}
        write_yaml(policy_path, policy)
        for recorded in (True, False):
            with self.subTest(recorded=recorded):
                if not recorded:
                    (self.project / ".embraion/state/projections/claude-code/root.json").unlink()
                code, output = self.run_cli("check")
                self.assertEqual(1, code)
                self.assertIn("FAIL  projection-claude-code", output)
                self.assertIn("does not hold one JSON object", output)
                self.assertIn("does not hold one JSON object", self.run_cli("doctor")[1])
        del policy["projection"]
        write_yaml(policy_path, policy)
        self.assertEqual(1, self.run_cli("check")[0])

    def test_a_conflicting_codex_config_is_never_offered_a_forced_install(self) -> None:
        install("codex", self.project, config_mode="merge")
        policy_path = self.project / ".embraion/policy.yaml"
        policy = read_yaml(policy_path)
        policy["projection"] = {"codex": {"components": ["config"]}}
        write_yaml(policy_path, policy)
        (self.project / ".codex/config.toml").write_text("not toml [\n", encoding="utf-8")
        code, output = self.run_cli("check")
        self.assertEqual(1, code)
        self.assertIn("may hold the project's own settings", output)
        self.assertNotIn("--force", output)

    def test_a_copied_project_is_told_that_its_record_is_for_another_folder(self) -> None:
        install("copilot", self.project)
        self.assertIsNone(relocated_records_message(self.project))
        path = self.project / ".embraion/state/projections/copilot/root.json"
        record = read_json(path)
        record["destination"] = str(self.project.parent / "original-folder")
        path.write_text(json.dumps(record), encoding="utf-8")
        for command in ("status", "doctor", "check"):
            self.assertIn("belongs to another folder", self.run_cli(command)[1], command)
        self.assertIsNone(json.loads(self.run_cli("status", "--json")[1])["outdated-host-files"])
        self.assertNotIn("not compared with the pinned version", self.run_cli("status")[1])
        install("copilot", self.project)
        self.assertIsNone(relocated_records_message(self.project))


    def test_a_model_in_the_shared_claude_settings_is_explained_and_doctor_warns(self) -> None:
        install("claude-code", self.project)
        settings = self.project / ".claude/settings.json"
        settings.write_text(json.dumps({"model": "sonnet"}, indent=2), encoding="utf-8")
        for command in ("check", "doctor"):
            output = self.run_cli(command)[1]
            self.assertIn("settings.local.json", output, command)
        self.assertIn("Doctor completed with warnings.", self.run_cli("doctor")[1])

    def test_check_gives_one_next_step_for_edited_files_of_a_declared_host(self) -> None:
        install("copilot", self.project)
        self.declare_skills()
        (self.project / ".github/skills/review/SKILL.md").write_text("edited\n", encoding="utf-8")
        code, output = self.run_cli("check")
        self.assertEqual(1, code)
        self.assertIn("differ from what EmbrAIon generates: .github/skills/review/SKILL.md", output)
        doctor = self.run_cli("doctor")[1]
        self.assertIn("GitHub Copilot files differ from what EmbrAIon generates", doctor)
        self.assertIn("Doctor completed with warnings.", doctor)
        self.assertNotIn('"obsolete-owned"', output)
        command = output.split("To drop the edits, run: ")[1].splitlines()[0]
        self.assertIn("replaced 1.", self.run_cli(*command.split()[1:])[1])
        self.assertEqual(0, self.run_cli("check")[0])

    def declare_skills(self) -> None:
        path = self.project / ".embraion/policy.yaml"
        policy = read_yaml(path)
        policy["projection"] = {"copilot": {"components": ["agents", "skills"]}}
        write_yaml(path, policy)


class BrokenYamlTests(_Project):
    """Broken project files give one readable error that names the file and line."""

    def test_commands_name_the_broken_file_and_line_without_a_traceback(self) -> None:
        cases = {
            ".embraion/policy.yaml": (["policy", "show"], ["check"],
                                       ["install", "--host", "codex", "--destination", "."]),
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

    def test_a_failed_check_does_not_quote_the_broken_file(self) -> None:
        (self.project / ".embraion/routing.yaml").write_text("secret-looking: [unclosed\n", encoding="utf-8")
        output = self.run_cli("check")[1]
        self.assertIn("routing.yaml", output)
        self.assertNotIn("secret-looking", output)

    def test_an_unreadable_character_names_the_file(self) -> None:
        path = self.project / "broken.yaml"
        path.write_text("a: \x07\n", encoding="utf-8")
        with self.assertRaises(yaml.YAMLError) as caught:
            read_yaml(path)
        self.assertIn("broken.yaml: not valid YAML", yaml_error_text(caught.exception))

    def test_a_scalar_framework_section_is_reported(self) -> None:
        (self.project / ".embraion/project.yaml").write_text("framework: text\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "Invalid framework section"):
            update_project(self.project)

    def test_claude_hooks_never_block_a_tool_call_because_of_broken_yaml(self) -> None:
        """Claude Code blocks the tool call when a hook command exits with code 2."""
        write_yaml(self.project / ".embraion/claude-native.yaml", {
            "bindings": {"worker": "worker"},
            "assignments": [{"role": "worker", "route-class": "complex",
                             "data-class": "PRIVATE", "access": "write"}]})
        events = {"guard": {"hook_event_name": "PreToolUse", "tool_name": "Read",
                            "tool_input": {"file_path": "README.md"}},
                  "observe": {"hook_event_name": "SubagentStop", "session_id": "session-1",
                              "agent_id": "agent-1", "agent_type": "worker"}}
        for name in ("policy", "routing", "deployments", "project"):
            path = self.project / f".embraion/{name}.yaml"
            original = path.read_bytes() if path.is_file() else None
            path.write_text("secret-looking: [unclosed\n", encoding="utf-8")
            for command, event in events.items():
                # A broken pin fails while the pinned version is resolved, before the command runs.
                run = main if name == "project" else (lambda argv: self.run_cli(*argv)[0])
                output = io.StringIO()
                with self.subTest(name=name, command=command), redirect_stdout(output), redirect_stderr(output), \
                        patch("sys.stdin", io.StringIO(json.dumps(event))):
                    self.assertEqual(1 if name == "project" else 0, run(["claude-native", command]))
                    self.assertNotIn("secret-looking", output.getvalue())
                    self.assertNotIn("Traceback", output.getvalue())
            path.unlink() if original is None else path.write_bytes(original)

    def test_the_guard_still_denies_a_scoped_agent_when_yaml_is_broken(self) -> None:
        write_yaml(self.project / ".embraion/claude-native.yaml", {
            "bindings": {"worker": "worker"},
            "assignments": [{"role": "worker", "route-class": "complex",
                             "data-class": "PRIVATE", "access": "write"}]})
        (self.project / ".embraion/routing.yaml").write_text("a: [unclosed\n", encoding="utf-8")
        event = {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": "README.md"}}
        self.assertEqual({}, guard(event, self.project))
        scoped = ({**event, "agent_type": "embraion--worker", "agent_id": "agent-1"},
                  {**event, "tool_name": "Agent", "tool_input": {"subagent_type": "embraion--worker"}})
        for payload in scoped:
            denied = guard(payload, self.project)
            self.assertEqual("deny", denied["hookSpecificOutput"]["permissionDecision"])
        # A broken pin fails before the guard itself runs.
        (self.project / ".embraion/project.yaml").write_text("a: [unclosed\n", encoding="utf-8")
        for payload in scoped:
            output = io.StringIO()
            with patch("sys.stdin", io.StringIO(json.dumps(payload))), redirect_stdout(output), \
                    redirect_stderr(io.StringIO()):
                self.assertEqual(0, main(["claude-native", "guard"]))
            self.assertEqual("deny", json.loads(output.getvalue())["hookSpecificOutput"]["permissionDecision"])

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
