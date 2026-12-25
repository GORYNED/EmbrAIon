from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from embraion.check import planned_checks
from embraion.cli import main
from embraion.common import read_yaml, write_yaml
from embraion.policy import check_source_classes, read_policy_config, source_data_classes
from embraion.project import init_project


class CheckTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name).resolve()
        init_project(self.project, name="Check")
        self.policy = self.project / ".embraion/policy.yaml"

    def update_policy(self, **sections: object) -> None:
        data = read_yaml(self.policy)
        data.update(sections)
        write_yaml(self.policy, data)

    def ids(self, **options: object) -> list[str]:
        return [item["id"] for item in planned_checks(self.project, **options)]

    def security_argv(self, **options: object) -> list[str]:
        return next(item["argv"] for item in planned_checks(self.project, **options) if item["id"] == "security")

    def test_project_commands_outside_the_check_are_named_as_not_run(self) -> None:
        row = planned_checks(self.project)[-1]
        self.assertIsNone(row["argv"])
        self.assertIn("no project commands are configured", row["not-run"])
        path = self.project / ".embraion/validation.yaml"
        validation = read_yaml(path)
        validation["profiles"]["fast"] = ["python -c pass"]
        write_yaml(path, validation)
        self.assertIn("Profiles with commands: fast.", planned_checks(self.project)[-1]["not-run"])
        self.update_policy(check={"validation-profiles": ["fast"]})
        self.assertNotIn("validation", self.ids())
        self.assertIn("validation-fast", self.ids())

    def test_default_project_runs_configuration_routing_and_security_checks(self) -> None:
        self.assertEqual(["validate", "routes", "routing-authority", "security", "validation"], self.ids())
        security = self.security_argv()
        self.assertEqual(["security", "scan", "--path", ".", "--fail-on", "high"], security)

    def test_declared_projections_organization_and_options_select_their_checks(self) -> None:
        self.update_policy(projection={
            "codex": {"components": ["config", "agents"], "config-mode": "merge", "strict-root": True},
            "copilot": {"components": ["skills"]},
            "claude-code": {"components": ["agents", "scoped-agents", "hooks"]},
        })
        (self.project / ".embraion/organization.yaml").write_text("{}\n", encoding="utf-8")
        checks = {item["id"]: item["argv"] for item in
                  planned_checks(self.project, base_ref="origin/main", fail_on="medium", all_files=True)}
        self.assertEqual(
            ["validate", "routes", "routing-authority", "projection-codex", "projection-copilot",
             "projection-claude-code", "claude-native", "organization", "security", "validation"],
            list(checks),
        )
        self.assertEqual(["projection", "verify", "--host", "codex", "--json", "--component", "config",
                          "--component", "agents", "--config-mode", "merge"], checks["projection-codex"])
        self.assertEqual(["claude-native", "status", "--require", "installed,hooks"], checks["claude-native"])
        self.assertEqual(["organization", "check", "--require-config", "--path", ".", "--json",
                          "--base-ref", "origin/main"], checks["organization"])
        self.assertEqual(["organization", "check", "--require-config", "--path", ".", "--json"],
                         {item["id"]: item["argv"] for item in planned_checks(self.project)}["organization"])
        self.assertEqual(["security", "scan", "--path", ".", "--fail-on", "medium", "--all-files"],
                         checks["security"])

    def test_declared_organization_modes_select_full_and_compare_checks(self) -> None:
        (self.project / ".embraion/organization.yaml").write_text("{}\n", encoding="utf-8")
        base = ["organization", "check", "--require-config", "--path", ".", "--json"]
        self.update_policy(check={"organization": ["full", "compare"]})
        checks = {item["id"]: item for item in planned_checks(self.project, base_ref="origin/main")}
        self.assertEqual(["validate", "routes", "routing-authority", "organization-full",
                          "organization-compare", "security", "validation"], list(checks))
        self.assertEqual(base, checks["organization-full"]["argv"])
        self.assertEqual(base + ["--base-ref", "origin/main"], checks["organization-compare"]["argv"])
        without_ref = {item["id"]: item for item in planned_checks(self.project)}
        self.assertEqual(base, without_ref["organization-full"]["argv"])
        self.assertIsNone(without_ref["organization-compare"]["argv"])
        self.assertEqual("needs --base-ref", without_ref["organization-compare"]["not-run"])

    def test_single_declared_organization_mode_ignores_the_base_ref_for_full(self) -> None:
        (self.project / ".embraion/organization.yaml").write_text("{}\n", encoding="utf-8")
        self.update_policy(check={"organization": ["full"]})
        checks = {item["id"]: item["argv"] for item in planned_checks(self.project, base_ref="origin/main")}
        self.assertEqual(["organization", "check", "--require-config", "--path", ".", "--json"],
                         checks["organization-full"])
        self.assertNotIn("organization-compare", checks)
        self.update_policy(check={"organization": ["compare"]})
        self.assertEqual(["validate", "routes", "routing-authority", "organization-compare", "security",
                          "validation"], self.ids())

    def test_organization_modes_are_not_planned_without_an_organization_configuration(self) -> None:
        self.update_policy(check={"organization": ["full", "compare"]})
        self.assertEqual(["validate", "routes", "routing-authority", "security", "validation"], self.ids(base_ref="origin/main"))

    def test_declared_security_options_apply_unless_flags_override_them(self) -> None:
        self.update_policy(check={"fail-on": "medium", "all-files": True})
        self.assertEqual(["security", "scan", "--path", ".", "--fail-on", "medium", "--all-files"],
                         self.security_argv())
        self.assertEqual(["security", "scan", "--path", ".", "--fail-on", "low", "--all-files"],
                         self.security_argv(fail_on="low"))
        self.assertEqual(["security", "scan", "--path", ".", "--fail-on", "medium"],
                         self.security_argv(all_files=False))

    def test_invalid_check_declaration_fails_closed(self) -> None:
        for declaration in ({"organization": []}, {"organization": ["both"]},
                            {"organization": ["full", "full"]}, {"fail-on": "severe"},
                            {"all-files": "yes"}, {"unknown": True}):
            with self.subTest(check=declaration):
                self.update_policy(check=declaration)
                with self.assertRaises(RuntimeError):
                    read_policy_config(self.project)

    def test_command_applies_declared_options_and_reports_compare_as_not_run(self) -> None:
        (self.project / ".embraion/organization.yaml").write_text("{}\n", encoding="utf-8")
        self.update_policy(check={"organization": ["full", "compare"], "fail-on": "medium", "all-files": True})
        previous = Path.cwd()
        os.chdir(self.project)
        self.addCleanup(os.chdir, previous)
        planned: list[list[str]] = []

        def fake_run(parser, argv):
            planned.append(argv)
            return 0, "ok\n"

        output = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                patch("embraion.check.run_check", side_effect=fake_run), redirect_stdout(output):
            self.assertEqual(0, main(["check"]))
        self.assertIn("NOT RUN  organization-compare", output.getvalue())
        self.assertEqual(["security", "scan", "--path", ".", "--fail-on", "medium", "--all-files"], planned[-1])
        planned.clear()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                patch("embraion.check.run_check", side_effect=fake_run), redirect_stdout(io.StringIO()):
            self.assertEqual(0, main(["check", "--fail-on", "low"]))
        self.assertEqual(["security", "scan", "--path", ".", "--fail-on", "low", "--all-files"], planned[-1])

    def test_invalid_check_declaration_fails_the_command_before_any_check_runs(self) -> None:
        self.update_policy(check={"organization": ["both"]})
        previous = Path.cwd()
        os.chdir(self.project)
        self.addCleanup(os.chdir, previous)
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                patch("embraion.check.run_check") as run, redirect_stdout(io.StringIO()), \
                patch("sys.stderr", new_callable=io.StringIO):
            self.assertEqual(2, main(["check"]))
        run.assert_not_called()

    def test_schema_severity_choices_match_the_security_scan(self) -> None:
        from embraion.common import framework_root, read_json
        from embraion.security import SEVERITY_ORDER

        schema = read_json(framework_root() / "schemas" / "policy.schema.json")
        self.assertEqual(list(SEVERITY_ORDER), schema["properties"]["check"]["properties"]["fail-on"]["enum"])

    def test_codex_config_defaults_to_replace_mode_and_hooks_alone_require_only_hooks(self) -> None:
        self.update_policy(projection={"codex": {"components": ["config"]},
                                       "claude-code": {"components": ["hooks"]}})
        checks = {item["id"]: item["argv"] for item in planned_checks(self.project)}
        self.assertEqual("replace", checks["projection-codex"][-1])
        self.assertEqual(["claude-native", "status", "--require", "hooks"], checks["claude-native"])

    def test_invalid_projection_declaration_fails_closed(self) -> None:
        for projection in ({"copilot": {"components": ["config"]}},
                           {"codex": {"config-mode": "append"}},
                           {"portable": {"components": ["bundle"]}}):
            with self.subTest(projection=projection):
                self.update_policy(projection=projection)
                with self.assertRaises(RuntimeError):
                    read_policy_config(self.project)

    def test_command_reports_every_check_and_fails_when_one_fails(self) -> None:
        previous = Path.cwd()
        os.chdir(self.project)
        self.addCleanup(os.chdir, previous)
        outcomes = {"routes": (2, "ERROR: broken routes\n")}

        def fake_run(parser, argv):
            check = {"validate": "validate", "route": "routes" if "--validate" in argv else "routing-authority",
                     "security": "security"}[argv[0]]
            return outcomes.get(check, (0, "ok\n"))

        output = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                patch("embraion.check.run_check", side_effect=fake_run), redirect_stdout(output):
            self.assertEqual(1, main(["check", "--json"]))
        report = json.loads(output.getvalue())
        self.assertFalse(report["passed"])
        self.assertEqual(["routes"], report["failed"])
        self.assertEqual(5, len(report["checks"]))
        self.assertEqual(["validation"], report["not-run"])

        outcomes.clear()
        output = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                patch("embraion.check.run_check", side_effect=fake_run), redirect_stdout(output):
            self.assertEqual(0, main(["check"]))
        self.assertIn("Check: passed (not run: validation)", output.getvalue())

    def test_decisions_check_is_reported_as_not_run_without_a_base_ref(self) -> None:
        (self.project / ".embraion/decisions.yaml").write_text("{}\n", encoding="utf-8")
        previous = Path.cwd()
        os.chdir(self.project)
        self.addCleanup(os.chdir, previous)
        output = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                patch("embraion.check.run_check", return_value=(0, "ok\n")), redirect_stdout(output):
            self.assertEqual(0, main(["check"]))
        self.assertIn("NOT RUN  decisions", output.getvalue())
        self.assertIn("needs --base-ref", output.getvalue())
        self.assertIn("Check: passed", output.getvalue())
        output = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                patch("embraion.check.run_check", return_value=(0, "ok\n")), redirect_stdout(output):
            main(["check", "--json"])
        entry = next(item for item in json.loads(output.getvalue())["checks"] if item["id"] == "decisions")
        self.assertIsNone(entry["passed"])

    def test_required_base_ref_fails_selected_comparisons_without_one(self) -> None:
        (self.project / ".embraion/organization.yaml").write_text("{}\n", encoding="utf-8")
        (self.project / ".embraion/decisions.yaml").write_text("{}\n", encoding="utf-8")
        self.update_policy(check={"organization": ["full", "compare"]})
        previous = Path.cwd()
        os.chdir(self.project)
        self.addCleanup(os.chdir, previous)
        output = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                patch("embraion.check.run_check", return_value=(0, "ok\n")), redirect_stdout(output):
            self.assertEqual(1, main(["check", "--require-base-ref", "--json"]))
        report = json.loads(output.getvalue())
        self.assertEqual(["organization-compare", "decisions"], report["failed"])
        entries = {item["id"]: item for item in report["checks"]}
        self.assertTrue(entries["organization-full"]["passed"])
        for check_id in report["failed"]:
            self.assertFalse(entries[check_id]["passed"])
            self.assertEqual("needs --base-ref", entries[check_id]["output"])

    def test_required_base_ref_allows_checks_without_comparisons(self) -> None:
        previous = Path.cwd()
        os.chdir(self.project)
        self.addCleanup(os.chdir, previous)
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                patch("embraion.check.run_check", return_value=(0, "ok\n")), redirect_stdout(io.StringIO()):
            self.assertEqual(0, main(["check", "--require-base-ref"]))

    def test_unavailable_explicit_base_fails_selected_comparison(self) -> None:
        (self.project / ".embraion/decisions.yaml").write_text("{}\n", encoding="utf-8")
        previous = Path.cwd()
        os.chdir(self.project)
        self.addCleanup(os.chdir, previous)
        output = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), redirect_stdout(output):
            code = main(["check", "--base-ref", "missing-base", "--require-base-ref", "--json"])
        report = json.loads(output.getvalue())
        self.assertEqual(1, code)
        self.assertIn("decisions", report["failed"])

    def test_check_action_uses_verified_push_tip_and_requires_comparison_base(self) -> None:
        import yaml

        action = yaml.safe_load((Path(__file__).resolve().parents[2] / "actions/check/action.yml")
                                .read_text(encoding="utf-8"))
        step = action["runs"]["steps"][0]
        self.assertEqual("${{ github.event.before }}", step["env"]["EMBRAION_PUSH_BEFORE"])
        self.assertEqual("${{ github.base_ref }}", step["env"]["EMBRAION_PR_BASE"])
        script = step["run"]
        self.assertIn('base="origin/$EMBRAION_PR_BASE"', script)
        self.assertIn('"$EMBRAION_EVENT_NAME" = "push"', script)
        self.assertIn('"$before" =~ ^[0-9a-fA-F]{40}$', script)
        self.assertIn('"$before" =~ ^0+$', script)
        self.assertIn('git cat-file -e "$before^{commit}"', script)
        self.assertIn('git merge-base --is-ancestor "$before" HEAD', script)
        self.assertIn('embraion check --base-ref "$base" --require-base-ref', script)
        self.assertIn('embraion check --require-base-ref', script)

    def test_command_runs_real_checks_from_the_project_root(self) -> None:
        nested = self.project / "nested"
        nested.mkdir()
        (self.project / "notes.md").write_text("token = ghp_" + "a" * 35 + "1\n", encoding="utf-8")
        from embraion.security import collect_findings
        self.assertTrue(any(item["category"] == "access-token" for item in
                            collect_findings(self.project, all_files=True)))
        previous = Path.cwd()
        os.chdir(nested)
        self.addCleanup(os.chdir, previous)
        output = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), redirect_stdout(output):
            code = main(["check", "--json", "--all-files"])
        report = json.loads(output.getvalue())
        self.assertEqual(["validate", "routes", "routing-authority", "security", "validation"],
                         [item["id"] for item in report["checks"]])
        self.assertIn("security", report["failed"])
        self.assertEqual(1, code)
        self.assertEqual(nested, Path.cwd())

    def test_run_check_fails_only_the_broken_check(self) -> None:
        from embraion.check import run_check
        from embraion.cli import build_parser

        parser = build_parser()
        code, output = run_check(parser, ["route", "--no-such-option"])
        self.assertEqual(2, code)
        self.assertIn("unrecognized arguments", output)
        with patch("embraion.cli._cmd_validate", side_effect=KeyError("missing")):
            code, output = run_check(build_parser(), ["validate", "--strict"])
        self.assertEqual(2, code)
        self.assertIn("KeyError", output)


class ValidationProfileStepTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name).resolve()
        init_project(self.project, name="Profiles")
        self.policy = self.project / ".embraion/policy.yaml"
        previous = Path.cwd()
        os.chdir(self.project)
        self.addCleanup(os.chdir, previous)

    def declare(self, profiles: object) -> None:
        data = read_yaml(self.policy)
        data["check"] = {"validation-profiles": profiles}
        write_yaml(self.policy, data)

    def set_profiles(self, profiles: dict) -> None:
        write_yaml(self.project / ".embraion/validation.yaml", {"profiles": profiles})

    def record(self, status: str, **extra: object) -> dict:
        return {"profile": "smoke", "status": status, "command-count": 1,
                "evidence-path": ".embraion/state/validation/smoke-1.json",
                "commands": [{"index": 1, "command": "tool", "status": status, "exit-code": 0,
                              "log-path": "log", "stdout": "out\n", "stderr": ""}], **extra}

    def test_without_the_key_no_validation_step_is_planned(self) -> None:
        self.assertNotIn("validation-smoke", [item["id"] for item in planned_checks(self.project)])

    def test_declared_profiles_are_planned_after_every_other_check(self) -> None:
        self.declare(["smoke", "extra"])
        (self.project / ".embraion/decisions.yaml").write_text("{}\n", encoding="utf-8")
        checks = planned_checks(self.project, base_ref="origin/main")
        self.assertEqual(["validate", "routes", "routing-authority", "decisions", "security",
                          "validation-smoke", "validation-extra"], [item["id"] for item in checks])
        self.assertEqual(["validation", "run", "smoke"], checks[-2]["argv"])
        self.assertEqual("smoke", checks[-2]["validation-profile"])
        self.assertNotIn("validation-profile", checks[0])

    def test_invalid_declaration_fails_closed(self) -> None:
        for declaration in ([], ["a", "a"], [""], [1], "smoke", {"smoke": True}):
            with self.subTest(profiles=declaration):
                self.declare(declaration)
                with self.assertRaises(RuntimeError):
                    read_policy_config(self.project)

    def test_status_maps_to_the_step_outcome(self) -> None:
        from embraion.check import run_validation_step

        cases = [("passed", 0), ("failed", 1), ("timed-out", 1), ("skipped", 1), ("future-status", 1)]
        for status, code in cases:
            with self.subTest(status=status), \
                    patch("embraion.project_validation.run_validation_profile",
                          return_value=self.record(status)) as run:
                exit_code, output, evidence = run_validation_step(self.project, "smoke")
                run.assert_called_once_with("smoke", project=self.project)
                self.assertEqual(code, exit_code)
                self.assertIn(f"Status: {status}", output)
                self.assertIn("Evidence: .embraion/state/validation/smoke-1.json", output)
                self.assertEqual({"profile": "smoke", "status": status,
                                  "evidence-path": ".embraion/state/validation/smoke-1.json"}, evidence)
        with patch("embraion.project_validation.run_validation_profile", return_value=self.record("skipped")):
            self.assertIn("must run commands", run_validation_step(self.project, "smoke")[1])

    def test_unknown_empty_and_parameterized_profiles_fail_with_a_message(self) -> None:
        from embraion.check import run_validation_step

        self.set_profiles({"empty": [], "needs": {"commands": ["tool"], "parameters": {
            "scope": {"argument": "--scope", "required": True}}}})
        code, output, _ = run_validation_step(self.project, "missing")
        self.assertEqual(2, code)
        self.assertIn("Unknown validation profile 'missing'", output)
        code, output, evidence = run_validation_step(self.project, "empty")
        self.assertEqual(1, code)
        self.assertEqual("skipped", evidence["status"])
        code, output, _ = run_validation_step(self.project, "needs")
        self.assertEqual(2, code)
        self.assertIn("Missing required validation parameter 'scope'", output)

    def test_failed_step_reports_command_output(self) -> None:
        from embraion.check import run_validation_step

        record = self.record("failed")
        record["commands"][0].update({"exit-code": 3, "stdout": "boom\n"})
        with patch("embraion.project_validation.run_validation_profile", return_value=record):
            code, output, _ = run_validation_step(self.project, "smoke")
        self.assertEqual(1, code)
        self.assertIn("[FAILED] 1/1 exit=3 tool", output)
        self.assertIn("  boom", output)

    def test_command_runs_profile_steps_last_and_keeps_json_additive(self) -> None:
        self.declare(["smoke"])
        order: list[str] = []

        def fake_run(parser, argv):
            order.append(argv[0])
            return 0, "ok\n"

        def fake_profile(profile, *, project):
            order.append("profile")
            return self.record("failed")

        output = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                patch("embraion.check.run_check", side_effect=fake_run), \
                patch("embraion.project_validation.run_validation_profile", side_effect=fake_profile), \
                redirect_stdout(output):
            self.assertEqual(1, main(["check", "--json"]))
        self.assertEqual(["validate", "route", "route", "security", "profile"], order)
        report = json.loads(output.getvalue())
        self.assertEqual(["validation-smoke"], report["failed"])
        step = report["checks"][-1]
        self.assertEqual("failed", step["evidence"]["status"])
        self.assertEqual(["validation", "run", "smoke"], step["argv"])
        self.assertNotIn("evidence", report["checks"][0])
        order.clear()
        output = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                patch("embraion.check.run_check", side_effect=fake_run), \
                patch("embraion.project_validation.run_validation_profile", return_value=self.record("passed")), \
                redirect_stdout(output):
            self.assertEqual(0, main(["check"]))
        self.assertIn("PASS  validation-smoke", output.getvalue())
        self.assertIn("Check: passed", output.getvalue())


class SourceClassTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name).resolve()
        init_project(self.project, name="Sources")
        self.policy = self.project / ".embraion/policy.yaml"

    def declare(self, sources: object) -> None:
        data = read_yaml(self.policy)
        data["privacy"]["sources"] = sources
        write_yaml(self.policy, data)

    def test_undeclared_sources_keep_previous_behavior(self) -> None:
        self.assertIsNone(source_data_classes(self.project))
        check_source_classes("PUBLIC", ["Anything"], self.project)

    def test_declared_sources_fail_closed_for_unknown_ids_and_lower_classes(self) -> None:
        self.declare({"Docs": "PUBLIC", "App": "PRIVATE", "Vendor": "CONFIDENTIAL"})
        self.assertEqual({"Docs": "PUBLIC", "App": "PRIVATE", "Vendor": "CONFIDENTIAL"},
                         source_data_classes(self.project))
        check_source_classes("PRIVATE", ["Docs", "App"], self.project)
        check_source_classes("CONFIDENTIAL", ["Vendor", "App"], self.project)
        self.declare({"repo:App/main": "PRIVATE"})
        check_source_classes("PRIVATE", ["repo:App/main"], self.project)
        self.declare({"Docs": "PUBLIC", "App": "PRIVATE", "Vendor": "CONFIDENTIAL"})
        with self.assertRaisesRegex(RuntimeError, "without a declared data class: Other"):
            check_source_classes("CONFIDENTIAL", ["App", "Other"], self.project)
        with self.assertRaisesRegex(RuntimeError, r"PRIVATE is below the declared class of: Vendor \(CONFIDENTIAL\)"):
            check_source_classes("PRIVATE", ["App", "Vendor"], self.project)

    def test_execution_requests_are_checked_against_declared_sources(self) -> None:
        from embraion.execution import check_request_consistency

        self.declare({"App": "PRIVATE", "Vendor": "CONFIDENTIAL"})
        request = {"routeClass": "ordinary", "candidates": [], "dataClass": "PRIVATE", "sourceIds": ["App"]}
        self.assertEqual(self.project, check_request_consistency(request, self.project))
        with self.assertRaisesRegex(RuntimeError, "below the declared class"):
            check_request_consistency({**request, "sourceIds": ["Vendor"]}, self.project)

    def test_invalid_source_class_is_rejected(self) -> None:
        for sources in ({"App": "SECRET"}, {"": "PRIVATE"}, ["App"]):
            with self.subTest(sources=sources):
                self.declare(sources)
                with self.assertRaises(RuntimeError):
                    read_policy_config(self.project)


if __name__ == "__main__":
    unittest.main()
