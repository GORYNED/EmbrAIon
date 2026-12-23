from __future__ import annotations

import contextlib
import io
import tempfile
import hashlib
import shutil
import tomllib
import unittest
from pathlib import Path

from embraion.codex_config import (
    AGENTS_BEGIN, AGENTS_END, ORCHESTRATION_BEGIN, ORCHESTRATION_END,
    codex_root_findings, merge_codex_config, orchestration_block,
)
from embraion.cli import build_parser
from embraion.common import framework_root, framework_version, read_json, read_yaml, write_json, write_yaml
from embraion.project import generate_host, init_project, install, projection_is_verified, projection_plan


def _projected_guidance(guidance: str) -> str:
    """Expected projected adapter text: embedded contract anchor and release-pinned Core links."""
    pinned = f"](https://github.com/GORYNED/EmbrAIon/blob/v{framework_version(framework_root())}/core/"
    return guidance.replace(
        "(../../core/skills/orchestration/SKILL.md)", "(#assignment-routing-contract)"
    ).replace("](../../core/", pinned)


class CodexConfigTests(unittest.TestCase):
    def test_clean_clone_and_managed_crlf_upgrade_preserve_projection_ownership(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            project = root / "clone"
            init_project(project, name="SelfHostClone")
            generated = root / "generated"
            generate_host(framework_root(), "codex", generated)
            for directory in (".codex", ".agents"):
                shutil.copytree(generated / directory, project / directory)
            for path in [*(project / ".codex").rglob("*.toml"), *(project / ".agents").rglob("SKILL.md")]:
                self.assertNotIn(b"\r\n", path.read_bytes(), str(path))
            # A clean Git clone has generated files but no local ownership ledger.
            self.assertTrue(projection_is_verified(projection_plan("codex", project)))
            install("codex", project)
            state_path = project / ".embraion/state/projections/codex/root.json"
            state = read_json(state_path)
            legacy = {".codex/agents/reviewer.toml", ".agents/skills/orchestration/SKILL.md"}
            for relative in legacy:
                path = project / relative
                path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
                state["files"][relative] = hashlib.sha256(path.read_bytes()).hexdigest()
            write_json(state_path, state)
            plan = projection_plan("codex", project)
            self.assertEqual([], plan["conflict"])
            self.assertEqual(legacy, set(plan["update"]))
            install("codex", project)
            self.assertTrue(projection_is_verified(projection_plan("codex", project)))

    def generated(self, text: str = "Generated Lead contract") -> str:
        import json
        return 'developer_instructions = ' + json.dumps(orchestration_block(text)) + '\n[agents]\nenabled = true\nmax_concurrent_threads_per_session = 3\n'

    def test_preserves_user_values_comments_and_instruction_prefix_suffix(self) -> None:
        user = '''# user root comment
model = "user-selector" # keep root option
developer_instructions = """User policy with \\n and [agents].""" # keep instruction comment
["agents"] # keep agents header
"enabled" = false
max_concurrent_threads_per_session = 8
default_subagent_model = "user-child"
default_subagent_reasoning_effort = "high"
note = ''' + "'''\n[agents]\nenabled = false\n'''" + '''
[other]
enabled = false
[[other.items]]
name = "one"
'''
        first = merge_codex_config(user, self.generated())
        values = tomllib.loads(first)
        self.assertEqual("user-selector", values["model"])
        self.assertEqual("user-child", values["agents"]["default_subagent_model"])
        self.assertEqual("high", values["agents"]["default_subagent_reasoning_effort"])
        self.assertEqual(tomllib.loads(user)["other"], values["other"])
        self.assertEqual(tomllib.loads(user)["agents"]["note"], values["agents"]["note"])
        self.assertTrue(values["developer_instructions"].startswith(tomllib.loads(user)["developer_instructions"] + "\n\n"))
        for comment in ("# user root comment", "# keep root option", "# keep instruction comment", "# keep agents header"):
            self.assertIn(comment, first)
        self.assertEqual(first, merge_codex_config(first, self.generated()))
        # User text added after the subsection survives a framework upgrade.
        import tomlkit
        document = tomlkit.parse(first)
        document["developer_instructions"] = str(document["developer_instructions"]) + "\nUser suffix"
        old = tomlkit.dumps(document)
        upgraded = merge_codex_config(old, self.generated("New Lead contract"))
        self.assertIn("New Lead contract", tomllib.loads(upgraded)["developer_instructions"])
        self.assertNotIn("Generated Lead contract", tomllib.loads(upgraded)["developer_instructions"])
        self.assertTrue(tomllib.loads(upgraded)["developer_instructions"].endswith("\nUser suffix"))
        self.assertEqual(upgraded, merge_codex_config(upgraded, self.generated("New Lead contract")))

    def test_legacy_agents_block_migrates_and_drift_repairs_only_owned_state(self) -> None:
        legacy = f'[agents]\n{AGENTS_BEGIN}\nenabled = false\nmax_concurrent_threads_per_session = 1\n{AGENTS_END}\nuser = "keep"\n'
        result = merge_codex_config(legacy, self.generated())
        self.assertTrue(tomllib.loads(result)["agents"]["enabled"])
        self.assertEqual("keep", tomllib.loads(result)["agents"]["user"])
        self.assertEqual(1, result.count(AGENTS_BEGIN))
        self.assertEqual(1, result.count(ORCHESTRATION_BEGIN))
        self.assertEqual(result, merge_codex_config(result, self.generated()))

    def test_ambiguous_markers_and_types_fail_closed(self) -> None:
        import json
        cases = [
            '[agents\n',
            'developer_instructions = 4\n',
            'agents = "wrong"\n',
            'agents = {enabled = true}\n',
            'agents.enabled = true\nagents.default_subagent_model = "user"\n',
            '[agents.worker]\nconfig_file = "agents/worker.toml"\n',
            '[agents.custom]\nvalue = 1\n[other]\nvalue = 2\n[agents]\nenabled = true\n',
            f'{AGENTS_BEGIN}\n[agents]\nenabled = true\n{AGENTS_END}\n',
            f'[agents]\n{AGENTS_BEGIN}\nenabled = true\n',
            f'[agents]\n{AGENTS_END}\n{AGENTS_BEGIN}\n',
            f'[agents]\n{AGENTS_BEGIN}\nenabled = true\nmax_concurrent_threads_per_session = 3\nuser = "valuable"\n{AGENTS_END}\n',
            f'note = \'\'\'\n{AGENTS_BEGIN}\n{AGENTS_END}\n\'\'\'\n',
            f'[other]\n{AGENTS_BEGIN}\nenabled = true\nmax_concurrent_threads_per_session = 3\n{AGENTS_END}\n',
        ]
        malformed = [ORCHESTRATION_BEGIN, ORCHESTRATION_END, ORCHESTRATION_END + "\n" + ORCHESTRATION_BEGIN,
                     orchestration_block("one") + "\n" + orchestration_block("two"), "prefix" + orchestration_block("one")]
        cases.extend('developer_instructions = ' + json.dumps(value) + '\n' for value in malformed)
        cases.append('[nested]\ndeveloper_instructions = ' + json.dumps(orchestration_block("wrong scope")))
        for value in cases:
            with self.subTest(value=value), self.assertRaisesRegex(RuntimeError, "Cannot safely merge"):
                merge_codex_config(value, self.generated())

    def test_install_diff_verify_upgrade_and_replace(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="ConfigConsumer")
            config = project / ".codex/config.toml"
            config.parent.mkdir()
            config.write_text('user_option = "kept"\ndeveloper_instructions = "user policy"\n', encoding="utf-8")
            options = {"components": ["config"], "config_mode": "merge"}
            install("codex", project, **options)
            before = config.read_bytes()
            install("codex", project, **options)
            self.assertEqual(before, config.read_bytes())
            self.assertTrue(projection_is_verified(projection_plan("codex", project, **options)))
            config.write_text(config.read_text(encoding="utf-8").replace("standing request to spawn agents", "old instructions"), encoding="utf-8")
            self.assertIn(".codex/config.toml", projection_plan("codex", project, **options)["update"])
            install("codex", project, **options)
            self.assertEqual(before, config.read_bytes())
            broken = config.read_text(encoding="utf-8").replace(ORCHESTRATION_END, "missing")
            config.write_text(broken, encoding="utf-8")
            self.assertIn(".codex/config.toml", projection_plan("codex", project, **options)["conflict"])
            with self.assertRaises(RuntimeError):
                install("codex", project, force=True, **options)
            self.assertEqual(broken, config.read_text(encoding="utf-8"))
            install("codex", project, components=["config"], force=True)
            self.assertNotIn("user_option", tomllib.loads(config.read_text(encoding="utf-8")))
            self.assertTrue(projection_is_verified(projection_plan("codex", project, components=["config"])))

    def test_nested_user_agents_preserve_ownership_and_idempotence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="NestedConfigConsumer")
            config = project / ".codex/config.toml"
            config.parent.mkdir()
            config.write_text('[agents]\ndefault_subagent_model = "user"\n[agents.worker]\nconfig_file = "agents/worker.toml"\n[agents.custom]\ndescription = "Keep my role"\n', encoding="utf-8")
            options = {"components": ["config"], "config_mode": "merge"}
            install("codex", project, **options)
            first = config.read_bytes()
            self.assertTrue(projection_is_verified(projection_plan("codex", project, **options)))
            install("codex", project, **options)
            self.assertEqual(first, config.read_bytes())
            agents = tomllib.loads(config.read_text(encoding="utf-8"))["agents"]
            self.assertEqual("user", agents["default_subagent_model"])
            self.assertEqual({"config_file": "agents/worker.toml"}, agents["worker"])
            self.assertEqual({"description": "Keep my role"}, agents["custom"])

    def test_all_hosts_receive_derived_lead_skill(self) -> None:
        contract = (framework_root() / "core/skills/orchestration/SKILL.md").read_text(encoding="utf-8").split("---", 2)[2].strip()
        with tempfile.TemporaryDirectory() as temporary:
            for host, directory in (("codex", ".agents/skills"), ("copilot", ".github/skills"),
                                    ("claude-code", ".claude/skills"), ("portable", "embraion/skills")):
                target = Path(temporary) / host
                generate_host(framework_root(), host, target)
                skill = (target / directory / "orchestration/SKILL.md").read_text(encoding="utf-8")
                self.assertIn("Generated Core Lead contract", skill)
                self.assertIn("proactively delegate", skill)
                self.assertIn("final acceptance authority", skill)
                self.assertIn(contract, skill)
                skill = (target / directory / "orchestration/references/delegation.md").read_text(encoding="utf-8")
                if host != "portable":
                    guidance = (framework_root() / "adapters" / host / "orchestration.md").read_text(encoding="utf-8").strip()
                    guidance = _projected_guidance(guidance)
                    self.assertIn(guidance, skill)
                else:
                    for native_host in ("codex", "copilot", "claude-code"):
                        guidance = (framework_root() / "adapters" / native_host / "orchestration.md").read_text(encoding="utf-8").strip()
                        guidance = _projected_guidance(guidance)
                        self.assertNotIn(guidance, skill)

    def test_codex_skills_only_receive_native_dispatch_contract_idempotently(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="SkillsOnlyRouting")
            install("codex", project, components=["skills"])
            entry = project / ".agents/skills/orchestration/references/delegation.md"
            first = entry.read_bytes()
            guidance = (framework_root() / "adapters/codex/orchestration.md").read_text(encoding="utf-8").strip()
            guidance = _projected_guidance(guidance)
            self.assertIn(guidance, first.decode("utf-8"))
            self.assertEqual(1, first.decode("utf-8").count(guidance))
            self.assertFalse((project / ".codex/config.toml").exists())
            install("codex", project, components=["skills"])
            self.assertEqual(first, entry.read_bytes())
            self.assertTrue(projection_is_verified(projection_plan("codex", project, components=["skills"])))


    def test_root_findings_report_overrides_unreviewed_keys_and_unmanaged_text(self) -> None:
        managed = 'developer_instructions = ' + __import__("json").dumps(orchestration_block("Lead")) + '\n'
        clean = managed + '[agents]\nenabled = true\n[mcp_servers.tool]\ncommand = "x"\n'
        self.assertEqual([], codex_root_findings(clean))
        overridden = 'model = "gpt-x"\nmodel_reasoning_effort = "high"\n' + clean.replace("enabled = true", 'enabled = true\ndefault_subagent_model = "child"')
        self.assertEqual(
            ["model", "model_reasoning_effort", "agents.default_subagent_model"],
            [item["path"] for item in codex_root_findings(overridden) if item["code"] == "root-key-override"],
        )
        extended = codex_root_findings('[profiles.fast]\nmodel = "x"\n' + clean,
                                       forbidden_keys=("model", "profiles.*.model"),
                                       allowed_root_keys=["mcp_servers"])
        self.assertEqual({("root-key-override", "profiles.fast.model"), ("root-key-unreviewed", "profiles")},
                         {(item["code"], item["path"]) for item in extended})
        for text in ("User text\n" + orchestration_block("Lead"), orchestration_block("Lead") + "\nUser suffix", "Only user text"):
            with self.subTest(text=text):
                findings = codex_root_findings('developer_instructions = ' + __import__("json").dumps(text) + '\n')
                self.assertEqual(["root-instructions-unmanaged-text"], [item["code"] for item in findings])

    def test_merge_verify_reports_root_findings_and_fails_only_when_strict(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="StrictRoot")
            options = {"components": ["config"], "config_mode": "merge"}
            install("codex", project, **options)
            config = project / ".codex/config.toml"
            clean = projection_plan("codex", project, **options)
            self.assertEqual([], clean["root-findings"])
            self.assertTrue(projection_is_verified(clean, strict_root=True))
            config.write_text('model = "gpt-x"\n' + config.read_text(encoding="utf-8"), encoding="utf-8")
            plan = projection_plan("codex", project, **options)
            self.assertEqual([], plan["update"] + plan["conflict"])
            self.assertEqual(["model"], [item["path"] for item in plan["root-findings"]])
            self.assertTrue(projection_is_verified(plan))
            self.assertFalse(projection_is_verified(plan, strict_root=True))
            arguments = ["projection", "verify", "--host", "codex", "--component", "config",
                         "--config-mode", "merge", "--destination", str(project), "--json"]
            def verify(values: list[str]) -> int:
                parsed = build_parser().parse_args(values)
                return parsed.func(parsed)

            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(0, verify(arguments))
                self.assertEqual(1, verify(arguments + ["--strict-root"]))
            policy_path = project / ".embraion/policy.yaml"
            policy = read_yaml(policy_path)
            policy["projection"] = {"codex": {"strict-root": True, "forbidden-root-keys": ["model"]}}
            write_yaml(policy_path, policy)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(1, verify(arguments))
            self.assertFalse(__import__("json").loads(output.getvalue())["verified"])
            with self.assertRaisesRegex(RuntimeError, "strict-root applies only"):
                verify(["projection", "verify", "--host", "codex", "--component", "config",
                        "--destination", str(project), "--strict-root"])

if __name__ == "__main__":
    unittest.main()
