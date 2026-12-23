from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

import yaml

from embraion import __version__
from embraion.common import framework_root
from embraion.project import update_project


REFERENCE_PROJECTS = ("minimal", "python", "unity")


class ReferenceProjectEndToEndTests(unittest.TestCase):
    def _environment(self, cache: Path) -> dict[str, str]:
        environment = os.environ.copy()
        environment["EMBRAION_CACHE_HOME"] = str(cache)
        environment.pop("EMBRAION_HOME", None)
        environment.pop("EMBRAION_VERSION_RESOLVED", None)
        environment.pop("EMBRAION_DISABLE_VERSION_RESOLUTION", None)
        return environment

    def _run(
        self,
        project: Path,
        environment: dict[str, str],
        *args: str,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "embraion.cli", *args],
            cwd=project,
            env=environment,
            text=True,
            capture_output=True,
            check=check,
        )

    def _copy_reference(self, name: str, destination: Path) -> Path:
        source = framework_root() / "examples" / name
        self.assertTrue(source.is_dir(), source)
        project = destination / name
        shutil.copytree(source, project)
        return project

    def _exercise_reference(self, name: str) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            temporary_root = Path(temporary)
            cache = temporary_root / "cache"
            project = self._copy_reference(name, temporary_root)
            environment = self._environment(cache)
            if name == "python":
                # Preserve the source checkout's CLI package while adding the
                # reference consumer package to subprocess imports.
                environment["PYTHONPATH"] = os.pathsep.join(
                    [str(Path(__file__).resolve().parents[2] / "tools" / "cli"),
                     str(project / "src")]
                )

            manifest = yaml.safe_load(
                (project / ".embraion" / "project.yaml").read_text(encoding="utf-8")
            )
            self.assertEqual(__version__, str(manifest["framework"]["version"]))

            status_before = json.loads(
                self._run(project, environment, "status", "--json").stdout
            )
            self.assertEqual(__version__, status_before["project-pin"])
            self.assertEqual(__version__, status_before["resolved-version"])
            self.assertEqual("launcher", status_before["runtime-source"])
            self.assertEqual([], status_before["host-projections"])

            doctor = self._run(project, environment, "doctor")
            self.assertIn("[OK] Framework", doctor.stdout)

            self._run(
                project,
                environment,
                "install",
                "--host",
                "codex",
                "--destination",
                ".",
            )
            self._run(
                project,
                environment,
                "install",
                "--host",
                "copilot",
                "--destination",
                ".",
            )
            self._run(
                project,
                environment,
                "install",
                "--host",
                "claude-code",
                "--destination",
                ".",
            )
            self._run(
                project,
                environment,
                "install",
                "--host",
                "portable",
                "--destination",
                "vendor/embraion",
            )

            self.assertTrue((project / ".codex" / "config.toml").is_file())
            config_path = project / ".codex/config.toml"
            instructions = tomllib.loads(config_path.read_text(encoding="utf-8"))["developer_instructions"]
            self.assertIn("`.agents/skills/orchestration/SKILL.md`", instructions)
            contract = (project / ".agents/skills/orchestration/SKILL.md").read_text(encoding="utf-8")
            self.assertIn("proactively delegate", contract)
            self.assertIn("trivial or tightly bounded work directly", contract)
            self.assertIn("independent read-only Reviewer", contract)
            for specialist in ("analyst", "architect", "researcher", "reviewer", "steward", "validator", "worker"):
                profile = project / f".codex/agents/{specialist}.toml"
                self.assertTrue(profile.is_file())
                self.assertNotIn("model", tomllib.loads(profile.read_text(encoding="utf-8")))
            config_before = config_path.read_bytes()
            self._run(project, environment, "install", "--host", "codex", "--destination", ".")
            self.assertEqual(config_before, config_path.read_bytes())
            self._run(project, environment, "projection", "verify", "--host", "codex", "--destination", ".")
            self.assertTrue((project / ".agents" / "skills" / "review" / "SKILL.md").is_file())
            self.assertTrue(
                (project / ".github" / "agents" / "reviewer.agent.md").is_file()
            )
            self.assertTrue(
                (project / ".github" / "skills" / "review" / "SKILL.md").is_file()
            )
            self.assertTrue(
                (project / ".claude" / "agents" / "reviewer.md").is_file()
            )
            if name == "python":
                self.assertTrue(
                    (
                        project
                        / ".codex"
                        / "agents"
                        / "test-specialist.toml"
                    ).is_file()
                )
                self.assertTrue(
                    (
                        project
                        / ".github"
                        / "agents"
                        / "test-specialist.agent.md"
                    ).is_file()
                )
                self.assertTrue(
                    (
                        project
                        / ".claude"
                        / "agents"
                        / "test-specialist.md"
                    ).is_file()
                )
            self.assertTrue(
                (project / ".claude" / "skills" / "review" / "SKILL.md").is_file()
            )
            self.assertTrue(
                (
                    project
                    / "vendor"
                    / "embraion"
                    / "embraion"
                    / "plugin.json"
                ).is_file()
            )

            status_after = json.loads(
                self._run(project, environment, "status", "--json").stdout
            )
            self.assertEqual(
                {"Codex", "GitHub Copilot", "Claude Code", "Portable"},
                set(status_after["host-projections"]),
            )

            projection = json.loads(
                self._run(
                    project,
                    environment,
                    "projection",
                    "diff",
                    "--host",
                    "codex",
                    "--destination",
                    ".",
                    "--json",
                ).stdout
            )
            self.assertEqual([], projection["conflict"])
            self.assertGreater(len(projection["unchanged"]), 0)

            reviewer = project / ".codex" / "agents" / "reviewer.toml"
            reviewer.write_text(
                reviewer.read_text(encoding="utf-8") + "\n# local change\n",
                encoding="utf-8",
            )

            refused = self._run(
                project,
                environment,
                "install",
                "--host",
                "codex",
                "--destination",
                ".",
                check=False,
            )
            self.assertNotEqual(0, refused.returncode)
            self.assertIn("Projection conflicts", refused.stderr)

            self._run(
                project,
                environment,
                "install",
                "--host",
                "codex",
                "--destination",
                ".",
                "--force",
            )

            self.assertTrue((project / ".embraion" / "knowledge.yaml").is_file())
            self.assertTrue((project / ".embraion" / "deployments.yaml").is_file())
            self.assertTrue((project / ".embraion" / "validation.yaml").is_file())
            self.assertTrue((project / ".embraion" / "agents.yaml").is_file())
            self.assertTrue((project / ".embraion" / "policy.yaml").is_file())
            policy = json.loads(
                self._run(project, environment, "policy", "show", "--json").stdout
            )
            self.assertEqual("PRIVATE", policy["privacy"]["default-class"])

            deployments = json.loads(
                self._run(
                    project,
                    environment,
                    "deployment",
                    "list",
                    "--json",
                ).stdout
            )
            self.assertEqual(0, deployments["deployment-count"])

            validation = json.loads(
                self._run(
                    project,
                    environment,
                    "validation",
                    "run",
                    "fast",
                    "--json",
                ).stdout
            )
            expected_validation = "passed" if name == "python" else "skipped"
            self.assertEqual(expected_validation, validation["status"])
            self.assertTrue(
                (
                    project
                    / validation["evidence-path"]
                ).is_file()
            )

            context = json.loads(
                self._run(
                    project,
                    environment,
                    "context",
                    "build",
                    "--task",
                    "Review project architecture",
                    "--role",
                    "architect",
                    "--data",
                    "PRIVATE",
                ).stdout
            )
            self.assertIn("selected", context)

            harness = json.loads(
                self._run(
                    project,
                    environment,
                    "harness",
                    "audit",
                    "--host",
                    "codex",
                ).stdout
            )
            self.assertTrue(harness["hosts"][0]["ready"])

    def test_reference_projects_complete_consuming_lifecycle(self) -> None:
        for name in REFERENCE_PROJECTS:
            with self.subTest(reference=name):
                self._exercise_reference(name)

    def test_clean_project_bootstrap_and_update(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            project = root / "bootstrap"
            cache = root / "cache"
            project.mkdir()
            environment = self._environment(cache)

            init = self._run(
                project,
                environment,
                "init",
                "--name",
                "BootstrapReference",
            )
            self.assertIn(".embraion", init.stdout)

            manifest_path = project / ".embraion" / "project.yaml"
            manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(__version__, str(manifest["framework"]["version"]))

            manifest["framework"]["version"] = "0.8.1"
            manifest_path.write_text(
                yaml.safe_dump(manifest, sort_keys=False),
                encoding="utf-8",
            )

            deployments_path = project / ".embraion" / "deployments.yaml"
            deployments_path.unlink()

            policy_path = project / ".embraion" / "policy.yaml"
            policy = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
            policy.pop("enforcement", None)
            policy["privacy"]["default-class"] = "CONFIDENTIAL"
            policy_path.write_text(
                yaml.safe_dump(policy, sort_keys=False),
                encoding="utf-8",
            )

            existing_projection = project / ".codex" / "agents" / "sentinel.toml"
            existing_projection.parent.mkdir(parents=True)
            existing_projection.write_text(
                "user-owned projection sentinel\n",
                encoding="utf-8",
            )
            projection_before = existing_projection.read_bytes()

            target_version = __version__
            locked_digest = "sha256:" + ("a" * 64)
            artifact = {
                "schema": 1,
                "source": "github-release",
                "release": f"v{target_version}",
                "asset": f"embraion-{target_version}-py3-none-any.whl",
                "digest": locked_digest,
            }
            with mock.patch(
                "embraion.project.resolve_release_artifact",
                return_value=artifact,
            ):
                previous, updated_version = update_project(project)

            self.assertEqual("0.8.1", previous)
            self.assertEqual(target_version, updated_version)

            current = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(
                target_version,
                str(current["framework"]["version"]),
            )
            self.assertEqual(artifact, current["framework"]["artifact"])

            # The release does not exist yet during pre-publication validation.
            # The post-publish release smoke exercises real locked resolution.
            environment["EMBRAION_DISABLE_VERSION_RESOLUTION"] = "1"

            upgraded_policy = yaml.safe_load(
                policy_path.read_text(encoding="utf-8")
            )
            self.assertEqual(
                "CONFIDENTIAL",
                upgraded_policy["privacy"]["default-class"],
            )
            self.assertEqual(
                {
                    "enabled": False,
                    "validation-profile": "affected",
                    "require-review": False,
                },
                upgraded_policy["enforcement"],
            )
            self.assertEqual(
                projection_before,
                existing_projection.read_bytes(),
            )
            self.assertTrue(deployments_path.is_file())
            self.assertEqual(
                {"providers": {}, "deployments": {}},
                yaml.safe_load(deployments_path.read_text(encoding="utf-8")),
            )
            self.assertTrue((project / ".embraion" / ".gitignore").is_file())

            existing_projection.unlink()
            existing_config = project / ".codex" / "config.toml"
            existing_config.parent.mkdir(parents=True, exist_ok=True)
            existing_config.write_text(
                "[project]\ncustom = true\n",
                encoding="utf-8",
            )

            selective = json.loads(
                self._run(
                    project,
                    environment,
                    "projection",
                    "diff",
                    "--host",
                    "codex",
                    "--destination",
                    ".",
                    "--component",
                    "skills",
                    "--json",
                ).stdout
            )
            self.assertEqual(["skills"], selective["components"])
            self.assertEqual([], selective["conflict"])

            self._run(
                project,
                environment,
                "install",
                "--host",
                "codex",
                "--destination",
                ".",
                "--component",
                "skills",
            )
            self.assertEqual(
                "[project]\ncustom = true\n",
                existing_config.read_text(encoding="utf-8"),
            )
            self.assertTrue(
                (project / ".agents" / "skills" / "review" / "SKILL.md").is_file()
            )
            self.assertFalse((project / ".codex" / "agents" / "reviewer.toml").exists())

            existing_config.unlink()
            self._run(
                project,
                environment,
                "install",
                "--host",
                "codex",
                "--destination",
                ".",
            )
            self.assertTrue((project / ".codex" / "config.toml").is_file())
            self.assertTrue((project / ".codex" / "agents" / "reviewer.toml").is_file())

    def test_python_reference_application_tests(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            project = self._copy_reference("python", root)
            environment = self._environment(root / "cache")
            environment["PYTHONPATH"] = str(project / "src")

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "discover",
                    "-s",
                    "tests",
                    "-p",
                    "test_*.py",
                ],
                cwd=project,
                env=environment,
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertIn("OK", result.stderr)

    def test_unity_reference_scene_and_scripts_are_linked(self) -> None:
        root = framework_root() / "examples" / "unity"
        scripts = root / "Assets" / "Scripts"
        scenes = root / "Assets" / "Scenes"

        package_manifest = root / "Packages" / "manifest.json"
        self.assertTrue(package_manifest.is_file())
        package_data = json.loads(package_manifest.read_text(encoding="utf-8"))
        self.assertEqual(
            "1.0.0",
            package_data["dependencies"]["com.unity.modules.imgui"],
        )

        self.assertTrue((root / "ProjectSettings" / "ProjectVersion.txt").is_file())
        self.assertTrue(
            (root / "ProjectSettings" / "EditorBuildSettings.asset").is_file()
        )

        self.assertTrue((scripts / "EmbrAIon.Reference.Unity.asmdef").is_file())
        self.assertTrue((scripts / "CounterState.cs").is_file())
        self.assertTrue((scripts / "CounterController.cs").is_file())
        self.assertTrue((scripts / "CounterSampleView.cs").is_file())

        scene = scenes / "SampleScene.unity"
        scene_meta = scenes / "SampleScene.unity.meta"
        controller_meta = scripts / "CounterController.cs.meta"
        view_meta = scripts / "CounterSampleView.cs.meta"

        self.assertTrue(scene.is_file())
        self.assertTrue(scene_meta.is_file())
        self.assertTrue(controller_meta.is_file())
        self.assertTrue(view_meta.is_file())

        def guid(path: Path) -> str:
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("guid: "):
                    return line.removeprefix("guid: ").strip()
            self.fail(f"Missing guid in {path}")

        scene_text = scene.read_text(encoding="utf-8")
        controller_guid = guid(controller_meta)
        view_guid = guid(view_meta)
        scene_guid = guid(scene_meta)

        self.assertIn(f"guid: {controller_guid}, type: 3", scene_text)
        self.assertIn(f"guid: {view_guid}, type: 3", scene_text)
        self.assertIn("counter: {fileID: 1002}", scene_text)
        self.assertIn("m_Name: Counter Sample", scene_text)

        build_settings = (
            root / "ProjectSettings" / "EditorBuildSettings.asset"
        ).read_text(encoding="utf-8")
        self.assertIn("path: Assets/Scenes/SampleScene.unity", build_settings)
        self.assertIn(f"guid: {scene_guid}", build_settings)


if __name__ == "__main__":
    unittest.main()
