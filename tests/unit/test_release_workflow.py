from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from embraion.common import framework_root, read_yaml


def _workflow(name: str) -> dict:
    return read_yaml(framework_root() / ".github/workflows" / name)


def _triggers(workflow: dict) -> dict:
    # PyYAML reads the bare `on` key as boolean true.
    return workflow.get("on", workflow.get(True)) or {}


def _step(workflow: dict, job: str, name: str) -> dict:
    return next(step for step in workflow["jobs"][job]["steps"] if step["name"] == name)


class SelfHostUpgradeWorkflowTests(unittest.TestCase):
    def test_upgrade_runs_only_after_the_release_artifact_is_published(self) -> None:
        jobs = _workflow("release.yml")["jobs"]
        job = jobs["self-host-upgrade"]
        self.assertEqual("consumer-artifact-lock-smoke", job["needs"])
        self.assertEqual("github-release", jobs["consumer-artifact-lock-smoke"]["needs"])
        self.assertNotIn("self-host-upgrade", str(jobs["pypi-publish"].get("needs")))
        self.assertEqual({"contents": "write"}, job["permissions"])
        checkout = _step(_workflow("release.yml"), "self-host-upgrade", "Checkout main")
        self.assertTrue(checkout["uses"].startswith("actions/checkout@"))
        self.assertEqual("main", checkout["with"]["ref"])

    def test_upgrade_reproduces_the_manual_self_host_commands(self) -> None:
        steps = _workflow("release.yml")["jobs"]["self-host-upgrade"]["steps"]
        upgrade = next(step for step in steps if step.get("id") == "upgrade")["run"]
        self.assertIn('embraion update --framework-version "$VERSION"', upgrade)
        self.assertIn(
            "embraion install --host codex --destination . --config-mode merge",
            upgrade,
        )
        self.assertIn("for HOST in copilot claude-code portable; do", upgrade)
        self.assertIn('embraion install --host "$HOST" --destination .', upgrade)
        self.assertNotIn("--force", upgrade)
        self.assertIn("pinned < target", upgrade)

    def test_workflow_stops_at_the_branch_and_leaves_the_pull_request_to_a_person(self) -> None:
        push = _step(_workflow("release.yml"), "self-host-upgrade", "Push self-host upgrade branch")
        run = push["run"]
        self.assertEqual("steps.upgrade.outputs.changed == 'true'", push["if"])
        self.assertIn('git push origin "$BRANCH"', run)
        self.assertNotIn("--force", run)
        self.assertNotIn("git push origin main", run)
        self.assertNotIn("GH_TOKEN", push["env"], "checks of a pull request opened with the workflow token wait for approval")
        self.assertEqual(['echo "'], re.findall(r'^\s*(.*?)gh pr create', run, re.MULTILINE))
        self.assertNotIn("gh pr merge", run)
        self.assertNotIn("gh workflow run", run, "a check started by hand does not count as a required one")
        self.assertIn("GITHUB_STEP_SUMMARY", run)
        for workflow in ("ci.yml", "privacy.yml"):
            self.assertIn("pull_request", _triggers(_workflow(workflow)))

    def test_docs_deploy_only_from_a_push_to_main(self) -> None:
        workflow = _workflow("docs.yml")
        self.assertEqual({"push": {"branches": ["main"]}}, _triggers(workflow))
        self.assertEqual({"contents": "read"}, workflow["permissions"])
        self.assertNotIn("permissions", workflow["jobs"]["build"])
        self.assertIn("mkdocs build --strict", _step(_workflow("ci.yml"), "docs", "Strict documentation build")["run"])

    def test_branch_from_a_previous_run_is_accepted_only_when_identical(self) -> None:
        run = _step(
            _workflow("release.yml"),
            "self-host-upgrade",
            "Push self-host upgrade branch",
        )["run"]
        self.assertIn('git write-tree', run)
        self.assertIn('FETCH_HEAD^{tree}', run)
        self.assertIn("review it manually", run)


class CommonWorkflowTests(unittest.TestCase):
    """The layout shared with the other GORYNED repositories."""

    def test_external_actions_are_pinned_to_a_commit_with_its_version(self) -> None:
        root = framework_root()
        files = sorted([*(root / ".github/workflows").glob("*.yml"), *(root / "actions").glob("*/action.yml")])
        self.assertTrue(files)
        for path in files:
            for line in path.read_text(encoding="utf-8").splitlines():
                found = re.match(r"\s*(?:- )?uses: (?!\./)(.+)", line)
                if found:
                    with self.subTest(file=path.name, uses=found[1]):
                        self.assertRegex(found[1], r"^[\w./-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$")

    def test_every_job_has_a_time_limit(self) -> None:
        for path in sorted((framework_root() / ".github/workflows").glob("*.yml")):
            for name, job in _workflow(path.name)["jobs"].items():
                with self.subTest(workflow=path.name, job=name):
                    self.assertIn("timeout-minutes", job)

    def test_ci_passed_needs_every_other_job(self) -> None:
        jobs = _workflow("ci.yml")["jobs"]
        passed = jobs["passed"]
        self.assertEqual("ci passed", passed["name"])
        self.assertEqual("${{ always() }}", passed["if"])
        self.assertEqual(set(jobs) - {"passed"}, set(passed["needs"]))


@unittest.skipIf(os.name == "nt" or shutil.which("bash") is None, "requires bash")
class SelfHostVersionGateTests(unittest.TestCase):
    """Run the real upgrade step against a fake launcher."""

    def run_step(self, pinned: str, target: str) -> tuple[int, str, list[str]]:
        script = _step(
            _workflow("release.yml"), "self-host-upgrade", "Upgrade self-host pin and host projections"
        )["run"]
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            calls = root / "calls.txt"
            fake = bin_dir / "embraion"
            fake.write_text(
                f'#!/bin/sh\necho "$@" >> "{calls}"\n'
                'if [ "$1" = update ]; then echo changed >> .embraion/project.yaml; fi\n',
                encoding="utf-8",
            )
            fake.chmod(0o755)
            project = root / "project"
            (project / ".embraion").mkdir(parents=True)
            (project / ".embraion/project.yaml").write_text(
                f"framework:\n  version: {pinned}\n", encoding="utf-8"
            )
            output = root / "output.txt"
            output.write_text("", encoding="utf-8")
            subprocess.run(["git", "init", "-q"], cwd=project, check=True)
            subprocess.run(["git", "add", "-A"], cwd=project, check=True)
            subprocess.run(
                ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                 "commit", "-q", "-m", "base"],
                cwd=project,
                check=True,
            )
            environment = dict(os.environ)
            environment.update(
                PATH=f"{bin_dir}{os.pathsep}{Path(sys.executable).parent}{os.pathsep}{environment['PATH']}",
                GITHUB_REF_NAME=f"v{target}",
                GITHUB_OUTPUT=str(output),
            )
            result = subprocess.run(
                ["bash", "-e", "-c", script],
                cwd=project,
                env=environment,
                capture_output=True,
                text=True,
            )
            recorded = calls.read_text(encoding="utf-8").splitlines() if calls.exists() else []
            return result.returncode, output.read_text(encoding="utf-8"), recorded

    def test_older_pin_runs_update_and_install_in_order(self) -> None:
        code, output, calls = self.run_step("0.1.9", "0.1.10")
        self.assertEqual(0, code)
        self.assertIn("changed=true", output)
        self.assertEqual(
            ["update --framework-version 0.1.10",
             "install --host codex --destination . --config-mode merge",
             "install --host copilot --destination .",
             "install --host claude-code --destination .",
             "install --host portable --destination ."],
            calls,
        )

    def test_equal_or_newer_pin_proposes_nothing(self) -> None:
        for pinned, target in (("0.23.0", "0.23.0"), ("0.24.0", "0.23.0")):
            with self.subTest(pinned=pinned, target=target):
                code, output, calls = self.run_step(pinned, target)
                self.assertEqual(0, code)
                self.assertIn("changed=false", output)
                self.assertEqual([], calls)

    def test_uncomparable_pin_fails_instead_of_skipping(self) -> None:
        code, output, calls = self.run_step("0.9.0rc1", "0.9.0")
        self.assertNotEqual(0, code)
        self.assertNotIn("changed=false", output)
        self.assertEqual([], calls)

    def test_non_stable_tag_fails(self) -> None:
        code, _, calls = self.run_step("0.1.0", "0.2.0rc1")
        self.assertNotEqual(0, code)
        self.assertEqual([], calls)


@unittest.skipIf(os.name == "nt" or shutil.which("bash") is None, "requires bash")
class SelfHostBranchTests(unittest.TestCase):
    """Run the real push step against a local bare repository."""

    def test_branch_is_pushed_once_and_a_different_one_is_refused(self) -> None:
        script = _step(_workflow("release.yml"), "self-host-upgrade", "Push self-host upgrade branch")["run"]
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            remote, summary = root / "remote.git", root / "summary.md"

            def git(*args: str, cwd: Path = root) -> str:
                return subprocess.run(
                    ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                    cwd=cwd, check=True, capture_output=True, text=True,
                ).stdout

            git("init", "-q", "--bare", "-b", "main", str(remote))
            seed = root / "seed"
            git("clone", "-q", str(remote), str(seed))
            (seed / "pin.txt").write_text("old", encoding="utf-8")
            git("add", "-A", cwd=seed)
            git("commit", "-q", "-m", "base", cwd=seed)
            git("push", "-q", "origin", "HEAD:main", cwd=seed)

            def run(name: str, content: str) -> subprocess.CompletedProcess:
                project = root / name
                git("clone", "-q", "-b", "main", str(remote), str(project))
                (project / "pin.txt").write_text(content, encoding="utf-8")
                environment = dict(
                    os.environ, VERSION="1.2.3", GITHUB_REF_NAME="v1.2.3",
                    GITHUB_REPOSITORY="example/project", GITHUB_STEP_SUMMARY=str(summary),
                )
                return subprocess.run(
                    ["bash", "-e", "-c", script], cwd=project, env=environment, capture_output=True, text=True
                )

            first = run("first", "new")
            self.assertEqual(0, first.returncode, first.stderr)
            self.assertEqual("new", git("show", "chore/self-host-v1.2.3:pin.txt", cwd=remote))
            self.assertEqual("old", git("show", "main:pin.txt", cwd=remote))
            self.assertIn(
                'gh pr create --repo example/project --base main --head chore/self-host-v1.2.3 '
                '--title "chore: upgrade self-host EmbrAIon to 1.2.3"',
                summary.read_text(encoding="utf-8"),
            )
            again = run("again", "new")
            self.assertEqual(0, again.returncode, again.stderr)
            other = run("other", "something else")
            self.assertEqual(1, other.returncode)
            self.assertIn("review it manually", other.stdout)
            self.assertEqual("new", git("show", "chore/self-host-v1.2.3:pin.txt", cwd=remote))


if __name__ == "__main__":
    unittest.main()
