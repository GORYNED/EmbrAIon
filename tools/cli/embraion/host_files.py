"""Find installed host files that no longer match the active EmbrAIon version and project settings."""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .codex_config import ORCHESTRATION_BEGIN, merge_codex_config
from .common import framework_root, project_root, read_json, yaml_error_text
from .claude_hooks import COMMAND, GUARD_COMMAND
from .claude_native import METADATA_PATH
from .policy import read_policy_config
from .protected_paths import protected_patterns
from .project import (
    CLAUDE_CORE_RULES,
    CLAUDE_SETTINGS,
    HOST_COMPONENTS,
    RESERVED_PROJECTION_FILES,
    _canonical_projection_destination,
    _component_for_path,
    default_projection_components,
    generate_host,
    projection_plan,
    recorded_projections,
)

CODEX_CONFIG = ".codex/config.toml"
HOST_TITLES = {"codex": "Codex", "copilot": "GitHub Copilot", "claude-code": "Claude Code", "portable": "Portable"}


def command_line(arguments: list[str]) -> str:
    """Quote a command for the shell of this system."""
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
            "command": command_line(["embraion", "install", *options]),
            "diff-command": command_line(["embraion", "projection", "diff", *options]),
        })
    return rows


def _unguarded_error() -> str:
    return (f"{CLAUDE_SETTINGS} does not hold one JSON object, so Claude Code does not apply the rules and "
            "hooks in it and protected paths are not guarded. Fix the file")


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
        except (OSError, RuntimeError, ValueError, AttributeError, TypeError, yaml.YAMLError) as error:
            # A YAML error must not quote the file content.
            text = yaml_error_text(error) if isinstance(error, yaml.YAMLError) else str(error)
            rows.append({**row, "files": 0, "edited-files": 0, "error": text or type(error).__name__})
            continue
        changed = plan["create"] + plan["update"] + plan["obsolete-owned"]
        if CLAUDE_SETTINGS in plan["conflict"] and not _is_settings_object(root / row["destination"] / CLAUDE_SETTINGS):
            rows.append({**row, "files": 0, "edited-files": 0, "error": _unguarded_error()})
        elif changed:
            command = row["command"] + (" --prune" if plan["obsolete-owned"] else "")
            edited = len(plan["conflict"] + plan["obsolete-modified"])
            paths = [item if row["destination"] == "." else f"{row['destination']}/{item}" for item in changed]
            rows.append({**row, "files": len(changed), "paths": paths, "edited-files": edited, "command": command})
    return rows + _unrecorded_unguarded_row(root, rows)


def _unrecorded_unguarded_row(root: Path, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Report unreadable Claude settings also without a record, as in a fresh clone or a copy."""
    settings = root / CLAUDE_SETTINGS
    try:
        if (any(row["host"] == "claude-code" and row["destination"] == "." and "error" in row for row in rows)
                or not (root / CLAUDE_CORE_RULES).is_file() or not protected_patterns(root)
                or not settings.is_file() or _is_settings_object(settings)):
            return []
    except (OSError, RuntimeError, ValueError, AttributeError, TypeError, yaml.YAMLError):
        return []
    place = "." if Path.cwd().resolve() == root.resolve() else root.as_posix()
    options = ["--host", "claude-code", "--destination", place, "--component", "permissions"]
    return [{"host": "claude-code", "destination": ".", "components": ["permissions"], "config-mode": "replace",
             "command": command_line(["embraion", "install", *options]),
             "diff-command": command_line(["embraion", "projection", "diff", *options]),
             "files": 0, "edited-files": 0, "error": _unguarded_error()}]


def _is_settings_object(path: Path) -> bool:
    """Claude Code reads the file only when it holds one JSON object."""
    try:
        return isinstance(json.loads(path.read_text(encoding="utf-8-sig")), dict)
    except (OSError, ValueError):
        return False


def edited_declared_messages(project: Path | None = None) -> list[str]:
    """Name edited files of the components the policy declares, which fail `embraion check`."""
    root = _canonical_projection_destination(project_root(project))
    policy = read_policy_config(root) if (root / ".embraion/policy.yaml").is_file() else {}
    messages = []
    for host, declared in (policy.get("projection") or {}).items():
        components = list((declared or {}).get("components") or [])
        if not components:
            continue
        mode = declared.get("config-mode", "replace") if host == "codex" and "config" in components else "replace"
        try:
            plan = projection_plan(host, root, components=components, config_mode=mode)
        except (OSError, RuntimeError, ValueError, AttributeError, TypeError, yaml.YAMLError):
            continue
        edited = [name for name in plan["conflict"] + plan["obsolete-modified"] if name != CLAUDE_SETTINGS]
        if edited:
            names = ", ".join(edited[:5]) + (f" (+{len(edited) - 5} more)" if len(edited) > 5 else "")
            place = "." if Path.cwd().resolve() == project_root(project) else root.as_posix()
            options = _selection_options(host, place, components,
                                         list(default_projection_components(host, root)), mode)
            text = (f"{HOST_TITLES[host]} files differ from what EmbrAIon generates: {names}. "
                    f"`embraion check` fails on them. Review them: "
                    f"{command_line(['embraion', 'projection', 'diff', *options])}.")
            if CODEX_CONFIG not in edited:
                text += f" To restore them, run: {command_line(['embraion', 'install', *options, '--force'])}"
            messages.append(text)
    return messages


def edited_host_files(project: Path | None = None) -> list[dict[str, Any]]:
    """Return hand-edited host files of the components the policy does not declare.

    Declared components are verified in full by `embraion projection verify`. With a local
    installation record, a file is edited when it differs from both the recorded and the generated
    text. Without one, as in CI, a component counts as installed when at least one of its files is
    identical to the generated one, so that a project's own files are never reported for their names.
    Line-ending differences alone are not edits.
    """
    root = _canonical_projection_destination(project_root(project))
    try:
        policy = read_policy_config(root) if (root / ".embraion/policy.yaml").is_file() else {}
        records = {(host, destination): record
                   for host, destination, record in recorded_projections(root, recovery=True)}
        # Evidence kept by `update` covers only the files that still matched then.
        owned = {(host, destination) for host, destination, _ in recorded_projections(root)}
        installed = installed_host_files(root)
    except (OSError, RuntimeError, ValueError, AttributeError, TypeError, yaml.YAMLError):
        return []
    declared = {host: set((entry or {}).get("components") or [])
                for host, entry in (policy.get("projection") or {}).items()}
    relative_commands = Path.cwd().resolve() == project_root(project)
    rows: list[dict[str, Any]] = []
    for host in HOST_COMPONENTS:
        places = [(root / row["destination"], row) for row in installed if row["host"] == host]
        if host != "portable" and not any(place == root for place, _ in places):
            places.append((root, None))
        for destination, row in places:
            destination = _canonical_projection_destination(destination)
            skipped = declared.get(host, set()) if destination == root else set()
            record = records.get((host, destination)) if row else None
            wanted = row["components"] if row else [name for name in HOST_COMPONENTS[host]
                                                    if name not in ("hooks", "permissions")]
            if not (root / ".embraion/claude-native.yaml").is_file():
                wanted = [name for name in wanted if name != "scoped-agents"]
            components = [name for name in wanted if name not in skipped]
            if not components:
                continue
            partial = record is not None and (host, destination) not in owned
            found = None
            # An invalid scoped assignment must not hide edits of the other components.
            for names in (components, [name for name in components if name != "scoped-agents"]):
                if not names:
                    break  # An empty selection would generate the default components.
                try:
                    found = _edited_files(root, host, destination, names, record, partial,
                                          row["config-mode"] if row else "replace")
                    break
                except (OSError, RuntimeError, ValueError, AttributeError, TypeError, yaml.YAMLError):
                    # The other checks report what cannot be generated or read.
                    continue
            if found is None or not found.edited:
                continue
            place = destination.relative_to(root).as_posix()
            touched = {_component_for_path(host, item) for item in found.edited}
            selected = [name for name in HOST_COMPONENTS[host] if name in touched]
            # Installation accepts the merge mode only together with the Codex config.
            config_mode = found.config_mode if "config" in selected else "replace"
            options = _selection_options(
                host, place if relative_commands else destination.as_posix(), selected,
                list(default_projection_components(host, destination)), config_mode)

            def located(items: list[str]) -> list[str]:
                return [item if place == "." else f"{place}/{item}" for item in items]

            rows.append({
                "host": host,
                "destination": place,
                "paths": located(found.edited),
                "command": command_line(["embraion", "install", *options, "--force"]),
                "diff-command": command_line(["embraion", "projection", "diff", *options]),
                # Installation never overwrites or removes a changed file that is no longer generated.
                "retired": located(found.retired),
                # The command would replace these too, although the record does not name them.
                "unrecorded": located([name for name in found.unrecorded
                                       if _component_for_path(host, name) in touched]),
                "broken-config": found.broken_config,
            })
    return rows


@dataclass
class _Edits:
    edited: list[str]
    retired: list[str]
    unrecorded: list[str]
    config_mode: str
    broken_config: bool


def _unix_text(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def _as_recorded(path: Path, digest: str) -> bool:
    """Compare with the installation record, which was written with this system's line endings."""
    text = _unix_text(path)
    return any(hashlib.sha256(data).hexdigest() == digest
               for data in (path.read_bytes(), text, text.replace(b"\n", b"\r\n")))


def _edited_files(root: Path, host: str, destination: Path, components: list[str],
                  record: dict[str, Any] | None, partial: bool, config_mode: str) -> _Edits:
    recorded = (record or {}).get("files") or {}

    def unchanged(name: str) -> bool:
        return name in recorded and _as_recorded(destination / name, recorded[name])

    with tempfile.TemporaryDirectory(prefix="embraion-edits-") as temporary:
        generated = Path(temporary)
        generate_host(framework_root(), host, generated, tuple(components), project=root)
        names = {path.relative_to(generated).as_posix() for path in generated.rglob("*") if path.is_file()}
        identical: set[str | None] = set()
        differing: list[str] = []
        config = None
        for name in sorted(names):
            target = destination / name
            # A link can lead into the files of another host.
            if name == CLAUDE_SETTINGS or not target.is_file() or target.resolve() != target:
                continue
            current = _unix_text(target)
            if current == _unix_text(generated / name):
                identical.add(_component_for_path(host, name))
            elif name == CODEX_CONFIG:
                config = (current.decode("utf-8", "replace"), (generated / name).read_text(encoding="utf-8"))
            else:
                differing.append(name)
    unrecorded: list[str] = []
    if record is None or partial:
        differing = [name for name in differing
                     if _component_for_path(host, name) in identical and not unchanged(name)]
    else:
        unrecorded = [name for name in differing if name not in recorded]
        differing = [name for name in differing if name in recorded and not unchanged(name)]
    # Files that are no longer generated: recorded ones, and reserved names that only EmbrAIon writes.
    retired = {name for name in recorded
               if name not in names and _component_for_path(host, name) in components
               and (destination / name).is_file() and not unchanged(name)}
    for component, (directory, pattern) in RESERVED_PROJECTION_FILES.get(host, {}).items():
        if component in identical:
            reserved = (f"{directory}/{path.name}" for path in (destination / directory).glob(pattern))
            retired |= {name for name in reserved if name not in names and name not in recorded}
    broken = False
    if config is not None:
        current, expected = config
        # A file with the managed block may also hold the project's own settings.
        if config_mode == "merge" or ((record is None or partial) and ORCHESTRATION_BEGIN in current):
            try:
                if merge_codex_config(current, expected) != current and not unchanged(CODEX_CONFIG):
                    differing.append(CODEX_CONFIG)
                    config_mode = "merge"
            except RuntimeError:
                differing.append(CODEX_CONFIG)
                config_mode, broken = "merge", True
        elif CODEX_CONFIG in recorded and not unchanged(CODEX_CONFIG):
            differing.append(CODEX_CONFIG)
    return _Edits(sorted(set(differing) | retired), sorted(retired), unrecorded, config_mode, broken)


def edited_message(row: dict[str, Any]) -> str:
    """Name the hand-edited files and the commands that compare and restore them."""
    def listed(items: list[str]) -> str:
        return ", ".join(items[:5]) + (f" (+{len(items) - 5} more)" if len(items) > 5 else "")

    text = (f"{HOST_TITLES[row['host']]} files were changed by hand: {listed(row['paths'])}. "
            f"Review them: {row['diff-command']}")
    config = any(path.endswith(CODEX_CONFIG) for path in row["paths"])
    if config and row["broken-config"]:
        text += (f". The EmbrAIon block in {CODEX_CONFIG} or its TOML is damaged, which no command repairs: "
                 "fix it by hand, then run check again")
    elif set(row["paths"]) - set(row["retired"]):
        text += f". To restore them, run: {row['command']}"
        if row["unrecorded"]:
            text += f". It also replaces files that EmbrAIon did not record: {listed(row['unrecorded'])}"
        if config and "--config-mode merge" not in row["command"]:
            text += (f". {CODEX_CONFIG} may hold your own settings; to keep them, add --config-mode merge "
                     "instead of restoring the whole file")
    if row["retired"]:
        text += f". Delete these after the review, they are no longer generated: {listed(row['retired'])}"
    return text


def relocated_records_message(project: Path | None = None) -> str | None:
    """Name hosts whose root installation record still points to the folder the project came from.

    Such a record is not used, so outdated files of that host go unnoticed until the next installation.
    """
    root = _canonical_projection_destination(project_root(project))
    recorded = {host for host, destination, _ in recorded_projections(root, recovery=True) if destination == root}
    stale: dict[str, list[str]] = {}
    for host in HOST_COMPONENTS:
        try:
            record = read_json(root / ".embraion/state/projections" / host / "root.json")
            destination = Path(record["destination"])
            moved = _canonical_projection_destination(destination) != root
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError):
            continue
        if moved and host not in recorded:
            # The recorded Codex mode, so that following the advice does not replace a merged file.
            stale[host] = ["--host", host, "--destination", "."]
            if record.get("config-mode") == "merge":
                stale[host] += ["--config-mode", "merge"]
    if not stale:
        return None
    commands = "; ".join(command_line(["embraion", "projection", "diff", *options]) for options in stale.values())
    return (f"The installation record of {', '.join(HOST_TITLES[host] for host in stale)} belongs to another "
            "folder, as after a project is copied or moved, so outdated host files are not noticed here. "
            f"Compare them with: {commands}; then run embraion install with the same options.")


def merge_mode_hint(root: Path, components: list[str]) -> str | None:
    """Name the setting when a merged Codex config is compared as a replaced one.

    ``components`` are those the check compares. Returns None when another mode would not help.
    """
    rows = [row for row in installed_host_files(root) if row["host"] == "codex" and row["destination"] == "."]
    try:
        plan = projection_plan("codex", root, components=components)
        differing = plan["create"] + plan["update"] + plan["conflict"] + plan["obsolete-modified"]
        if CODEX_CONFIG not in plan["update"] + plan["conflict"]:
            return None
        merge = projection_plan("codex", root, components=components, config_mode="merge")
    except (OSError, RuntimeError, ValueError, AttributeError, TypeError, yaml.YAMLError):
        # The check itself reports what cannot be read.
        return None
    # Without the local record, as in CI, a file that merge mode leaves unchanged proves the same.
    merged = any(row["config-mode"] == "merge" for row in rows) or CODEX_CONFIG in merge["unchanged"]
    if not merged or CODEX_CONFIG in merge["conflict"]:
        return None
    text = (f"{CODEX_CONFIG} holds the project's own settings, but the check compares the whole file. "
            "Set projection.codex.config-mode to merge in .embraion/policy.yaml.")
    if set(differing) - {CODEX_CONFIG}:
        options = _selection_options("codex", ".", components,
                                     list(default_projection_components("codex", root)), "merge")
        text += f" Other files differ too: {command_line(['embraion', 'projection', 'diff', *options])}"
    return text


def leftover_scoped_message(project: Path | None = None) -> str | None:
    """Name the files and hooks that stay after .embraion/claude-native.yaml is removed.

    `embraion install` cannot generate or prune the scoped components without that file.
    """
    root = _canonical_projection_destination(project_root(project))
    if (root / ".embraion/claude-native.yaml").exists():
        return None
    places = {root} | {destination for host, destination, _ in recorded_projections(root, recovery=True)
                       if host == "claude-code"}
    files: list[str] = []
    settings: list[str] = []
    for place in sorted(places):
        prefix = place.relative_to(root)
        found = sorted(place.glob(".claude/agents/embraion--*.md"))
        found += [place / METADATA_PATH] if (place / METADATA_PATH).is_file() else []
        files += [path.relative_to(root).as_posix() for path in found if path.is_file()]
        if _has_scoped_hooks(place / CLAUDE_SETTINGS):
            settings.append((prefix / CLAUDE_SETTINGS).as_posix())
    if not files and not settings:
        return None
    steps = []
    if files:
        names = ", ".join(files[:5]) + (f" (+{len(files) - 5} more)" if len(files) > 5 else "")
        steps.append(f"delete {names}")
    if settings:
        steps.append(f"remove the 'embraion claude-native' hooks from {', '.join(settings)}")
    return (".embraion/claude-native.yaml was removed, but Claude Code scoped agents or their hooks are still installed. "
            f"No command removes them: {' and '.join(steps)}, or restore that file.")


def _has_scoped_hooks(path: Path) -> bool:
    try:
        hooks = read_json(path)["hooks"]
        # The project's own entries may have any shape; one of them must not hide EmbrAIon's.
        return any(isinstance(item, dict) and item.get("command") in (GUARD_COMMAND, COMMAND)
                   for entries in hooks.values() for entry in entries if isinstance(entry, dict)
                   for item in entry.get("hooks") or [])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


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
