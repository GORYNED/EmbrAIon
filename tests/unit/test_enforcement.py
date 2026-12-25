from __future__ import annotations

import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from embraion import __version__
from embraion.cli import _print_local_check, main
from embraion.common import read_yaml, write_yaml
from embraion.enforcement import (
    GITHUB_ACTIONS_PATH,
    check_enforcement,
    check_local_changes,
    enforcement_status,
    install_enforcement_surface,
)
from embraion.evidence import start_run, complete_run, read_run
from embraion.project import init_project


class _Repository(unittest.TestCase):
    def _git(self, project: Path, *args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(project), *args],
            text=True,
            capture_output=True,
            check=True,
        )
        return result.stdout.strip()

    def _repo(self, project: Path) -> None:
        self._git(project, "init")
        self._git(project, "config", "user.email", "test@example.invalid")
        self._git(project, "config", "user.name", "EmbrAIon Test")
        (project / "src").mkdir()
        (project / "protected").mkdir()
        (project / "src" / "app.py").write_text("print('ok')\n", encoding="utf-8")
        (project / "protected" / "contract.txt").write_text("stable\n", encoding="utf-8")
        self._git(project, "add", ".")
        self._git(project, "commit", "-m", "baseline")


class EnforcementTests(_Repository):
    def _enable(self, project: Path, *, require_review: bool = False) -> None:
        policy_path = project / ".embraion" / "policy.yaml"
        policy = read_yaml(policy_path)
        policy["sources"]["protected"] = ["protected/**"]
        policy["enforcement"] = {
            "enabled": True,
            "validation-profile": "affected",
            "require-review": require_review,
        }
        write_yaml(policy_path, policy)

        validation_path = project / ".embraion" / "validation.yaml"
        validation = read_yaml(validation_path)
        validation["profiles"]["affected"] = [
            f'"{sys.executable}" -c "print(123)"'
        ]
        write_yaml(validation_path, validation)

    def test_check_blocks_protected_mutation_and_runs_validation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="Consumer")
            self._repo(project)
            self._enable(project)
            self._git(project, "add", ".")
            self._git(project, "commit", "-m", "enable enforcement")

            safe_base = self._git(project, "rev-parse", "HEAD")
            (project / "src" / "app.py").write_text("print('changed')\n", encoding="utf-8")
            safe = check_enforcement(base_ref=safe_base, project=project)
            self.assertTrue(safe["passed"])
            validation = next(
                item for item in safe["checks"] if item["id"] == "validation"
            )
            self.assertEqual("passed", validation["status"])

            self._git(project, "add", ".")
            self._git(project, "commit", "-m", "safe")
            protected_base = self._git(project, "rev-parse", "HEAD")
            (project / "protected" / "contract.txt").write_text(
                "changed\n",
                encoding="utf-8",
            )
            blocked = check_enforcement(
                base_ref=protected_base,
                project=project,
            )
            self.assertFalse(blocked["passed"])
            protected = next(
                item for item in blocked["checks"]
                if item["id"] == "protected-sources"
            )
            self.assertEqual("failed", protected["status"])

    def test_protected_detection_covers_delete_rename_and_dotpaths(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="Consumer")
            self._repo(project)
            self._enable(project)

            hidden = project / ".github" / "guard.txt"
            hidden.parent.mkdir(parents=True, exist_ok=True)
            hidden.write_text("stable\n", encoding="utf-8")
            policy_path = project / ".embraion" / "policy.yaml"
            policy = read_yaml(policy_path)
            policy["sources"]["protected"] = ["protected/**", ".github/**"]
            write_yaml(policy_path, policy)
            self._git(project, "add", ".")
            self._git(project, "commit", "-m", "enable enforcement")
            base = self._git(project, "rev-parse", "HEAD")

            self._git(project, "rm", "protected/contract.txt")
            deleted = check_enforcement(base_ref=base, project=project)
            deleted_check = next(
                item for item in deleted["checks"] if item["id"] == "protected-sources"
            )
            self.assertFalse(deleted["passed"])
            self.assertIn("protected/contract.txt", deleted_check["changed-paths"])
            self._git(project, "reset", "--hard", "HEAD")

            self._git(project, "mv", "protected/contract.txt", "src/contract.txt")
            renamed = check_enforcement(base_ref=base, project=project)
            renamed_check = next(
                item for item in renamed["checks"] if item["id"] == "protected-sources"
            )
            self.assertFalse(renamed["passed"])
            self.assertIn("protected/contract.txt", renamed_check["changed-paths"])
            self._git(project, "reset", "--hard", "HEAD")

            hidden.write_text("changed\n", encoding="utf-8")
            dotpath = check_enforcement(base_ref=base, project=project)
            dotpath_check = next(
                item for item in dotpath["checks"] if item["id"] == "protected-sources"
            )
            self.assertFalse(dotpath["passed"])
            self.assertIn(".github/guard.txt", dotpath_check["changed-paths"])

    def test_invalid_policy_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="Consumer")
            self._repo(project)
            self._enable(project)
            policy_path = project / ".embraion" / "policy.yaml"
            policy = read_yaml(policy_path)
            policy["sources"]["protected"] = "protected/contract.txt"
            write_yaml(policy_path, policy)

            with self.assertRaisesRegex(RuntimeError, "Invalid .embraion/policy.yaml"):
                check_enforcement(base_ref="HEAD", project=project)

    def test_missing_validation_and_review_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="Consumer")
            self._repo(project)
            policy_path = project / ".embraion" / "policy.yaml"
            policy = read_yaml(policy_path)
            policy["enforcement"] = {
                "enabled": True,
                "validation-profile": "affected",
                "require-review": True,
            }
            write_yaml(policy_path, policy)
            self._git(project, "add", ".")
            self._git(project, "commit", "-m", "policy")
            base = self._git(project, "rev-parse", "HEAD")
            (project / "src" / "app.py").write_text("print('changed')\n", encoding="utf-8")

            result = check_enforcement(base_ref=base, project=project)
            self.assertFalse(result["passed"])
            statuses = {item["id"]: item["status"] for item in result["checks"]}
            self.assertEqual("failed", statuses["validation"])
            self.assertEqual("failed", statuses["review"])

    def test_run_review_evidence_satisfies_review_gate(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="Consumer")
            self._repo(project)
            self._enable(project, require_review=True)
            self._git(project, "add", ".")
            self._git(project, "commit", "-m", "enable")
            self._git(project, "checkout", "-b", "work")
            base = self._git(project, "rev-parse", "HEAD")
            (project / "src" / "app.py").write_text("print('changed')\n", encoding="utf-8")

            start_run(
                "run-1",
                "Review gated change",
                "worker",
                "codex",
                "substantial",
                "PRIVATE",
                "write",
                ["src/**"],
                substantial=True,
                project=project,
            )
            active_gate = check_enforcement(base_ref=base, project=project, run_id="run-1")
            self.assertFalse(active_gate["passed"])
            self.assertEqual(1, len(read_run("run-1", project)["validation"]))
            completed = complete_run(
                "run-1", changed_paths=["src/app.py"], validation=[],
                review="passed", outcome="completed", residual_risks=[], project=project,
            )

            result = check_enforcement(
                base_ref=base,
                project=project,
                run_id="run-1",
            )
            self.assertTrue(result["passed"])
            self.assertEqual(completed, read_run("run-1", project))
            validation_check = next(check for check in result["checks"] if check["id"] == "validation")
            self.assertTrue((project / validation_check["evidence-path"]).is_file())
            validation = read_yaml(project / ".embraion/validation.yaml")
            validation["profiles"]["affected"] = [f'"{sys.executable}" -c "raise SystemExit(1)"']
            write_yaml(project / ".embraion/validation.yaml", validation)
            self.assertFalse(check_enforcement(base_ref=base, project=project, run_id="run-1")["passed"])
            self.assertEqual(completed, read_run("run-1", project))

    def test_github_actions_surface_is_explicit_and_conflict_safe(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="Consumer")
            self.assertFalse((project / GITHUB_ACTIONS_PATH).exists())

            report = install_enforcement_surface(
                surface="github-actions",
                project=project,
                validation_profile="affected",
                require_review=True,
            )
            self.assertTrue(report["enabled"])
            workflow = project / GITHUB_ACTIONS_PATH
            self.assertTrue(workflow.is_file())
            workflow_text = workflow.read_text(encoding="utf-8")
            self.assertIn("EmbrAIon enforcement", workflow_text)
            self.assertIn(
                "Require approved pull-request review",
                workflow_text,
            )
            self.assertIn(
                "${{ github.event.pull_request.head.sha }}",
                workflow_text,
            )
            self.assertIn(
                "${{ github.event.pull_request.base.sha }}",
                workflow_text,
            )
            self.assertIn("persist-credentials: false", workflow_text)
            self.assertIn(".commit_id == $head", workflow_text)
            # The reusable setup action reads and installs the pin; no literal package pin.
            self.assertIn(f"uses: GORYNED/EmbrAIon/actions/setup@v{__version__}", workflow_text)
            self.assertNotIn("embraion==", workflow_text)
            self.assertNotIn("pip install", workflow_text)

            status = enforcement_status(project)
            self.assertTrue(
                status["surfaces"]["github-actions"]["present"]
            )
            self.assertTrue(status["policy"]["enabled"])

            workflow.write_text("user-owned workflow\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "already exists"):
                install_enforcement_surface(
                    surface="github-actions",
                    project=project,
                )

    def test_github_actions_surface_refuses_inexact_pin_before_writing(self) -> None:
        for version in ("latest", ">=1", "1.2", "1.2.3; curl", ""):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as temporary:
                project = Path(temporary)
                init_project(project, name="Consumer")
                manifest = read_yaml(project / ".embraion/project.yaml")
                manifest["framework"]["version"] = version
                manifest["framework"].pop("artifact", None)
                write_yaml(project / ".embraion/project.yaml", manifest)
                policy = (project / ".embraion/policy.yaml").read_bytes()
                with self.assertRaisesRegex(RuntimeError, "framework.version"):
                    install_enforcement_surface(surface="github-actions", project=project)
                self.assertFalse((project / GITHUB_ACTIONS_PATH).exists())
                self.assertEqual(policy, (project / ".embraion/policy.yaml").read_bytes())


class LocalCheckTests(_Repository):
    """The author's check works right after setup, without the opt-in enforcement gate."""

    def _project(self, project: Path, *protected: str) -> None:
        init_project(project, name="Consumer")
        policy_path = project / ".embraion/policy.yaml"
        policy = read_yaml(policy_path)
        policy["sources"]["protected"] = list(protected)
        write_yaml(policy_path, policy)
        self._git(project, "init", "-b", "main")
        self._repo(project)

    def _statuses(self, record: dict) -> dict[str, str]:
        return {item["id"]: item["status"] for item in record["checks"]}

    def test_disabled_enforcement_still_reports_protected_changes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            self._project(project, "protected/**")
            (project / "src/app.py").write_text("print('changed')\n", encoding="utf-8")
            clean = check_local_changes(project=project)
            self.assertTrue(clean["passed"])
            # Missing validation is stated, not hidden and not a failure.
            self.assertEqual({"protected-sources": "passed", "validation": "not-run"}, self._statuses(clean))

            (project / "protected/contract.txt").write_text("changed\n", encoding="utf-8")
            (project / "protected/new.txt").write_text("new\n", encoding="utf-8")
            blocked = check_local_changes(project=project)
            self.assertFalse(blocked["passed"])
            self.assertEqual(["protected/contract.txt", "protected/new.txt"], blocked["checks"][0]["changed-paths"])
            with self.assertRaisesRegex(RuntimeError, "enforcement is disabled"):
                check_enforcement(base_ref="main", project=project)

    def test_commits_on_a_local_default_branch_are_named_as_not_compared(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            self._project(project, "protected/**")
            (project / "protected/contract.txt").write_text("changed\n", encoding="utf-8")
            self._git(project, "commit", "-am", "protected change")
            self.assertIn("only uncommitted changes were compared", check_local_changes(project=project)["note"])
            earlier = check_local_changes(project=project, base_ref="HEAD~1")
            self.assertFalse(earlier["passed"])
            self.assertNotIn("note", earlier)
            self._git(project, "checkout", "-b", "feature")
            self._git(project, "commit", "--allow-empty", "-m", "work")
            self.assertNotIn("note", check_local_changes(project=project))

    def test_committed_branch_changes_and_a_removed_entry_are_found(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            self._project(project, "protected/**")
            self._git(project, "checkout", "-b", "feature")
            (project / "protected/contract.txt").write_text("changed\n", encoding="utf-8")
            policy_path = project / ".embraion/policy.yaml"
            policy = read_yaml(policy_path)
            policy["sources"]["protected"] = []
            write_yaml(policy_path, policy)
            self._git(project, "commit", "-am", "bypass")
            record = check_local_changes(project=project)
            self.assertFalse(record["passed"])
            self.assertEqual("main", record["base-ref"])
            self.assertEqual(["protected/contract.txt"], record["checks"][0]["changed-paths"])
            self.assertIn("protected/**", record["checks"][0]["findings"][0])

    def test_every_spelling_of_a_protected_folder_is_checked(self) -> None:
        for pattern in ("protected", "protected/", "./protected/**", "/protected/**", "protected\\**", "protected/*"):
            with self.subTest(pattern=pattern), tempfile.TemporaryDirectory() as temporary:
                project = Path(temporary)
                self._project(project, pattern)
                self.assertTrue(check_local_changes(project=project)["passed"])
                (project / "protected/contract.txt").write_text("changed\n", encoding="utf-8")
                record = check_local_changes(project=project)
                self.assertFalse(record["passed"])
                self.assertEqual(["protected/contract.txt"], record["checks"][0]["changed-paths"])

    def test_an_entry_that_matches_no_file_is_not_reported_as_passed(self) -> None:
        for pattern in ("Protected-typo/**", "src/[id]/**"):
            with self.subTest(pattern=pattern), tempfile.TemporaryDirectory() as temporary:
                project = Path(temporary)
                self._project(project, pattern)
                (project / "src/[id]").mkdir()
                (project / "src/[id]/page.txt").write_text("changed\n", encoding="utf-8")
                check = check_local_changes(project=project)["checks"][0]
                self.assertEqual("not-run", check["status"])
                self.assertIn(pattern, check["findings"][0])

    def test_one_unmatched_entry_is_not_hidden_by_a_matching_one(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            self._project(project, "Protected-typo/**", "src/**")
            check = check_local_changes(project=project)["checks"][0]
            self.assertEqual("not-run", check["status"])
            self.assertIn("Protected-typo/**", check["findings"][0])
            (project / "src/app.py").write_text("print('changed')\n", encoding="utf-8")
            self.assertEqual("failed", check_local_changes(project=project)["checks"][0]["status"])

    def test_a_changed_submodule_in_a_protected_folder_is_found(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            self._project(project, "vendor/lib/**")
            commit = self._git(project, "rev-parse", "HEAD")
            self._git(project, "update-index", "--add", "--cacheinfo", f"160000,{commit},vendor/lib")
            check = check_local_changes(project=project)["checks"][0]
            self.assertEqual("failed", check["status"])
            self.assertEqual(["vendor/lib"], check["changed-paths"])

    def test_an_ignored_submodule_change_is_found(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            self._project(project, "vendor/lib/**")
            module = project / "vendor/lib"
            module.mkdir(parents=True)
            self._git(module, "init", "-b", "main")
            (module / "a.txt").write_text("one\n", encoding="utf-8")
            self._git(module, "add", "-A")
            self._git(module, "-c", "user.name=T", "-c", "user.email=t@example.invalid", "commit", "-m", "one")
            commit = self._git(module, "rev-parse", "HEAD").strip()
            (project / ".gitmodules").write_text(
                '[submodule "lib"]\n\tpath = vendor/lib\n\turl = ./lib\n\tignore = all\n', encoding="utf-8")
            self._git(project, "add", ".gitmodules")
            self._git(project, "update-index", "--add", "--cacheinfo", f"160000,{commit},vendor/lib")
            self._git(project, "-c", "user.name=T", "-c", "user.email=t@example.invalid", "commit", "-m", "submodule")
            self.assertEqual("passed", check_local_changes(project=project)["checks"][0]["status"])
            (module / "a.txt").write_text("two\n", encoding="utf-8")
            check = check_local_changes(project=project)["checks"][0]
            self.assertEqual(("failed", ["vendor/lib"]), (check["status"], check["changed-paths"]))

    def test_the_last_line_names_checks_that_did_not_run(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            self._project(project, "typo/**")
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(0, _print_local_check(check_local_changes(project=project), as_json=False))
            self.assertEqual("PASS (not run: protected-sources, validation)", output.getvalue().splitlines()[-1])

    def test_staged_change_reverted_in_the_working_tree_is_found(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            self._project(project, "protected/**")
            path = project / "protected/contract.txt"
            before = path.read_bytes()
            path.write_text("changed\n", encoding="utf-8")
            self._git(project, "add", "protected/contract.txt")
            path.write_bytes(before)
            record = check_local_changes(project=project)
            self.assertFalse(record["passed"])
            self.assertEqual(["protected/contract.txt"], record["checks"][0]["changed-paths"])

    def test_unrelated_default_branch_is_an_error_not_a_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            self._project(project, "protected/**")
            tree = self._git(project, "rev-parse", "HEAD^{tree}").strip()
            unrelated = self._git(project, "commit-tree", tree, "-m", "unrelated").strip()
            self._git(project, "update-ref", "refs/remotes/origin/main", unrelated)
            (project / "protected/contract.txt").write_text("changed\n", encoding="utf-8")
            self._git(project, "commit", "-am", "protected change on main")
            with self.assertRaisesRegex(RuntimeError, "No common commit"):
                check_local_changes(project=project)

    def test_failing_validation_fails_and_unknown_base_is_never_a_pass(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            self._project(project, "protected/**")
            path = project / ".embraion/validation.yaml"
            validation = read_yaml(path)
            failing = [f'"{sys.executable}" -c "raise SystemExit(3)"']
            # The gate's profile can be slow, so the author's check leaves it to CI.
            validation["profiles"]["affected"] = failing
            write_yaml(path, validation)
            skipped = check_local_changes(project=project)
            self.assertTrue(skipped["passed"])
            self.assertEqual("not-run", self._statuses(skipped)["validation"])
            self.assertIn("'fast'", skipped["checks"][1]["reason"])
            validation["profiles"]["fast"] = failing
            write_yaml(path, validation)
            record = check_local_changes(project=project)
            self.assertFalse(record["passed"])
            self.assertEqual("failed", self._statuses(record)["validation"])
            evidence = record["checks"][1]["reason"].split("logs: ", 1)[1]
            self.assertTrue((project / evidence).is_file(), evidence)
            with self.assertRaisesRegex(RuntimeError, "Cannot resolve the base ref"):
                check_local_changes(base_ref="missing", project=project)
            self._git(project, "branch", "-m", "main", "trunk")
            with self.assertRaisesRegex(RuntimeError, "--base-ref"):
                check_local_changes(project=project)

    def test_command_needs_a_base_only_without_local(self) -> None:
        errors = io.StringIO()
        with patch("embraion.cli.resolve_project_runtime", return_value=None), \
                redirect_stderr(errors), redirect_stdout(io.StringIO()):
            self.assertEqual(2, main(["enforcement", "check"]))
            self.assertEqual(2, main(["enforcement", "check", "--local", "--external-review-gate"]))
        self.assertIn("--base-ref is required", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
