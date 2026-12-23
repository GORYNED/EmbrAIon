from __future__ import annotations

import tempfile
import tomllib
import unittest
from pathlib import Path

from embraion.common import framework_root, read_json
from embraion.project import (
    CLAUDE_CORE_RULES, COPILOT_CORE_RULES, _projection_state_path, core_rules_text, init_project, install,
    projection_is_verified, projection_plan,
)


class CoreRulesProjectionTests(unittest.TestCase):
    def test_rules_document_contains_every_rule_in_readme_order_with_local_links(self) -> None:
        text = core_rules_text(framework_root())
        rules = framework_root() / "core" / "rules"
        titles = [(rules / name).read_text(encoding="utf-8").splitlines()[0][2:]
                  for name in ("minimum-change.md", "evidence.md", "instructions.md")]
        positions = [text.index("\n## " + title + "\n") for title in titles]
        self.assertEqual(sorted(positions), positions)
        self.assertNotIn(".md)", text)
        # A rule with a condition is named with it at startup; only its text waits.
        self.assertNotIn("\n## Spec Kit\n", text)
        self.assertRegex(text, r"\n- `security\.md`: when ")
        self.assertIn("- `artifact-authority.md`: before you edit a generated", text)
        self.assertIn("`references/rules` of the `orchestration` skill", text)
        # Every session reads this document, so its size is part of the contract.
        self.assertLess(len(text.encode("utf-8")), 10_000)
        self.assertIn("](#human-merge)", text)
        self.assertIn("persisted-data compatibility", text)
        self.assertIn("deferred tasks", text)
        for statement in (
            "Preserve observable runtime behavior unless the task explicitly authorizes a change",
            "impact that has not been verified is treated as breaking",
            "The upstream change lands first in its own pull request",
            "Remove a duplicated instruction only after delivery of its canonical replacement",
            "the configured `deferred-tasks` project contract slot",
        ):
            self.assertIn(statement, text)

    def test_rules_document_rewrites_anchored_links_and_rejects_bad_sets(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            rules = Path(temporary) / "core" / "rules"
            rules.mkdir(parents=True)
            (rules / "README.md").write_text("# Rules\n\n- `first.md`\n- `second-rule.md`\n", encoding="utf-8")
            (rules / "first.md").write_text("# First\n\nSee [second](second-rule.md) and [part](second-rule.md#part).\n",
                                            encoding="utf-8")
            (rules / "second-rule.md").write_text("# Second_rule\n\n## Part\n", encoding="utf-8")
            text = core_rules_text(Path(temporary))
            self.assertIn("](#second_rule)", text)
            self.assertIn("](#part)", text)
            self.assertNotIn(".md", text.split("\n", 3)[3])
            (rules / "first.md").write_text("# First\n\nSee [gone](gone.md).\n", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                core_rules_text(Path(temporary))
            (rules / "third.md").write_text("# Third\n", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                core_rules_text(Path(temporary))

    def test_links_between_startup_and_on_demand_rules_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            rules = Path(temporary) / "core" / "rules"
            rules.mkdir(parents=True)
            (rules / "README.md").write_text("- `always.md`\n- `later.md`: when needed\n", encoding="utf-8")
            (rules / "always.md").write_text("# Always\n", encoding="utf-8")
            (rules / "later.md").write_text("# Later\n\nBody.\n", encoding="utf-8")
            text = core_rules_text(Path(temporary))
            self.assertIn("- `later.md`: when needed", text)
            self.assertNotIn("Body.", text)
            for name, target in (("always.md", "later.md"), ("later.md", "always.md")):
                original = (rules / name).read_text(encoding="utf-8")
                (rules / name).write_text(original + f"See [it]({target}).\n", encoding="utf-8")
                with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, "read on demand"):
                    core_rules_text(Path(temporary))
                (rules / name).write_text(original, encoding="utf-8")

    def test_every_host_installs_the_text_of_the_on_demand_rules(self) -> None:
        names = {"artifact-authority.md", "security.md", "integrations.md", "learning.md", "spec-kit.md"}
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="OnDemandRules")
            for host, skills in (("claude-code", ".claude/skills"), ("copilot", ".github/skills"),
                                 ("codex", ".agents/skills")):
                install(host, project, components=["skills"])
                folder = project / skills / "orchestration/references/rules"
                with self.subTest(host=host):
                    self.assertEqual(names, {path.name for path in folder.iterdir()})
                    for name in names:
                        self.assertEqual((framework_root() / "core/rules" / name).read_text(encoding="utf-8"),
                                         (folder / name).read_text(encoding="utf-8"))
                    self.assertTrue(projection_is_verified(projection_plan(host, project, components=["skills"])))

    def test_each_host_loads_the_rules_at_startup(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="CoreRules")
            expected = core_rules_text(framework_root(), "human-only")
            install("claude-code", project, components=["skills"])
            self.assertEqual(expected, (project / CLAUDE_CORE_RULES).read_text(encoding="utf-8"))
            install("copilot", project, components=["skills"])
            copilot = (project / COPILOT_CORE_RULES).read_text(encoding="utf-8")
            self.assertTrue(copilot.startswith('---\napplyTo: "**"\n---\n\n'))
            self.assertTrue(copilot.endswith(expected))
            install("codex", project, components=["config"])
            config = tomllib.loads((project / ".codex/config.toml").read_text(encoding="utf-8"))
            self.assertIn(expected.strip(), config["developer_instructions"])
            for host, path in (("claude-code", CLAUDE_CORE_RULES), ("copilot", COPILOT_CORE_RULES)):
                with self.subTest(host=host):
                    self.assertIn(path, read_json(_projection_state_path(project, host))["files"])
                    self.assertTrue(projection_is_verified(projection_plan(host, project, components=["skills"])))
            (project / COPILOT_CORE_RULES).write_text("edited\n", encoding="utf-8")
            self.assertFalse(projection_is_verified(projection_plan("copilot", project, components=["skills"])))

    def test_agents_only_install_does_not_write_rules(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="CoreRulesAgents")
            install("claude-code", project, components=["agents"])
            install("copilot", project, components=["agents"])
            self.assertFalse((project / CLAUDE_CORE_RULES).exists())
            self.assertFalse((project / COPILOT_CORE_RULES).exists())


if __name__ == "__main__":
    unittest.main()
