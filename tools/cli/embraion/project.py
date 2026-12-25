from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import tomllib
from copy import deepcopy
from pathlib import Path
from typing import Any, Iterator

import yaml
from jsonschema import Draft202012Validator

from . import __version__
from .artifacts import resolve_release_artifact
from .contracts import default_project_contract_slots
from .common import (
    atomic_write_bytes,
    framework_root,
    framework_version,
    project_root,
    read_json,
    read_yaml,
    write_json,
    write_yaml,
)
from .codex_config import codex_root_findings, merge_codex_config, orchestration_block
from .capabilities import projected_skills, read_external_capabilities
from .policy import read_agents_config
from .versioning import ensure_cached_runtime


HOST_SKILL_DIRECTORIES = {
    "codex": Path(".agents") / "skills",
    "copilot": Path(".github") / "skills",
    "claude-code": Path(".claude") / "skills",
}

HOST_COMPONENTS = {
    "codex": ("config", "agents", "skills"),
    "copilot": ("agents", "skills"),
    "claude-code": ("agents", "skills", "scoped-agents", "hooks", "permissions"),
    "portable": ("bundle",),
}

# Files under a reserved name prefix are produced only by the projection.
RESERVED_PROJECTION_FILES = {
    "claude-code": {"scoped-agents": (".claude/agents", "embraion--*.md")},
}

HOST_DEFAULT_COMPONENTS = {
    "claude-code": ("agents", "skills"),
}

HOST_ACCESS_PROJECTIONS = {
    "codex": {
        "read-only": {"sandbox_mode": "read-only"},
        "workspace-write": {"sandbox_mode": "workspace-write"},
    },
    "copilot": {
        "read-only": {"tools": ("read", "search")},
        "workspace-write": {"tools": ("read", "search", "edit", "execute")},
    },
    "claude-code": {
        "read-only": {"tools": ("Read", "Grep", "Glob")},
        "workspace-write": {
            "tools": ("Read", "Grep", "Glob", "Write", "Edit", "Bash"),
        },
    },
}

_LOCAL_STATE_GITIGNORE = """# Local EmbrAIon runtime state
state/
cache/
"""

CODEX_CONFIG_PATH = ".codex/config.toml"
CODEX_CONFIG_MODES = {"replace", "merge"}


def _normalize_components(
    host: str,
    components: list[str] | tuple[str, ...] | None,
) -> tuple[str, ...]:
    supported = HOST_COMPONENTS.get(host)
    if supported is None:
        raise RuntimeError(f"Unsupported host: {host}")
    if host != "portable" and ("skills" not in supported or host not in HOST_SKILL_DIRECTORIES):
        raise RuntimeError(f"Host '{host}' must project the Core routing-authority skill.")

    if not components:
        return HOST_DEFAULT_COMPONENTS.get(host, supported)

    requested = tuple(dict.fromkeys(str(item) for item in components))
    invalid = [item for item in requested if item not in supported]
    if invalid:
        raise RuntimeError(
            f"Host '{host}' does not support projection component(s): "
            + ", ".join(invalid)
            + f". Supported: {', '.join(supported)}."
        )
    return requested


def _select_components(
    host: str,
    components: list[str] | tuple[str, ...] | None,
    project: Path,
    destination: Path,
) -> tuple[str, ...]:
    """Add the Claude permission rules to a default selection when the project needs them.

    Protected paths need the rules; recorded rules need the component to be retired.
    The rules are anchored at the project root, so another destination cannot hold them.
    """
    from .protected_paths import managed_permissions_record, protected_patterns

    selected = _normalize_components(host, components)
    if host != "claude-code":
        return selected
    at_root = _projection_destination_id(project, destination) == "root"
    if components:
        if "permissions" in selected and not at_root:
            raise RuntimeError("The permissions component can only be installed into the project root.")
        return selected
    if at_root and (protected_patterns(project)
                    or managed_permissions_record(_load_projection_state(project, host, destination))):
        selected += ("permissions",)
    return selected


def default_projection_components(host: str, destination: Path) -> tuple[str, ...]:
    """Return the components that `embraion install` selects when none are named."""
    destination = _canonical_projection_destination(destination)
    return _select_components(host, None, project_root(destination), destination)


def _component_for_path(host: str, relative: str) -> str | None:
    normalized = relative.replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]

    if host == "codex":
        if normalized == ".codex/config.toml":
            return "config"
        if normalized.startswith(".codex/agents/"):
            return "agents"
        if normalized.startswith(".agents/skills/"):
            return "skills"
    elif host == "copilot":
        if normalized.startswith(".github/agents/"):
            return "agents"
        if normalized.startswith(".github/skills/") or normalized == COPILOT_CORE_RULES:
            return "skills"
    elif host == "claude-code":
        if normalized == CLAUDE_SETTINGS:
            return "hooks"
        if normalized.startswith(".claude/agents/embraion--") and normalized.endswith(".md"):
            return "scoped-agents"
        if normalized == ".claude/embraion-native.json":
            return "scoped-agents"
        if normalized.startswith(".claude/agents/"):
            return "agents"
        if normalized in (".claude/rules/embraion.md", CLAUDE_CORE_RULES):
            return "skills"
        if normalized.startswith(".claude/skills/"):
            return "skills"
    elif host == "portable" and normalized.startswith("embraion/"):
        return "bundle"

    return None


def _validate_codex_config_mode(
    host: str,
    components: tuple[str, ...],
    mode: str,
) -> str:
    if mode not in CODEX_CONFIG_MODES:
        raise RuntimeError(
            f"Unsupported Codex config mode '{mode}'. "
            f"Expected one of: {', '.join(sorted(CODEX_CONFIG_MODES))}."
        )
    if mode == "merge" and (host != "codex" or "config" not in components):
        raise RuntimeError(
            "--config-mode merge is only valid for the Codex config component."
        )
    return mode




def projection_is_verified(plan: dict[str, Any], *, strict_root: bool | None = None) -> bool:
    if strict_root is None:
        strict_root = bool(plan.get("strict-root"))
    if strict_root and plan.get("root-findings"):
        return False
    return not any(
        plan.get(key)
        for key in (
            "create",
            "update",
            "conflict",
            "obsolete-owned",
            "obsolete-modified",
        )
    )


def _default_project_overlay(name: str) -> dict[str, Any]:
    return {
        "framework": {
            "repository": "GORYNED/EmbrAIon",
            "version": __version__,
        },
        "project": {"name": name},
        "capabilities": {},
        "housekeeping": {
            "on-task-start": False,
            "local-branches": True,
            "remote-branches": False,
            "worktrees": True,
            "preserve-branches": [],
        },
    }


def _default_routing_config() -> dict[str, Any]:
    return {"overrides": {}}


def _default_deployments_config() -> dict[str, Any]:
    return {"providers": {}, "deployments": {}}


def _default_knowledge_config() -> dict[str, Any]:
    return {"slots": default_project_contract_slots()}


def _default_validation_config() -> dict[str, Any]:
    return {
        "profiles": {
            "fast": [],
            "affected": [],
            "full": [],
        }
    }


def _default_agents_config() -> dict[str, Any]:
    return {"agents": []}


def _default_policy_config() -> dict[str, Any]:
    return {
        "sources": {
            "canonical": [],
            "protected": [],
            "generated": [],
            "external": [],
        },
        "review": {"substantial-required": True},
        "privacy": {"default-class": "PRIVATE"},
        "enforcement": {
            "enabled": False,
            "validation-profile": "affected",
            "require-review": False,
        },
    }


def init_project(path: Path, name: str | None = None, force: bool = False) -> Path:
    destination = path.resolve()
    manifest = destination / ".embraion" / "project.yaml"
    routing = destination / ".embraion" / "routing.yaml"
    deployments = destination / ".embraion" / "deployments.yaml"
    policy = destination / ".embraion" / "policy.yaml"
    knowledge = destination / ".embraion" / "knowledge.yaml"
    validation = destination / ".embraion" / "validation.yaml"
    agents = destination / ".embraion" / "agents.yaml"

    if manifest.exists() and not force:
        raise RuntimeError(f"{manifest} already exists; use --force to replace it.")

    if routing.exists() and not force:
        raise RuntimeError(f"{routing} already exists; use --force to replace it.")

    if deployments.exists() and not force:
        raise RuntimeError(f"{deployments} already exists; use --force to replace it.")

    if policy.exists() and not force:
        raise RuntimeError(f"{policy} already exists; use --force to replace it.")

    if knowledge.exists() and not force:
        raise RuntimeError(f"{knowledge} already exists; use --force to replace it.")

    if validation.exists() and not force:
        raise RuntimeError(f"{validation} already exists; use --force to replace it.")

    if agents.exists() and not force:
        raise RuntimeError(f"{agents} already exists; use --force to replace it.")

    write_yaml(manifest, _default_project_overlay(name or destination.name))
    write_yaml(routing, _default_routing_config())
    write_yaml(deployments, _default_deployments_config())
    write_yaml(policy, _default_policy_config())
    write_yaml(knowledge, _default_knowledge_config())
    write_yaml(validation, _default_validation_config())
    write_yaml(agents, _default_agents_config())

    local_ignore = destination / ".embraion" / ".gitignore"
    if not local_ignore.exists():
        local_ignore.write_text(_LOCAL_STATE_GITIGNORE, encoding="utf-8")

    return manifest


def _merge_missing_defaults(
    current: dict[str, Any],
    defaults: dict[str, Any],
) -> dict[str, Any]:
    merged = dict(current)
    for key, default in defaults.items():
        if key not in merged:
            merged[key] = default
            continue

        existing = merged[key]
        if isinstance(existing, dict) and isinstance(default, dict):
            merged[key] = _merge_missing_defaults(existing, default)

    return merged


def _config_upgrade_inputs(
    destination: Path,
    *,
    version: str,
) -> dict[Path, tuple[dict[str, Any], Path]]:
    config_root = destination / ".embraion"
    manifest = config_root / "project.yaml"
    raw_manifest = read_yaml(manifest)
    if raw_manifest is None:
        raw_manifest = {}
    if not isinstance(raw_manifest, dict):
        raise RuntimeError(f"Invalid project configuration mapping: {manifest}")

    project_name = str(
        (raw_manifest.get("project") or {}).get("name")
        or destination.name
    )
    project_defaults = _default_project_overlay(project_name)
    project_defaults["framework"]["version"] = version

    definitions = {
        manifest: (project_defaults, Path("schemas/project.schema.json")),
        config_root / "routing.yaml": (
            _default_routing_config(),
            Path("schemas/routing.schema.json"),
        ),
        config_root / "deployments.yaml": (
            _default_deployments_config(),
            Path("schemas/deployments.schema.json"),
        ),
        config_root / "policy.yaml": (
            _default_policy_config(),
            Path("schemas/policy.schema.json"),
        ),
        config_root / "knowledge.yaml": (
            _default_knowledge_config(),
            Path("schemas/knowledge.schema.json"),
        ),
        config_root / "validation.yaml": (
            _default_validation_config(),
            Path("schemas/validation.schema.json"),
        ),
        config_root / "agents.yaml": (
            _default_agents_config(),
            Path("schemas/agents.schema.json"),
        ),
    }

    external_inventory = config_root / "external-capabilities.yaml"
    if external_inventory.exists() or external_inventory.is_symlink():
        definitions[external_inventory] = (
            {"schema-version": 1, "capabilities": []},
            Path("schemas/external-capabilities.schema.json"),
        )

    # Missing modular files are safe to materialize from framework defaults.
    # This keeps version-only legacy overlays upgradeable without a manual migration.
    return definitions


def _validate_upgrade_candidate(
    path: Path,
    data: dict[str, Any],
    schema_path: Path,
) -> None:
    schema = read_json(framework_root() / schema_path)
    validator = Draft202012Validator(schema)
    errors = sorted(
        validator.iter_errors(data),
        key=lambda item: list(item.absolute_path),
    )
    if not errors:
        return

    formatted: list[str] = []
    for error in errors:
        location = ".".join(str(part) for part in error.absolute_path) or "<root>"
        formatted.append(f"{location}: {error.message}")

    raise RuntimeError(
        f"Cannot safely update {path}: current values are incompatible with "
        "the target configuration contract; " + "; ".join(formatted)
    )


def normalize_project_config(
    path: Path,
    *,
    version: str,
    artifact: dict[str, object] | None = None,
) -> list[Path]:
    destination = path.resolve()
    manifest = destination / ".embraion" / "project.yaml"
    if not manifest.is_file():
        raise RuntimeError(f"Missing {manifest}; run 'embraion init' first.")

    definitions = _config_upgrade_inputs(destination, version=version)
    candidates: dict[Path, dict[str, Any]] = {}
    originals: dict[Path, dict[str, Any]] = {}
    external_inventory = destination / ".embraion" / "external-capabilities.yaml"
    has_external_inventory = external_inventory in definitions
    validated_external = (
        read_external_capabilities(framework_root(), destination)
        if has_external_inventory else None
    )

    for config_path, (defaults, schema_path) in definitions.items():
        loaded = (validated_external if config_path == external_inventory
                  else read_yaml(config_path) if config_path.is_file() else {})
        if loaded is None:
            loaded = {}
        if not isinstance(loaded, dict):
            raise RuntimeError(
                f"Invalid project configuration mapping: {config_path}"
            )

        originals[config_path] = deepcopy(loaded)
        candidate = _merge_missing_defaults(deepcopy(loaded), defaults)

        if config_path == manifest:
            framework = dict(candidate.get("framework") or {})
            framework["repository"] = "GORYNED/EmbrAIon"
            framework["version"] = version
            if artifact is not None:
                framework["artifact"] = dict(artifact)
            candidate["framework"] = framework

        if config_path == external_inventory:
            try:
                _validate_upgrade_candidate(config_path, candidate, schema_path)
            except RuntimeError as error:
                raise RuntimeError("Cannot safely update external capability metadata.") from error
        else:
            _validate_upgrade_candidate(config_path, candidate, schema_path)
        candidates[config_path] = candidate

    changed = [
        config_path
        for config_path, candidate in candidates.items()
        if candidate != originals[config_path]
    ]

    # Treat project.yaml as the update commit point: write any compatible
    # modular defaults first, then atomically replace the manifest containing
    # framework.version and framework.artifact together.
    ordered_changed = [
        config_path for config_path in changed if config_path != manifest
    ]
    if manifest in changed:
        ordered_changed.append(manifest)

    for config_path in ordered_changed:
        write_yaml(config_path, candidates[config_path])

    return ordered_changed


def update_project(path: Path, version: str | None = None) -> tuple[str | None, str]:
    destination = path.resolve()
    manifest = destination / ".embraion" / "project.yaml"

    if not manifest.exists():
        raise RuntimeError(f"Missing {manifest}; run 'embraion init' first.")

    data = read_yaml(manifest)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise RuntimeError(f"Invalid project configuration mapping: {manifest}")

    framework = data.get("framework") or {}
    if not isinstance(framework, dict):
        raise RuntimeError(f"Invalid framework section in {manifest}")
    previous = framework.get("version")
    current = str(version or __version__).strip()
    if current != __version__:
        raise RuntimeError(
            "Safe project configuration update currently targets the installed "
            f"EmbrAIon launcher version ({__version__}) only. Install the desired "
            "launcher version first, then run 'embraion update'."
        )

    # Resolve and validate the exact published wheel before mutating project files.
    # A missing release, missing asset, or malformed GitHub digest fails closed.
    artifact = resolve_release_artifact(current)

    recovery = _capture_prior_projection_evidence(
        destination,
        source_version=str(previous or "").strip(),
        target_version=current,
    )
    normalize_project_config(
        destination,
        version=current,
        artifact=artifact,
    )
    _persist_projection_recovery_evidence(destination, recovery)
    return previous, current


PROJECT_AGENT_ACCESS = {"read-only", "workspace-write"}
NON_LEAD_DELEGATION_RESTRICTION = "do not recursively delegate"


def _core_agents(root: Path) -> list[dict[str, Any]]:
    return [read_yaml(path) for path in sorted((root / "core/agents").glob("*.yaml"))]


def _merge_agent_items(*values: Any) -> list[str]:
    merged: list[str] = []
    for value in values:
        for item in value or []:
            text = str(item)
            if text not in merged:
                merged.append(text)
    return merged


def _validate_project_agents_schema(
    root: Path,
    config: dict[str, Any],
) -> None:
    schema = read_json(root / "schemas" / "agents.schema.json")
    validator = Draft202012Validator(schema)
    errors = sorted(
        validator.iter_errors(config),
        key=lambda item: list(item.absolute_path),
    )
    if not errors:
        return

    formatted = []
    for error in errors:
        location = ".".join(str(part) for part in error.absolute_path) or "<root>"
        formatted.append(f"{location}: {error.message}")
    raise RuntimeError(
        "Invalid .embraion/agents.yaml: " + "; ".join(formatted)
    )


def _project_agents(
    root: Path,
    project: Path,
    core_agents: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    config = read_agents_config(project)
    _validate_project_agents_schema(root, config)

    core_by_id = {str(agent["id"]): agent for agent in core_agents}
    project_agents: list[dict[str, Any]] = []
    seen: set[str] = set()

    for definition in config.get("agents") or []:
        agent_id = str(definition["id"])
        if agent_id in core_by_id:
            raise RuntimeError(
                f"Project agent '{agent_id}' conflicts with a Core agent id."
            )
        if agent_id in seen:
            raise RuntimeError(f"Duplicate project agent id: {agent_id}")
        seen.add(agent_id)

        base_id = definition.get("extends")
        base: dict[str, Any] = {}
        if base_id:
            if base_id == "lead":
                raise RuntimeError(
                    f"Project agent '{agent_id}' cannot extend the Core Lead role."
                )
            if base_id not in core_by_id:
                raise RuntimeError(
                    f"Project agent '{agent_id}' extends unknown Core agent "
                    f"'{base_id}'."
                )
            base = core_by_id[base_id]

        access = str(definition["access"])
        if access not in PROJECT_AGENT_ACCESS:
            raise RuntimeError(
                f"Project agent '{agent_id}' has unsupported access '{access}'."
            )
        if base and access != base.get("access"):
            raise RuntimeError(
                f"Project agent '{agent_id}' must preserve access "
                f"'{base.get('access')}' inherited from Core agent '{base_id}'."
            )

        project_agents.append(
            {
                "schema-version": 1,
                "id": agent_id,
                "title": definition.get("title")
                or agent_id.replace("-", " ").title(),
                "purpose": definition["purpose"],
                "access": access,
                "model-neutral": True,
                "responsibilities": _merge_agent_items(
                    base.get("responsibilities"),
                    definition.get("responsibilities"),
                ),
                "restrictions": _merge_agent_items(
                    base.get("restrictions"),
                    [NON_LEAD_DELEGATION_RESTRICTION],
                    definition.get("restrictions"),
                ),
                "triggers": _merge_agent_items(
                    base.get("triggers"),
                    definition.get("triggers"),
                ),
                "outputs": _merge_agent_items(
                    base.get("outputs"),
                    definition.get("outputs"),
                ),
                "extends": base_id,
                "origin": "project",
            }
        )

    return project_agents


def load_agents(
    root: Path,
    project: Path | None = None,
) -> list[dict[str, Any]]:
    core_agents = _core_agents(root)
    if project is None:
        return core_agents
    return core_agents + _project_agents(root, project, core_agents)


def _agent_instructions(agent: dict[str, Any]) -> str:
    lines = [agent.get("purpose", "")]
    # Owner requests go through Lead, so specialists do not need this pointer.
    if agent.get("id") == "lead":
        lines.append("For Product Owner routing or model configuration requests, load the EmbrAIon routing-configuration skill.")

    if agent.get("responsibilities"):
        lines.append("Responsibilities:")
        lines.extend(f"- {value}" for value in agent["responsibilities"])

    if agent.get("restrictions"):
        lines.append("Restrictions:")
        lines.extend(f"- {value}" for value in agent["restrictions"])

    # Project specialists carry their delegation cues into every native profile.
    if agent.get("origin") == "project":
        for key, label in (("triggers", "Triggers"), ("outputs", "Outputs")):
            if agent.get(key):
                lines.append(f"{label}:")
                lines.extend(f"- {value}" for value in agent[key])

    return "\n".join(lines).strip()


def _project_specialists_section(root: Path, project: Path) -> str:
    """Summarize project specialists for Lead; empty when none are declared."""
    if not (project / ".embraion" / "agents.yaml").is_file():
        return ""
    specialists = [agent for agent in load_agents(root, project) if agent.get("origin") == "project"]
    if not specialists:
        return ""
    # List what the project declares; inherited Core cues stay in the role's own profile.
    declared = {str(item["id"]): item for item in read_agents_config(project).get("agents") or []}
    lines = [
        "## Project specialists",
        "",
        "Generated from `.embraion/agents.yaml`. Delegate to a specialist when its triggers match the "
        "assignment; the assignment routing contract still applies.",
        "",
    ]
    for agent in specialists:
        base = f" (extends `{agent['extends']}`)" if agent.get("extends") else ""
        lines.append(f"- `{agent['id']}`{base}: {agent.get('purpose', '')}")
        for key, label in (("triggers", "Triggers"), ("outputs", "Outputs")):
            values = declared[agent["id"]].get(key) or []
            if values:
                lines.append(f"  - {label}: " + "; ".join(str(value) for value in values))
    return "\n".join(lines)


CLAUDE_CORE_RULES = ".claude/rules/embraion-core.md"
CLAUDE_SETTINGS = ".claude/settings.json"
COPILOT_CORE_RULES = ".github/instructions/embraion-core.instructions.md"


ON_DEMAND_RULES = "references/rules"


def _core_rule_conditions(root: Path) -> dict[str, str]:
    """Map each Core rule to the condition for reading it; an empty one means it always applies."""
    rules = root / "core" / "rules"
    listed = re.findall(r"^- `([a-z0-9-]+\.md)`(?:: (.+))?$",
                        (rules / "README.md").read_text(encoding="utf-8"), re.M)
    present = sorted(path.name for path in rules.glob("*.md") if path.name != "README.md")
    if sorted(name for name, _ in listed) != present:
        raise RuntimeError("core/rules/README.md must list every Core rule exactly once.")
    conditions = dict(listed)
    for name in present:
        text = (rules / name).read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([a-z0-9-]+\.md)(?:#[a-z0-9_-]+)?\)", text):
            # The two groups are delivered in different files, so such a link would not resolve.
            if target in conditions and bool(conditions[name] or conditions[target]):
                raise RuntimeError(f"Core rule {name} must not link to {target}: one of them is read on demand.")
    return conditions


def core_rules_text(
    root: Path,
    merge_mode: str | None = None,
    protected: list[str] | None = None,
) -> str:
    """Return the always-loaded Core rules as one instruction document.

    Rules that apply to every task are projected in full into each host's startup
    instructions. A rule that the README lists with a condition is only named here;
    its text goes into the orchestration skill. The README order is canonical. Host
    projections state the merge mode in one line after the merge rule, and end
    with the project's protected paths when it declares any.
    """
    from .protected_paths import protected_paths_section

    rules = root / "core" / "rules"
    conditions = _core_rule_conditions(root)
    parts = [
        "# EmbrAIon Core rules",
        "",
        "Generated from EmbrAIon Core. These rules apply to every task. Project instructions may add "
        "stricter rules or project values, but never weaken these.",
    ]
    for name, condition in conditions.items():
        if condition:
            continue
        text = (rules / name).read_text(encoding="utf-8").strip()
        text = re.sub(r"^(#+) ", lambda match: "#" + match.group(1) + " ", text, flags=re.M)
        text = re.sub(r"\]\(([a-z0-9-]+)\.md(#[a-z0-9_-]+)?\)",
                      lambda match: f"]({match.group(2) or '#' + _rule_anchor(rules / (match.group(1) + '.md'))})", text)
        parts += ["", text]
        if name == "human-merge.md" and merge_mode is not None:
            parts += ["", f"This project's merge mode: `{merge_mode}` (`merge.mode` in `.embraion/policy.yaml`)."]
    if any(conditions.values()):
        parts += ["", "## Rules to read when they apply", "",
                  f"Read the file in `{ON_DEMAND_RULES}` of the `orchestration` skill folder:", ""]
        parts += [f"- `{name}`: {condition}" for name, condition in conditions.items() if condition]
    if section := protected_paths_section(protected or []):
        parts += ["", section]
    return "\n".join(parts) + "\n"


def _project_core_rules(root: Path, project: Path | None) -> str:
    from .protected_paths import protected_patterns

    return core_rules_text(root, _project_merge_mode(project), protected_patterns(project))


def _project_merge_mode(project: Path | None) -> str:
    """Generic output matches a project that keeps the default mode."""
    from .policy import DEFAULT_POLICY, merge_mode

    return DEFAULT_POLICY["merge"]["mode"] if project is None else merge_mode(project)


def _rule_anchor(path: Path) -> str:
    if not path.is_file():
        raise RuntimeError(f"Core rule links to a missing rule: {path.name}")
    title = path.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
    return re.sub(r"[^a-z0-9 _-]", "", title.lower()).replace(" ", "-")


def _projected_orchestration_guidance(root: Path, host: str) -> str:
    guidance = (root / "adapters" / host / "orchestration.md").read_text(encoding="utf-8").strip()
    # The guidance is appended to the file that holds the contract.
    guidance = guidance.replace(
        "(../../core/skills/orchestration/SKILL.md)", "(#assignment-routing-contract)"
    )
    return _pin_core_links(root, guidance)


def _pin_core_links(root: Path, text: str) -> str:
    """Rewrite source-relative Core links, which do not exist in a consumer, to the pinned release."""
    base = f"https://github.com/GORYNED/EmbrAIon/blob/v{framework_version(root)}/"

    def pinned(match: re.Match[str]) -> str:
        relative = match.group(1)
        if not (root / relative.split("#", 1)[0]).is_file():
            raise RuntimeError(f"Adapter guidance links to a missing Core file: {relative}")
        return f"]({base}{relative})"

    return re.sub(r"\]\(\.\./\.\./(core/[^)\s]+)\)", pinned, text)


def _generate_codex(
    root: Path,
    output: Path,
    components: tuple[str, ...],
    project: Path | None = None,
) -> None:
    target = output / ".codex"

    if "config" in components:
        target.mkdir(parents=True, exist_ok=True)
        # The Lead contract and the native guidance load with the orchestration skill.
        instructions = (root / "adapters/codex/activation.md").read_text(encoding="utf-8").strip()
        instructions += "\n\n" + _project_core_rules(root, project)
        config = [
            "developer_instructions = " + json.dumps(orchestration_block(instructions), ensure_ascii=False),
            "",
            "[agents]",
            "enabled = true",
            "max_concurrent_threads_per_session = 3",
            "",
        ]
        (target / "config.toml").write_text("\n".join(config), encoding="utf-8", newline="\n")

    if "agents" not in components:
        return

    agents_target = target / "agents"
    agents_target.mkdir(parents=True, exist_ok=True)
    from .protected_paths import protected_paths_section, protected_patterns

    # Native Codex profiles do not carry the Core rules, so writers need the paths themselves.
    protected = protected_paths_section(protected_patterns(project))

    for agent in load_agents(root, project):
        if agent.get("id") == "lead":
            continue

        access_projection = _host_access_projection("codex", agent)
        instructions = _agent_instructions(agent)
        if protected and agent.get("access") == "workspace-write":
            instructions += "\n\n" + protected

        content = (
            f'name = "{agent["id"]}"\n'
            f'description = {__import__("json").dumps(agent.get("purpose", ""), ensure_ascii=False)}\n'
            f'sandbox_mode = "{access_projection["sandbox_mode"]}"\n'
            f'developer_instructions = {json.dumps(instructions, ensure_ascii=False)}\n'
        )
        (agents_target / f"{agent['id']}.toml").write_text(content, encoding="utf-8", newline="\n")


def _host_access_projection(
    host: str,
    agent: dict[str, Any],
) -> dict[str, Any]:
    host_mappings = HOST_ACCESS_PROJECTIONS.get(host)
    if host_mappings is None:
        raise RuntimeError(
            f"Host '{host}' has no enforceable agent access projection."
        )

    access = str(agent.get("access") or "")
    projection = host_mappings.get(access)
    if projection is None:
        raise RuntimeError(
            f"Agent '{agent.get('id', '<unknown>')}' has unsupported access "
            f"mapping '{access}' for host '{host}'."
        )
    return dict(projection)


def _claude_agent_name(identity: str) -> str:
    """Use machine IDs, not titles containing spaces or slashes, in native names."""
    if len(identity) <= 64:
        return identity
    return identity[:51] + "-" + hashlib.sha256(identity.encode()).hexdigest()[:12]


def _generate_markdown_agents(
    root: Path,
    output: Path,
    host: str,
    project: Path | None = None,
) -> None:
    if host == "copilot":
        target = output / ".github" / "agents"
        suffix = ".agent.md"
    else:
        target = output / ".claude" / "agents"
        suffix = ".md"

    target.mkdir(parents=True, exist_ok=True)

    for agent in load_agents(root, project):
        if agent.get("id") == "lead":
            continue

        lines = [
            "---",
            f"name: {json.dumps(_claude_agent_name(agent['id']) if host == 'claude-code' else str(agent['title']), ensure_ascii=False)}",
            f"description: {__import__('json').dumps(agent.get('purpose', ''), ensure_ascii=False)}",
        ]
        access_projection = _host_access_projection(host, agent)
        tools = access_projection.get("tools")
        if tools:
            lines.append("tools:")
            lines.extend(f"  - {tool}" for tool in tools)
        if host == "copilot":
            lines.append("include-custom-instructions: true")
        lines.extend(
            [
                "---",
                "",
                f"# {agent['title']}",
                "",
                _agent_instructions(agent),
                "",
            ]
        )
        (target / f"{agent['id']}{suffix}").write_text(
            "\n".join(lines), encoding="utf-8", newline="\n"
        )


def _generate_host_skills(root: Path, output: Path, host: str, project: Path | None = None) -> None:
    relative = HOST_SKILL_DIRECTORIES.get(host)
    if relative is None:
        raise RuntimeError(f"Host '{host}' has no routing-authority skill projection.")

    target = output / relative
    target.mkdir(parents=True, exist_ok=True)

    for directory in sorted((root / "core" / "skills").iterdir()):
        if not directory.is_dir() or not (directory / "SKILL.md").is_file():
            continue
        shutil.copytree(directory, target / directory.name, dirs_exist_ok=True)
        # Entry-point text is generated with canonical bytes even when Core was
        # checked out with platform newline conversion.
        entry = target / directory.name / "SKILL.md"
        entry.write_text(entry.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    if project is not None:
        for directory in project_skill_directories(root, project):
            shutil.copytree(directory, target / directory.name)
            entry = target / directory.name / "SKILL.md"
            entry.write_text(entry.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    _append_lead_skill(root, target)
    references = target / "orchestration/references"
    delegation = references / "delegation.md"
    delegation.write_text(
        delegation.read_text(encoding="utf-8") + "\n" + _projected_orchestration_guidance(root, host) + "\n",
        encoding="utf-8", newline="\n")
    for name, condition in _core_rule_conditions(root).items():
        if condition:
            rule = target / "orchestration" / ON_DEMAND_RULES / name
            rule.parent.mkdir(parents=True, exist_ok=True)
            rule.write_text((root / "core/rules" / name).read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    entry = target / "orchestration/SKILL.md"
    content = entry.read_text(encoding="utf-8")
    if project is not None and (specialists := _project_specialists_section(root, project)):
        content += "\n" + specialists + "\n"
    if project is not None and (project / ".embraion" / "report.yaml").is_file():
        from .report import read_report_contract, render_report_guidance

        content += "\n" + render_report_guidance(read_report_contract(project)) + "\n"
    entry.write_text(content, encoding="utf-8", newline="\n")
    if host == "claude-code":
        # A skill description is conditional discovery, not a startup contract.
        # Keep this small entry point owned alongside the skill it activates.
        activation = output / ".claude/rules/embraion.md"
        activation.parent.mkdir(parents=True, exist_ok=True)
        activation.write_text(
            (root / "adapters/claude-code/activation.md").read_text(encoding="utf-8"),
            encoding="utf-8", newline="\n",
        )
        (output / CLAUDE_CORE_RULES).write_text(
            _project_core_rules(root, project), encoding="utf-8", newline="\n")
    elif host == "copilot":
        # Repository instruction files with a global applyTo are attached to every request.
        rules = output / COPILOT_CORE_RULES
        rules.parent.mkdir(parents=True, exist_ok=True)
        rules.write_text('---\napplyTo: "**"\n---\n\n' + _project_core_rules(root, project),
                         encoding="utf-8", newline="\n")


PROJECT_SKILLS = Path(".embraion") / "skills"
_SKILL_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def _core_skill_names(root: Path) -> set[str]:
    return {
        directory.name
        for directory in (root / "core" / "skills").iterdir()
        if directory.is_dir() and (directory / "SKILL.md").is_file()
    }


def project_skill_directories(root: Path, project: Path) -> list[Path]:
    """Return validated project-owned skills from `.embraion/skills/<name>/SKILL.md`.

    Every entry must be a skill directory; links, unsafe names, malformed
    entry points, and Core name collisions fail closed.
    """
    base = project / PROJECT_SKILLS
    if not base.exists() and not base.is_symlink():
        return []
    if base.is_symlink() or not base.is_dir():
        raise RuntimeError(f"{PROJECT_SKILLS.as_posix()} must be a real directory.")
    core = _core_skill_names(root)
    skills: list[Path] = []
    for directory in sorted(base.iterdir()):
        label = f"{PROJECT_SKILLS.as_posix()}/{directory.name}"
        if directory.is_symlink() or not directory.is_dir():
            raise RuntimeError(f"Project skill entry must be a skill directory: {label}")
        name = directory.name
        if len(name) > 64 or not _SKILL_NAME.fullmatch(name):
            raise RuntimeError(f"Project skill name must be lowercase kebab-case (max 64): {label}")
        if name in core:
            raise RuntimeError(f"Project skill '{name}' collides with a Core skill; rename it.")
        if any(path.is_symlink() for path in directory.rglob("*")):
            raise RuntimeError(f"Project skill contains a symbolic link: {label}")
        entry = directory / "SKILL.md"
        if not entry.is_file():
            raise RuntimeError(f"Project skill is missing SKILL.md: {label}")
        text = entry.read_text(encoding="utf-8").replace("\r\n", "\n")
        parts = text.split("---", 2) if text.startswith("---\n") else []
        try:
            metadata = yaml.safe_load(parts[1]) if len(parts) == 3 else None
        except yaml.YAMLError:
            metadata = None
        if (not isinstance(metadata, dict) or metadata.get("name") != name
                or not isinstance(metadata.get("description"), str) or not metadata["description"].strip()):
            raise RuntimeError(
                f"Project skill {label}/SKILL.md needs front matter with name '{name}' and a description."
            )
        skills.append(directory)
    return skills


def _append_lead_skill(root: Path, skills: Path) -> None:
    lead = next(agent for agent in load_agents(root) if agent["id"] == "lead")
    path = skills / "orchestration/SKILL.md"
    content = path.read_text(encoding="utf-8")
    content += "\n## Generated Core Lead contract\n\n" + _agent_instructions(lead) + "\n"
    path.write_text(content, encoding="utf-8", newline="\n")


def _generate_claude_scoped_agents(output: Path, project: Path | None) -> None:
    """Project explicit assignments without changing reusable role profiles."""
    if project is None:
        raise RuntimeError("Claude scoped agents require an initialized project.")

    from .claude_native import (
        configured_assignments,
        definition_digest,
        definition_markdown,
        projection_metadata,
    )

    assignments = configured_assignments(project)
    if not assignments:
        raise RuntimeError(
            "No Claude scoped assignments are configured; add explicit "
            "project assignments before selecting the scoped-agents component."
        )

    target = output / ".claude" / "agents"
    target.mkdir(parents=True, exist_ok=True)
    role_names = {str(agent["id"]) for agent in load_agents(framework_root(), project)}
    written: dict[str, str] = {}
    for assignment in assignments:
        definition = assignment["plan"]["scoped-definition"]
        name = str(definition["name"])
        if len(name) > 64 or not re.fullmatch(r"embraion--[a-z0-9][a-z0-9-]*[a-z0-9]", name):
            raise RuntimeError(f"Unsafe Claude scoped agent name: {name!r}")
        if name in role_names:
            raise RuntimeError(f"Claude scoped agent name collides with a role: {name}")
        digest = definition_digest(definition)
        if name in written:
            if written[name] != digest:
                raise RuntimeError(f"Conflicting Claude scoped agent definition: {name}")
            continue
        written[name] = digest
        (target / f"{name}.md").write_text(
            definition_markdown(definition), encoding="utf-8", newline="\n"
        )

    write_json(output / ".claude" / "embraion-native.json", projection_metadata(assignments))


def _generate_claude_settings(output: Path, components: tuple[str, ...], project: Path | None) -> None:
    """Generate only EmbrAIon's entries; installation merges them into the user's settings."""
    from .claude_hooks import managed_hooks
    from .protected_paths import claude_edit_rules, protected_patterns

    settings: dict[str, Any] = {}
    if "hooks" in components:
        settings["hooks"] = managed_hooks()
    if "permissions" in components:
        settings["permissions"] = {"ask": claude_edit_rules(protected_patterns(project))}
    write_json(output / CLAUDE_SETTINGS, settings)


def _merge_claude_settings(
    existing: str | None,
    generated: dict[str, Any],
    previous: dict[str, Any] | None,
) -> tuple[dict[str, Any], bool]:
    """Merge the generated entries; a component that was not generated stays untouched."""
    from .claude_hooks import merge_hook_settings
    from .protected_paths import managed_permissions_record, merge_permission_settings

    settings, changed = (json.loads(existing) if existing is not None else {}), False
    if "hooks" in generated:
        settings, changed = merge_hook_settings(existing, _managed_hooks_record(previous))
        existing = json.dumps(settings)
    if "permissions" in generated:
        settings, rules_changed = merge_permission_settings(
            existing, generated["permissions"]["ask"], managed_permissions_record(previous))
        changed = changed or rules_changed
    return settings, changed


def _generate_portable(root: Path, output: Path, project: Path | None = None) -> None:
    target = output / "embraion"
    target.mkdir(parents=True, exist_ok=True)

    write_json(
        target / "plugin.json",
        {
            "schemaVersion": 1,
            "name": "EmbrAIon",
            "version": framework_version(root),
            "description": "Portable AI-First Engineering System capability bundle",
        },
    )

    shutil.copy2(root / "core/catalog.yaml", target / "catalog.yaml")
    shutil.copytree(root / "core/skills", target / "skills", dirs_exist_ok=True)
    _append_lead_skill(root, target / "skills")
    for directory in ("agents", "workflows", "rules", "knowledge"):
        shutil.copytree(root / "core" / directory, target / directory, dirs_exist_ok=True)
    shutil.copytree(root / "core/routing", target / "routing", dirs_exist_ok=True)


def generate_host(
    root: Path,
    host: str,
    output: Path,
    components: list[str] | tuple[str, ...] | None = None,
    *,
    project: Path | None = None,
) -> None:
    selected = _normalize_components(host, components)
    if project is not None:
        projected_skills(root, project, host)

    if host == "codex":
        _generate_codex(root, output, selected, project)
        if "skills" in selected:
            _generate_host_skills(root, output, host, project)
    elif host == "copilot":
        if "agents" in selected:
            _generate_markdown_agents(root, output, "copilot", project)
        if "skills" in selected:
            _generate_host_skills(root, output, host, project)
    elif host == "claude-code":
        if "agents" in selected:
            _generate_markdown_agents(root, output, "claude-code", project)
        if "skills" in selected:
            _generate_host_skills(root, output, host, project)
        if "scoped-agents" in selected:
            _generate_claude_scoped_agents(output, project)
        if "hooks" in selected or "permissions" in selected:
            _generate_claude_settings(output, selected, project)
    elif host == "portable":
        if "bundle" in selected:
            _generate_portable(root, output, project)
    else:
        raise RuntimeError(f"Unsupported host: {host}")


def sync(host: str, output: Path, force: bool = False) -> list[Path]:
    root = framework_root()
    hosts = ["codex", "copilot", "claude-code", "portable"] if host == "all" else [host]

    if output.exists() and force:
        shutil.rmtree(output)

    output.mkdir(parents=True, exist_ok=True)
    generated = []

    for current in hosts:
        host_output = output / current
        if host_output.exists():
            shutil.rmtree(host_output)
        host_output.mkdir(parents=True, exist_ok=True)
        generate_host(root, current, host_output)
        generated.append(host_output)

    return generated


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_hashes(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): _sha256(path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _canonical_projection_destination(destination: Path) -> Path:
    resolved = destination.resolve()
    if os.name == "nt":
        # pathlib uses GetFinalPathNameByHandle on Windows, including actual
        # spelling, without requiring directory-list access to every ancestor.
        return resolved
    # realpath resolves symlinks/junctions, but on some case-insensitive
    # filesystems it preserves the caller's case. Use actual directory spelling.
    canonical = Path(resolved.anchor)
    for part in resolved.parts[1:]:
        target = canonical / part
        if target.exists():
            names = os.listdir(canonical)
            if part not in names:
                for name in names:
                    if name.casefold() == part.casefold() and target.samefile(canonical / name):
                        part = name
                        break
        canonical /= part
    return canonical


def _projection_destination_id(project: Path, destination: Path) -> str:
    project = _canonical_projection_destination(project)
    destination = _canonical_projection_destination(destination)
    if destination.as_posix() == project.as_posix():
        return "root"
    # WindowsPath comparisons fold case even on case-sensitive directories.
    # Canonical filesystem spelling, not Path equality, defines containment.
    if destination.parts[:len(project.parts)] == project.parts:
        identity = "relative:" + "/".join(destination.parts[len(project.parts):])
    else:
        identity = "absolute:" + destination.as_posix()
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def _projection_state_path(project: Path, host: str, destination: Path | None = None) -> Path:
    identity = _projection_destination_id(project, destination if destination is not None else project)
    return _projection_target(project, f".embraion/state/projections/{host}/{identity}.json")


def _projection_recovery_path(project: Path, host: str, destination: Path | None = None) -> Path:
    path = _projection_state_path(project, host, destination).with_suffix(".recovery.json")
    return _projection_target(project, path.relative_to(project.resolve()).as_posix())


def _projection_record(
    path: Path, host: str, destination: Path, *, payload: bytes | None = None,
) -> dict[str, Any] | None:
    try:
        data = read_json(path) if payload is None else json.loads(payload)
        if (not isinstance(data, dict) or data.get("schema-version") != 1
                or data.get("host") != host or not isinstance(data.get("destination"), str)
                or not isinstance(data.get("files"), dict)
                or not all(isinstance(key, str) and isinstance(value, str)
                           for key, value in data["files"].items())):
            return None
        recorded = Path(data["destination"])
        if not recorded.is_absolute():
            return None
        if (_canonical_projection_destination(recorded).as_posix()
                != _canonical_projection_destination(destination).as_posix()):
            return None
        return data
    except (OSError, ValueError, RuntimeError, TypeError):
        return None


def _projection_recovery_record(
    project: Path, path: Path, host: str, destination: Path, *, payload: bytes | None = None,
) -> dict[str, Any] | None:
    data = _projection_record(path, host, destination, payload=payload)
    if data is None or not isinstance(data.get("source-framework-version"), str) or not data["source-framework-version"]:
        return None
    manifest = read_yaml(project / ".embraion" / "project.yaml") or {}
    current_pin = str((manifest.get("framework") or {}).get("version", ""))
    if not current_pin or data.get("target-framework-version") != current_pin:
        return None
    return data


def _host_has_projection_candidates(host: str, destination: Path) -> bool:
    hints = {
        "codex": (
            destination / ".codex",
            destination / ".agents" / "skills",
        ),
        "copilot": (
            destination / ".github" / "agents",
            destination / ".github" / "skills",
        ),
        "claude-code": (
            destination / ".claude" / "agents",
            destination / ".claude" / "skills",
            destination / ".claude" / "rules" / "embraion.md",
        ),
        "portable": (destination / "embraion",),
    }
    return any(path.exists() for path in hints.get(host, ()))


def _generate_host_with_cached_runtime(
    runtime_python: Path,
    runtime_root: Path,
    host: str,
    output: Path,
    project: Path,
) -> None:
    code = (
        "import sys; "
        "from pathlib import Path; "
        "from embraion.common import framework_root; "
        "from embraion.project import generate_host; "
        "generate_host("
        "framework_root(), sys.argv[1], Path(sys.argv[2]), "
        "project=Path(sys.argv[3]))"
    )
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    environment["EMBRAION_HOME"] = str(runtime_root)
    environment["EMBRAION_DISABLE_VERSION_RESOLUTION"] = "1"
    subprocess.run(
        [
            str(runtime_python),
            "-c",
            code,
            host,
            str(output),
            str(project),
        ],
        cwd=str(project),
        env=environment,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )


def _capture_prior_projection_evidence(
    project: Path,
    *,
    source_version: str,
    target_version: str,
) -> dict[str, dict[str, Any]]:
    if not source_version or source_version == target_version:
        return {}

    candidates = [
        host
        for host in HOST_COMPONENTS
        if _load_projection_state(project, host, project) is None
        and _host_has_projection_candidates(host, project)
    ]
    if not candidates:
        return {}

    try:
        runtime = ensure_cached_runtime(source_version)
    except Exception:
        return {}

    evidence: dict[str, dict[str, Any]] = {}
    for host in candidates:
        try:
            with tempfile.TemporaryDirectory(
                prefix=f"embraion-recovery-{host}-"
            ) as temporary:
                generated = Path(temporary)
                _generate_host_with_cached_runtime(
                    runtime.python,
                    runtime.framework_root,
                    host,
                    generated,
                    project,
                )
                generated_files = _file_hashes(generated)
                matched = {
                    relative: digest
                    for relative, digest in generated_files.items()
                    if (target := project / relative).is_file()
                    and _sha256(target) == digest
                }
        except Exception:
            continue

        if not matched:
            continue

        evidence[host] = {
            "schema-version": 1,
            "source-framework-version": source_version,
            "target-framework-version": target_version,
            "host": host,
            "destination": str(project.resolve()),
            "managed-components": sorted(
                {
                    component
                    for relative in matched
                    if (component := _component_for_path(host, relative))
                }
            ),
            "files": matched,
        }

    return evidence


def _persist_projection_recovery_evidence(
    project: Path,
    evidence: dict[str, dict[str, Any]],
) -> None:
    for host, record in evidence.items():
        write_json(_projection_recovery_path(project, host, Path(record["destination"])), record)


def _load_projection_recovery(
    project: Path,
    host: str,
    destination: Path,
) -> dict[str, Any] | None:
    # An existing ownership record, including a damaged one, must not revive
    # stale recovery evidence as an alternative authority.
    if _projection_state_path(project, host, destination).exists():
        return None
    path = _projection_recovery_path(project, host, destination)
    return _projection_recovery_record(project, path, host, destination)


def _load_projection_state(
    project: Path,
    host: str,
    destination: Path,
) -> dict[str, Any] | None:
    path = _projection_state_path(project, host, destination)
    return _projection_record(path, host, destination)


def _merged_projection_output(host: str, relative: str, record: dict[str, Any]) -> bool:
    """Merged files stay partly user-owned, so they are never classified as generated."""
    return ((host == "claude-code" and relative == CLAUDE_SETTINGS)
            or (host == "codex" and relative == ".codex/config.toml"
                and record.get("config-mode") == "merge"))


def recorded_projections(
    project: Path, *, recovery: bool = False,
) -> Iterator[tuple[str, Path, dict[str, Any]]]:
    """Yield host, destination and ownership record of each projection recorded inside the project.

    Damaged records are skipped. With ``recovery``, evidence proven from the previous pin stands in
    for a missing record, as it does during installation.
    """
    try:
        root = _canonical_projection_destination(project)
        state = _projection_target(root, ".embraion/state/projections")
    except (OSError, RuntimeError):
        return
    for host in HOST_COMPONENTS:
        directory = state / host
        if not directory.is_dir() or directory.is_symlink():
            continue
        for path in sorted(directory.glob("*.json")):
            evidence = path.name.endswith(".recovery.json")
            if evidence and (not recovery or path.with_name(path.name.replace(".recovery.json", ".json")).exists()):
                continue
            if path.is_symlink() or not path.is_file():
                continue
            try:
                destination = Path(read_json(path).get("destination"))
                record = (_projection_recovery_record(root, path, host, destination) if evidence
                          else _projection_record(path, host, destination))
                destination = _canonical_projection_destination(destination)
            except (OSError, ValueError, TypeError, AttributeError, RuntimeError):
                continue
            if record is not None and destination.is_relative_to(root):
                yield host, destination, record


def projection_ledger_outputs(project: Path) -> list[str]:
    """Return project-relative files recorded in projection ownership ledgers.

    Only intact ownership records for destinations inside the project count;
    recovery evidence, damaged records and merged files are skipped.
    """
    outputs: set[str] = set()
    for host, destination, record in recorded_projections(project):
        relative = destination.relative_to(_canonical_projection_destination(project))
        for name in record["files"]:
            parts = Path(name).parts
            if not parts or Path(name).is_absolute() or ".." in parts:
                continue
            if not _merged_projection_output(host, name, record):
                outputs.add((relative / name).as_posix())
    return sorted(outputs)


def ignored_projection_outputs(project: Path) -> list[str] | None:
    """Return ledger outputs that Git ignores, or None when Git cannot answer.

    ``--no-index`` reports tracked files too: a matching rule would leave a new
    projected file next to them silently untracked.
    """
    outputs = projection_ledger_outputs(project)
    if not outputs:
        return []
    from .environment import child_environment

    try:
        result = subprocess.run(
            ["git", "-C", str(project), "check-ignore", "--no-index", "-z", "--stdin"],
            input="\x00".join(outputs).encode("utf-8") + b"\x00",
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=child_environment(), check=False,
        )
    except OSError:
        return None
    if result.returncode not in (0, 1):
        return None
    return sorted(name for name in result.stdout.decode("utf-8", "surrogateescape").split("\x00") if name)


def _projection_target(destination: Path, relative: str) -> Path:
    """Resolve below the canonical destination, never through nested aliases.

    The destination itself may be an alias; nested links are ambiguous ownership
    even if they currently point inside the destination.
    """
    root = destination.resolve()
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise RuntimeError(f"Projection target crosses destination boundary: {relative}")
    target = root / path
    try:
        if not target.resolve().is_relative_to(root):
            raise RuntimeError(f"Projection target crosses destination boundary: {relative}")
        for part in (target, *target.parents):
            if part == root:
                break
            if part.is_symlink() or (hasattr(part, "is_junction") and part.is_junction()):
                raise RuntimeError(f"Projection target contains a nested symlink: {relative}")
    except (OSError, ValueError) as error:
        raise RuntimeError(f"Cannot prove projection target boundary: {relative}") from error
    return target


def _projection_plan_from_generated(
    host: str,
    generated: Path,
    destination: Path,
    components: tuple[str, ...],
    *,
    config_mode: str = "replace",
) -> dict[str, Any]:
    project = project_root(destination)
    previous = _load_projection_state(project, host, destination)
    recovery = (
        None
        if previous is not None
        else _load_projection_recovery(project, host, destination)
    )
    previous_files = (previous or recovery or {}).get("files") or {}
    generated_files = _file_hashes(generated)
    for relative in set(generated_files) | set(previous_files):
        _projection_target(destination, relative)

    plan: dict[str, Any] = {
        "schema-version": 1,
        "host": host,
        "destination": str(destination.resolve()),
        "components": list(components),
        "config-mode": (
            config_mode
            if host == "codex" and "config" in components
            else None
        ),
        "create": [],
        "update": [],
        "unchanged": [],
        "conflict": [],
        "obsolete-owned": [],
        "obsolete-modified": [],
        "ownership-recovery": (
            {
                "source-framework-version": recovery.get(
                    "source-framework-version"
                ),
                "files": sorted((recovery.get("files") or {}).keys()),
            }
            if recovery
            else None
        ),
    }

    for relative, generated_hash in generated_files.items():
        target = _projection_target(destination, relative)

        if host == "claude-code" and relative == CLAUDE_SETTINGS:
            # Settings stay user-owned; only EmbrAIon's hook entries and ask rules are managed.
            try:
                merged, changed = _merge_claude_settings(
                    target.read_text(encoding="utf-8") if target.exists() else None,
                    read_json(generated / relative), previous)
            except (OSError, ValueError, RuntimeError):
                plan["conflict"].append(relative)
                continue
            if not target.exists():
                # Retiring the last rule must not create an empty settings file.
                if merged:
                    plan["create"].append(relative)
                continue
            plan["update" if changed else "unchanged"].append(relative)
            continue

        if (
            host == "codex"
            and relative == ".codex/config.toml"
            and config_mode == "merge"
        ):
            if not target.exists():
                plan["create"].append(relative)
                continue
            try:
                current_text = target.read_text(encoding="utf-8")
                merged_text = merge_codex_config(current_text, (generated / relative).read_text(encoding="utf-8"))
            except (OSError, UnicodeError, RuntimeError):
                plan["conflict"].append(relative)
                continue
            if current_text == merged_text:
                plan["unchanged"].append(relative)
            else:
                plan["update"].append(relative)
            continue

        if not target.exists():
            plan["create"].append(relative)
            continue

        current_hash = _sha256(target)
        if current_hash == generated_hash:
            plan["unchanged"].append(relative)
            continue

        previous_hash = previous_files.get(relative)
        if previous_hash and previous_hash == current_hash:
            plan["update"].append(relative)
        else:
            plan["conflict"].append(relative)

    selected = set(components)
    for relative, previous_hash in previous_files.items():
        if relative in generated_files:
            continue
        if _component_for_path(host, relative) not in selected:
            continue

        target = _projection_target(destination, relative)
        if not target.exists():
            continue

        if _sha256(target) == previous_hash:
            plan["obsolete-owned"].append(relative)
        else:
            plan["obsolete-modified"].append(relative)

    # Reserved-prefix files belong to the projection by contract, so stale ones
    # are drift even without a ledger (a clean clone or CI). Without ownership
    # evidence they are reported as modified and never pruned.
    reported = set(plan["obsolete-owned"]) | set(plan["obsolete-modified"])
    for component, (directory, pattern) in RESERVED_PROJECTION_FILES.get(host, {}).items():
        if component not in selected:
            continue
        folder = _projection_target(destination, directory)
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob(pattern)):
            relative = f"{directory}/{path.name}"
            if relative in generated_files or relative in reported or not path.is_file():
                continue
            _projection_target(destination, relative)
            plan["obsolete-modified"].append(relative)

    for key in (
        "create",
        "update",
        "unchanged",
        "conflict",
        "obsolete-owned",
        "obsolete-modified",
    ):
        plan[key] = sorted(plan[key])

    return plan


def _managed_hooks_record(record: dict[str, Any] | None) -> dict[str, Any] | None:
    hooks = (record or {}).get("managed-hooks")
    if not isinstance(hooks, dict) or not all(
        isinstance(entries, list) and all(isinstance(entry, dict) for entry in entries)
        for entries in hooks.values()
    ):
        return None
    return hooks


def projection_plan(
    host: str,
    destination: Path,
    *,
    components: list[str] | tuple[str, ...] | None = None,
    config_mode: str = "replace",
) -> dict[str, Any]:
    root = framework_root()
    destination = _canonical_projection_destination(destination)
    selected = _select_components(host, components, project_root(destination), destination)
    config_mode = _validate_codex_config_mode(host, selected, config_mode)

    with tempfile.TemporaryDirectory(prefix="embraion-projection-") as temporary:
        generated = Path(temporary)
        generate_host(root, host, generated, selected, project=project_root(destination))
        plan = _projection_plan_from_generated(
            host,
            generated,
            destination,
            selected,
            config_mode=config_mode,
        )
    if host == "codex" and "config" in selected and config_mode == "merge":
        # Merge preserves user content by design; report what it preserves that
        # overrides routed model/effort or adds unmanaged root instructions.
        from .policy import codex_root_policy

        policy = codex_root_policy(destination)
        config = _projection_target(destination, ".codex/config.toml")
        plan["strict-root"] = policy["strict-root"]
        plan["root-findings"] = (
            codex_root_findings(
                config.read_text(encoding="utf-8"),
                forbidden_keys=policy["forbidden-root-keys"],
                allowed_root_keys=policy["allowed-root-keys"],
            )
            if config.is_file()
            else []
        )
    return plan


def install(
    host: str,
    destination: Path,
    *,
    force: bool = False,
    dry_run: bool = False,
    prune: bool = False,
    components: list[str] | tuple[str, ...] | None = None,
    config_mode: str = "replace",
) -> dict[str, Any]:
    root = framework_root()
    destination = _canonical_projection_destination(destination)
    project = project_root(destination)
    selected = _select_components(host, components, project, destination)
    config_mode = _validate_codex_config_mode(host, selected, config_mode)
    if host == "claude-code" and "hooks" in selected and "scoped-agents" not in selected:
        # The guard and observer serve scoped agents; never install them for stale definitions.
        from .claude_native import observer_status

        if observer_status(project).get("installation") != "verified":
            raise RuntimeError(
                "Install and verify the configured scoped-agents projection before installing observer hooks."
            )

    with tempfile.TemporaryDirectory(prefix="embraion-install-") as temporary:
        generated = Path(temporary)
        generate_host(root, host, generated, selected, project=project)
        plan = _projection_plan_from_generated(
            host,
            generated,
            destination,
            selected,
            config_mode=config_mode,
        )

        if dry_run:
            return plan

        # Capture cleanup candidates before mutation. Never remove evidence
        # replaced by another operation or belonging to another destination.
        cleanup: dict[Path, bytes] = {}
        candidate = _projection_recovery_path(project, host, destination)
        if candidate.is_file():
            original = candidate.read_bytes()
            if _projection_recovery_record(project, candidate, host, destination, payload=original) is not None:
                cleanup[candidate] = original

        conflicts = list(plan["conflict"])
        previous = _load_projection_state(project, host, destination)
        recovery = (
            None
            if previous is not None
            else _load_projection_recovery(project, host, destination)
        )
        previous_files = (previous or recovery or {}).get("files") or {}
        previous_hooks = _managed_hooks_record(previous)
        if host == "claude-code" and CLAUDE_SETTINGS in conflicts:
            try:
                _merge_claude_settings(
                    _projection_target(destination, CLAUDE_SETTINGS).read_text(encoding="utf-8"),
                    read_json(generated / CLAUDE_SETTINGS), previous,
                )
                reason = "the settings changed during installation"
            except (OSError, ValueError, RuntimeError) as error:
                reason = str(error)
            raise RuntimeError(
                f"Cannot safely merge {CLAUDE_SETTINGS}: {reason} Settings were preserved; "
                "review the file before installing the hooks or permissions component."
            )
        if (
            config_mode == "merge"
            and ".codex/config.toml" in conflicts
        ):
            raise RuntimeError(
                "Cannot safely merge .codex/config.toml. Fix the TOML/managed "
                "markers, or use --config-mode replace --force only when full "
                "replacement is explicitly intended."
            )
        if conflicts and not force:
            joined = ", ".join(conflicts[:5])
            suffix = "" if len(conflicts) <= 5 else f" (+{len(conflicts) - 5} more)"
            raise RuntimeError(
                f"Projection conflicts with user-modified or unowned files: "
                f"{joined}{suffix}. Review with 'embraion projection diff' "
                f"and use --force only when replacement is intentional."
            )

        destination.mkdir(parents=True, exist_ok=True)

        writable = list(plan["create"]) + list(plan["update"])
        if force:
            writable += conflicts

        for relative in writable:
            source = generated / relative
            target = _projection_target(destination, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            if host == "claude-code" and relative == CLAUDE_SETTINGS:
                from .claude_hooks import settings_bytes

                merged, changed = _merge_claude_settings(
                    target.read_text(encoding="utf-8") if target.exists() else None,
                    read_json(source), previous)
                if changed:
                    atomic_write_bytes(target, settings_bytes(merged))
            elif (
                host == "codex"
                and relative == ".codex/config.toml"
                and config_mode == "merge"
            ):
                existing = (
                    target.read_text(encoding="utf-8")
                    if target.is_file()
                    else ""
                )
                atomic_write_bytes(target, merge_codex_config(
                    existing, source.read_text(encoding="utf-8")
                ).encode("utf-8"))
            else:
                atomic_write_bytes(target, source.read_bytes(), mode=source.stat().st_mode & 0o777)

        if prune:
            for relative in list(plan["obsolete-owned"]):
                target = _projection_target(destination, relative)
                if target.is_file():
                    if _sha256(target) == previous_files.get(relative):
                        target.unlink()
                    else:
                        # An obsolete plan cannot authorize deleting a later edit.
                        plan["obsolete-owned"].remove(relative)
                        plan["obsolete-modified"].append(relative)
            plan["obsolete-modified"].sort()

        selected_components = set(selected)
        current_files = {
            relative: digest
            for relative, digest in previous_files.items()
            if _component_for_path(host, relative) not in selected_components
        }
        current_files.update(_file_hashes(generated))
        if (
            host == "codex"
            and "config" in selected
            and config_mode == "merge"
        ):
            merged_config = _projection_target(destination, ".codex/config.toml")
            if merged_config.is_file():
                current_files[".codex/config.toml"] = _sha256(merged_config)
        if host == "claude-code":
            # Permission rules have their own record: a listed file could be pruned as obsolete.
            current_files.pop(CLAUDE_SETTINGS, None)
            settings_target = _projection_target(destination, CLAUDE_SETTINGS)
            if ("hooks" in selected or CLAUDE_SETTINGS in previous_files) and settings_target.is_file():
                current_files[CLAUDE_SETTINGS] = _sha256(settings_target)
        preserved_obsolete = list(plan["obsolete-modified"])
        if not prune:
            preserved_obsolete += list(plan["obsolete-owned"])

        for relative in preserved_obsolete:
            target = _projection_target(destination, relative)
            previous_hash = previous_files.get(relative)
            if target.is_file() and previous_hash:
                current_files[relative] = previous_hash

        state_path = _projection_state_path(project, host, destination)
        record = {
                "schema-version": 1,
                "framework-version": framework_version(root),
                "host": host,
                "destination": str(destination),
                "config-mode": (
                    config_mode
                    if host == "codex" and "config" in selected
                    else (previous or recovery or {}).get("config-mode")
                ),
                "managed-components": sorted(
                    set((previous or recovery or {}).get("managed-components") or [])
                    | {
                        component
                        for relative in previous_files
                        if (component := _component_for_path(host, relative))
                    }
                    | set(selected)
                ),
                "files": current_files,
            }
        if host == "claude-code" and "hooks" in selected:
            from .claude_hooks import managed_hooks

            record["managed-hooks"] = managed_hooks()
        elif previous_hooks is not None:
            record["managed-hooks"] = previous_hooks
        if host == "claude-code":
            from .protected_paths import managed_permissions_record

            rules = (read_json(generated / CLAUDE_SETTINGS)["permissions"]["ask"]
                     if "permissions" in selected else managed_permissions_record(previous))
            if rules:
                record["managed-permissions"] = rules
            else:
                record["managed-components"] = [
                    item for item in record["managed-components"] if item != "permissions"]
        write_json(state_path, record)
        if _projection_record(state_path, host, destination) != record:
            raise RuntimeError("Projection ownership write verification failed; prior evidence preserved.")
        for candidate, original in cleanup.items():
            _projection_target(project, candidate.relative_to(project).as_posix())
            if candidate.is_file() and candidate.read_bytes() == original:
                candidate.unlink()
        return plan
