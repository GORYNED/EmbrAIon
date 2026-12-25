"""Find installed host files that no longer match the active EmbrAIon version and project settings."""

from __future__ import annotations

import os
import shlex
import subprocess
from pathlib import Path
from typing import Any

from .common import project_root
from .policy import read_policy_config
from .project import (
    HOST_COMPONENTS,
    _canonical_projection_destination,
    default_projection_components,
    projection_plan,
    recorded_projections,
)

HOST_TITLES = {"codex": "Codex", "copilot": "GitHub Copilot", "claude-code": "Claude Code", "portable": "Portable"}


def _command_line(arguments: list[str]) -> str:
    # cmd.exe does not understand single quotes.
    return subprocess.list2cmdline(arguments) if os.name == "nt" else shlex.join(arguments)


def _selection_options(host: str, place: str, components: list[str], default: list[str],
                       config_mode: str) -> list[str]:
    options = ["--host", host, "--destination", place]
    if components != default:
        for component in components:
            options += ["--component", component]
    if config_mode != "replace":
        options += ["--config-mode", config_mode]
    return options


def installed_host_files(project: Path | None = None) -> list[dict[str, Any]]:
    """Return each recorded projection with the commands that reinstall and compare the same selection.

    Only recorded projections count: without the local record EmbrAIon cannot tell an old generated
    file from one the project edited.
    """
    # The same spelling as the recorded destinations, also on a case-insensitive file system.
    root = _canonical_projection_destination(project_root(project))
    # A relative destination only works from the project root.
    relative = Path.cwd().resolve() == project_root(project)
    policy = read_policy_config(root) if (root / ".embraion" / "policy.yaml").is_file() else {}
    rows: list[dict[str, Any]] = []
    for host, destination, record in recorded_projections(root, recovery=True):
        # The policy describes the installation at the project root.
        declared = (policy.get("projection") or {}).get(host) or {} if destination == root else {}
        default = list(default_projection_components(host, destination))
        # The policy may declare fewer components than were installed, or more.
        selected = set(record.get("managed-components") or []) | set(declared.get("components") or [])
        if not (root / ".embraion/claude-native.yaml").is_file():
            # Without the assignments these components cannot be generated any more.
            selected -= {"scoped-agents", "hooks"} - set(declared.get("components") or [])
        if selected and "permissions" in default:
            # A path protected after the installation needs the permission rules.
            selected.add("permissions")
        components = [name for name in HOST_COMPONENTS[host] if name in selected]
        if not components:
            continue
        # A merged file holds the project's own settings, so the policy cannot turn it into a replaced one.
        config_mode = ("merge" if record.get("config-mode") == "merge"
                       else declared.get("config-mode") or record.get("config-mode") or "replace")
        if host != "codex" or "config" not in components:
            config_mode = "replace"
        place = destination.relative_to(root).as_posix()
        options = _selection_options(host, place if relative else destination.as_posix(), components, default,
                                     config_mode)
        rows.append({
            "host": host,
            "destination": place,
            "components": components,
            "config-mode": config_mode,
            "command": _command_line(["embraion", "install", *options]),
            "diff-command": _command_line(["embraion", "projection", "diff", *options]),
        })
    return rows


def outdated_host_files(project: Path | None = None) -> list[dict[str, Any]]:
    """Return the recorded projections that `embraion install` would change or that cannot be compared.

    Edited files are conflicts, which `embraion projection verify` reports; they are not outdated.
    """
    root = project_root(project)
    rows = []
    for row in installed_host_files(root):
        try:
            plan = projection_plan(row["host"], root / row["destination"], components=row["components"],
                                   config_mode=row["config-mode"])
        except (OSError, RuntimeError, ValueError, AttributeError, TypeError) as error:
            rows.append({**row, "files": 0, "edited-files": 0, "error": str(error) or type(error).__name__})
            continue
        changed = plan["create"] + plan["update"] + plan["obsolete-owned"]
        if changed:
            command = row["command"] + (" --prune" if plan["obsolete-owned"] else "")
            edited = len(plan["conflict"] + plan["obsolete-modified"])
            paths = [item if row["destination"] == "." else f"{row['destination']}/{item}" for item in changed]
            rows.append({**row, "files": len(changed), "paths": paths, "edited-files": edited, "command": command})
    return rows


def outdated_message(row: dict[str, Any]) -> str:
    """Say in one line what is outdated and which command fixes it."""
    if "error" in row:
        return f"{HOST_TITLES[row['host']]} files could not be compared: {row['error']}"
    names = ", ".join(row["paths"][:5])
    if len(row["paths"]) > 5:
        names += f" (+{len(row['paths']) - 5} more)"
    text = f"{HOST_TITLES[row['host']]} files are out of date ({names}). Run: {row['command']}"
    if row["edited-files"]:
        text += f". Before that, review {row['edited-files']} edited file(s): {row['diff-command']}"
    return text
