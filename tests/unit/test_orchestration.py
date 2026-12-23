from __future__ import annotations

import tempfile
import tomllib
import unittest
from pathlib import Path

from embraion.common import framework_root, read_yaml, write_yaml
from embraion.project import _agent_instructions, init_project, install, load_agents
from embraion.runtime import route
from embraion.validation import find_model_agnostic_violations


CORE_ROLES = {
    "lead", "worker", "reviewer", "architect", "analyst", "validator",
    "researcher", "steward",
}
SPECIALISTS = CORE_ROLES - {"lead"}


class OrchestrationTests(unittest.TestCase):
    def test_projected_contract_links_resolve_to_embedded_section(self) -> None:
        for host, directory in (
            ("codex", ".agents/skills"),
            ("copilot", ".github/skills"),
            ("claude-code", ".claude/skills"),
        ):
            with self.subTest(host=host), tempfile.TemporaryDirectory() as temporary:
                project = Path(temporary)
                init_project(project, name="ContractLink")
                install(host, project, components=["skills"])
                entry = (project / directory / "orchestration/SKILL.md").read_text(encoding="utf-8")
                self.assertIn("(references/delegation.md)", entry)
                content = (project / directory / "orchestration/references/delegation.md").read_text(encoding="utf-8")
                self.assertIn("## Assignment routing contract", content)
                self.assertIn(
                    "[canonical orchestration skill](#assignment-routing-contract)", content
                )
                self.assertNotIn("(../../core/skills/orchestration/SKILL.md)", content)
                if host == "codex":
                    install(host, project, components=["config"])
                    instructions = self._config(project)["developer_instructions"]
                    self.assertIn("`.agents/skills/orchestration/SKILL.md`", instructions)
                    self.assertNotIn("](../", instructions)

    def _lead(self) -> dict:
        return read_yaml(framework_root() / "core/agents/lead.yaml")

    def _assert_semantic_clause(self, clauses: list[str], *terms: str) -> None:
        self.assertTrue(
            any(all(term in clause.lower() for term in terms) for clause in clauses),
            f"Missing semantic clause containing {terms!r}",
        )

    def _config(self, project: Path) -> dict:
        return tomllib.loads(
            (project / ".codex/config.toml").read_text(encoding="utf-8")
        )

    def _assert_root_contract(self, project: Path) -> None:
        """Codex starts with a pointer to the skill, and the skill carries the whole Lead contract."""
        config = self._config(project)
        startup = config["developer_instructions"]
        self.assertIn("`.agents/skills/orchestration/SKILL.md`", startup)
        self.assertIn("standing request to spawn agents", startup)
        # Codex reads this text in every session.
        self.assertLess(len(startup.encode("utf-8")), 12_000)
        instructions = (project / ".agents/skills/orchestration/SKILL.md").read_text(encoding="utf-8")
        lead = self._lead()
        self.assertIn(lead["purpose"], instructions)
        for section in ("responsibilities", "restrictions"):
            for clause in lead[section]:
                with self.subTest(section=section, clause=clause):
                    self.assertIn(clause, instructions)
        self.assertTrue(config["agents"]["enabled"])

    def test_canonical_roles_remain_model_neutral_and_discoverable(self) -> None:
        root = framework_root()
        agents = load_agents(root)
        self.assertEqual(CORE_ROLES, {agent["id"] for agent in agents})
        catalog = read_yaml(root / "core/catalog.yaml")
        self.assertEqual(
            CORE_ROLES,
            {item["id"] for item in catalog["capabilities"] if item["type"] == "agent"},
        )
        for agent in agents:
            with self.subTest(role=agent["id"]):
                self.assertIs(True, agent["model-neutral"])
                self.assertFalse(
                    {"model", "deployment", "effort", "route-class"} & agent.keys()
                )
                if agent["id"] != "lead":
                    self.assertIn("do not recursively delegate", agent["restrictions"])
        self.assertEqual([], find_model_agnostic_violations(root))

    def test_lead_semantics_are_proportional_and_preserve_authority(self) -> None:
        lead = self._lead()
        responsibilities = lead["responsibilities"]
        for terms in (
            ("each engineering request", "scope", "risk", "ownership", "route class"),
            ("smallest useful role set", "trivial", "directly", "material value"),
            ("proactively delegate", "specialized", "materially improve"),
            ("fits in one context yourself", "delegate only where it adds material value"),
            ("decides architecture, ownership, or dependency direction", "read-only architect analysis",
             "before implementation", "size of the diff does not settle this"),
            ("roles by purpose", "architect", "researcher", "steward", "validator"),
            ("each concrete delegated assignment", "classify", ".embraion/**", "host"),
            ("role", "access", "route class", "model selection", "independent"),
            ("parallelize", "independent writes", "serialize", "shared contracts"),
            ("fresh proportional validation", "project profiles", "pass", "fail", "skip", "infrastructure"),
            ("independent read-only reviewer", "completed substantial", "before final acceptance", "policy"),
            ("material findings", "fresh affected required checks", "re-review of what changed", "exact final commit"),
            ("integrate", "final acceptance authority", "delivery responsibility"),
        ):
            with self.subTest(terms=terms):
                self._assert_semantic_clause(responsibilities, *terms)
        self._assert_semantic_clause(
            lead["restrictions"], "ceremony", "trivial", "material benefit"
        )
        self._assert_semantic_clause(
            lead["restrictions"], "missing", "historical", "fresh pass"
        )
        self._assert_semantic_clause(
            lead["restrictions"], "implementation owner", "independent reviewer"
        )

    def test_workflows_reference_canonical_lead_and_review_policy(self) -> None:
        root = framework_root()
        for name in ("engineering", "review"):
            text = (root / f"core/workflows/{name}.md").read_text(encoding="utf-8")
            with self.subTest(workflow=name):
                self.assertIn("../agents/lead.yaml", text)
                self.assertIn("../rules/review.md", text)
                self.assertIn("final acceptance", text)

    def test_review_lifecycle_projects_to_every_host_and_reviewer_profile(self) -> None:
        host_paths = (
            ("codex", ".agents/skills", ".codex/agents/reviewer.toml"),
            ("copilot", ".github/skills", ".github/agents/reviewer.agent.md"),
            ("claude-code", ".claude/skills", ".claude/agents/reviewer.md"),
        )
        for host, skill_path, reviewer_path in host_paths:
            with self.subTest(host=host), tempfile.TemporaryDirectory() as temporary:
                project = Path(temporary)
                init_project(project, name="ReviewLifecycle")
                install(host, project, components=["skills", "agents"])

                orchestration = (
                    project / skill_path / "orchestration/SKILL.md"
                ).read_text(encoding="utf-8").lower()
                lifecycle = orchestration.split("## review lifecycle and authority", 1)[1]
                for phrase in (
                    "impact-required tests and ci",
                    "self-review the full cumulative diff and related code",
                    "pending, missing, failing, stale, or unavailable required evidence",
                    "different read-only agent", "same authorized host",
                    "covers only what changed since the confirmed commit and what the change affects",
                    "every new commit needs this confirmation, however small",
                    "current full pr source head sha", "the reviewed base",
                    "reviewer confirmation does not authorize merge or release",
                    "separate user approval", "optional github `--require-review` gate",
                ):
                    with self.subTest(host=host, phrase=phrase):
                        self.assertIn(phrase, lifecycle)
                self.assertLess(
                    lifecycle.index("impact-required tests and ci"),
                    lifecycle.index("self-review the full cumulative diff and related code"),
                )
                self.assertLess(
                    lifecycle.index("self-review the full cumulative diff and related code"),
                    lifecycle.index("dispatch a different read-only agent"),
                )
                self.assertNotIn("(../../workflows/review.md)", lifecycle)
                # Lead needs the receipt before it creates a worktree, also when it delegates nothing.
                start = orchestration.split("## start", 1)[1].split("## delegation", 1)[0]
                self.assertIn("embraion worktree register", start)
                delegation = (project / skill_path / "orchestration/references/delegation.md").read_text(
                    encoding="utf-8").lower()
                self.assertIn("record a capability limitation and block that dispatch", delegation)

                reviewer = (project / reviewer_path).read_text(encoding="utf-8").lower()
                for phrase in (
                    "author self-review before reviewing", "full cumulative diff",
                    "current full pr source head sha", "reviewed base/diff",
                    "review only what changed since the confirmed commit", "confirm the new exact head",
                    "do not implement fixes", "do not waive required checks",
                    "do not review as the author or remediator", "read-only",
                    "same authorized host", "merge or release authority",
                ):
                    with self.subTest(host=host, reviewer_phrase=phrase):
                        self.assertIn(phrase, reviewer)
                if host == "codex":
                    profile = tomllib.loads((project / reviewer_path).read_text(encoding="utf-8"))
                    self.assertEqual("read-only", profile["sandbox_mode"])
                    install(host, project, components=["config"])
                    root = self._config(project)["developer_instructions"].lower()
                    self.assertIn("## independent review", root)
                    self.assertIn("confirmation of the exact final head commit", root)

    def test_review_rule_keeps_exact_head_confirmation_and_narrows_the_repeat(self) -> None:
        rule = (framework_root() / "core/rules/review.md").read_text(encoding="utf-8").lower()
        for phrase in (
            "every pull request and every substantial code or configuration change",
            "a required check is never waived", "different agent from anyone who wrote or fixed the change, read-only, in the same authorized host",
            "the first review covers the full change",
            "every later commit or base change needs a new confirmation of the exact final head commit",
            "covers only what changed since the confirmed commit and what the change affects",
            "does not authorize merge or release",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, rule)

    def test_core_guidance_names_the_host_for_projection_verify(self) -> None:
        for path in sorted((framework_root() / "core").rglob("*")):
            if path.suffix not in {".md", ".yaml"}:
                continue
            for line in path.read_text(encoding="utf-8").splitlines():
                if "embraion projection verify" in line:
                    with self.subTest(path=path.name, line=line.strip()):
                        self.assertIn("embraion projection verify --host", line)

    def test_only_lead_is_pointed_at_the_routing_configuration_skill(self) -> None:
        for agent in load_agents(framework_root()):
            with self.subTest(role=agent["id"]):
                self.assertEqual(agent["id"] == "lead",
                                 "routing-configuration skill" in _agent_instructions(agent))

    def test_claude_entry_point_excludes_subagents_from_the_lead_role(self) -> None:
        text = (framework_root() / "adapters/claude-code/activation.md").read_text(encoding="utf-8")
        self.assertLess(text.index("started as a subagent"), text.index("orchestration/SKILL.md"))

    def test_codex_dispatch_contract_maps_resolved_routes_to_spawn_fields(self) -> None:
        root = framework_root()
        text = (root / "adapters/codex/orchestration.md").read_text(encoding="utf-8").lower()
        for phrase in (
            "canonical orchestration skill", "agent_type", "reasoning_effort",
            "collaboration.spawn_agent", "fork_turns", "'none'", "cannot accept overrides",
            "capability limitations", "model-neutral", "effective settings",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        contract = (root / "core/skills/orchestration/references/delegation.md").read_text(encoding="utf-8").lower()
        for phrase in ("every new delegated assignment", "before dispatch", "host-default inheritance",
                       "model-only or effort-only", "capability limitation", "fresh privacy/access",
                       "prepared plan", "verify the applied selection"):
            with self.subTest(core_phrase=phrase):
                self.assertIn(phrase, contract)

    def test_empty_project_agents_preserve_root_lead_and_core_specialists(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="OrchestrationRegression")
            self.assertEqual({"agents": []}, read_yaml(project / ".embraion/agents.yaml"))
            install("codex", project)

            self.assertEqual(
                CORE_ROLES,
                {agent["id"] for agent in load_agents(framework_root(), project)},
            )
            self._assert_root_contract(project)
            instructions = (project / ".agents/skills/orchestration/references/delegation.md").read_text(
                encoding="utf-8").lower()
            for phrase in (
                "selected candidate", "collaboration.spawn_agent",
                "reasoning_effort", "fork_turns", "host-default inheritance",
                "capability limitation",
            ):
                with self.subTest(generated_dispatch_clause=phrase):
                    self.assertIn(phrase, instructions)
            profiles = project / ".codex/agents"
            self.assertEqual(SPECIALISTS, {path.stem for path in profiles.glob("*.toml")})
            self.assertFalse((profiles / "lead.toml").exists())
            for path in profiles.glob("*.toml"):
                profile = tomllib.loads(path.read_text(encoding="utf-8"))
                with self.subTest(role=path.stem):
                    self.assertNotIn("model", profile)
                    self.assertNotIn("model_reasoning_effort", profile)
                    self.assertIn("do not recursively delegate", profile["developer_instructions"])
            reviewer = tomllib.loads((profiles / "reviewer.toml").read_text(encoding="utf-8"))
            self.assertEqual("read-only", reviewer["sandbox_mode"])

    def test_project_agents_are_additive_without_replacing_orchestration(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="AdditiveOrchestration")
            responsibility = "implement project-owned fixture behavior"
            write_yaml(project / ".embraion/agents.yaml", {
                "agents": [{
                    "id": "project-worker",
                    "extends": "worker",
                    "purpose": "Implement fixture-specific behavior.",
                    "access": "workspace-write",
                    "responsibilities": [responsibility],
                }],
            })
            install("codex", project)
            self._assert_root_contract(project)
            profiles = project / ".codex/agents"
            self.assertEqual(
                SPECIALISTS | {"project-worker"},
                {path.stem for path in profiles.glob("*.toml")},
            )
            profile = tomllib.loads((profiles / "project-worker.toml").read_text(encoding="utf-8"))
            self.assertEqual("workspace-write", profile["sandbox_mode"])
            self.assertIn(responsibility, profile["developer_instructions"])
            self.assertIn("do not recursively delegate", profile["developer_instructions"])
            self.assertNotIn("model", profile)

    def test_same_role_uses_assignment_route_and_project_owned_selection(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="AssignmentRouting")
            selectors = {
                "bounded-read": "project-read-selector",
                "complex": "project-complex-selector",
            }
            efforts = {"bounded-read": "low", "complex": "high"}
            write_yaml(project / ".embraion/routing.yaml", {
                "overrides": {"codex": {"routes": {
                    classification: {"model": selector, "effort": efforts[classification]}
                    for classification, selector in selectors.items()
                }}},
            })
            for classification, selector in selectors.items():
                result = route(
                    "codex", classification, "PUBLIC", role="architect",
                    access="inspect", project=project,
                )
                with self.subTest(assignment_route=classification):
                    self.assertEqual("architect", result["role"])
                    self.assertEqual(classification, result["route"])
                    self.assertEqual(selector, result["model"])
                    self.assertEqual(efforts[classification], result["effort"])
                    self.assertEqual("project-override", result["resolution"])
            install("codex", project)
            config = self._config(project)
            self._assert_root_contract(project)
            self.assertNotIn("model", config)
            self.assertNotIn("default_subagent_model", config["agents"])
            self.assertNotIn("default_subagent_reasoning_effort", config["agents"])
            for selector in selectors.values():
                self.assertNotIn(selector, config["developer_instructions"])
                for profile in (project / ".codex/agents").glob("*.toml"):
                    self.assertNotIn(selector, profile.read_text(encoding="utf-8"))
    def test_host_default_and_effort_only_project_override_are_distinct(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            init_project(project, name="EffortOnlyRouting")
            default = route(
                "codex", "bounded-read", "PUBLIC", role="worker",
                access="inspect", project=project,
            )
            self.assertEqual("host-default", default["resolution"])
            self.assertIsNone(default["model"])

            write_yaml(project / ".embraion/routing.yaml", {
                "overrides": {"codex": {"routes": {
                    "bounded-read": {"effort": "high"},
                }}},
            })
            effort_only = route(
                "codex", "bounded-read", "PUBLIC", role="worker",
                access="inspect", project=project,
            )
            self.assertEqual("project-override", effort_only["resolution"])
            self.assertIsNone(effort_only["model"])
            self.assertEqual("high", effort_only["effort"])


if __name__ == "__main__":
    unittest.main()
