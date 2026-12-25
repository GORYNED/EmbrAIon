"""Deliver the owner's protected paths to every host instead of leaving them in policy.yaml.

Every host gets the paths in its always-loaded instructions. Claude Code also gets native
`permissions.ask` rules, because instructions alone do not stop an edit.
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from itertools import product
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .common import framework_root, project_root, read_json, read_yaml
from .policy import normalize_project_path

# Removing the list or the generated rules would silently remove the protection.
GUARD_FILES = (".embraion/policy.yaml", ".claude/settings.json")

_MAX_SPLIT_WILDCARDS = 3

# Installed with the ask rules: they cover the editing tools, not a shell command that writes.
# Exit code 2 would block every shell command, so any failure of the check ends with 1.
SHELL_GUARD_HOOK = {
    "matcher": "Bash|PowerShell",
    "hooks": [{"type": "command", "command": "embraion policy guard-shell || exit 1", "timeout": 30}],
}


def protected_patterns(project: Path | None) -> list[str]:
    """Return the declared `sources.protected` list; an invalid list fails closed.

    Only this list is validated, so projection keeps working for older policies that
    'embraion update' normalizes later.
    """
    if project is None:
        return []
    path = project_root(project) / ".embraion" / "policy.yaml"
    if not path.is_file():
        return []
    data = read_yaml(path)
    if not isinstance(data, dict):
        # Reading it as "nothing is protected" would remove the installed protection.
        raise RuntimeError("Invalid .embraion/policy.yaml: expected a mapping.")
    sources = data.get("sources")
    if sources is None:
        return []
    if not isinstance(sources, dict):
        raise RuntimeError("Invalid .embraion/policy.yaml: sources: expected a mapping.")
    declared = sources.get("protected")
    if declared is None:
        return []
    document = read_json(framework_root() / "schemas" / "policy.schema.json")
    schema = {"$defs": document["$defs"], **document["properties"]["sources"]["properties"]["protected"]}
    errors = [error.message for error in Draft202012Validator(schema).iter_errors(declared)]
    if errors:
        raise RuntimeError("Invalid .embraion/policy.yaml: sources.protected: " + "; ".join(errors))
    return list(dict.fromkeys(declared))


def protected_paths_section(patterns: list[str]) -> str:
    """Return the always-loaded instruction section, or an empty string without protected paths."""
    if not patterns:
        return ""
    return "\n".join([
        "## Protected paths",
        "",
        "The owner protects these paths (`sources.protected` in `.embraion/policy.yaml`):",
        "",
        *(f"- `{pattern}`" for pattern in patterns),
        "",
        "- Do not create, edit, move, or delete anything there, with any tool, shell command, script, or "
        "delegated agent, until the owner approves that change in this conversation.",
        "- A task that needs a protected path, or names one, is not that approval. First name the files and the "
        "change, ask, and wait for the answer. Meanwhile do only the work that does not depend on it.",
        "- An approval covers only the change it names. Never remove an entry from the list or work around a "
        "refused edit to get past the protection.",
        "- Before a push, before reporting work as done, and when asked to check the changes, run "
        "`embraion enforcement check --local`. It checks protected files and runs the short `fast` profile; the "
        "full set runs in CI. Name every protected file it reports and say whether the owner approved that change.",
    ])


def local_match_patterns(patterns: list[str]) -> list[str]:
    """Return patterns for the local check that cover what the instructions and ask rules promise.

    The gate matches the declared text literally, so `billing`, `billing/`, `./billing/**` and
    `/billing/**` match no file in the folder there. The author's check must not pass those.
    """
    result = []
    for pattern in patterns:
        path = "/".join(item for item in normalize_project_path(pattern).split("/") if item not in ("", "."))
        if not path:
            path = "**"
        result.append(path)
        if not path.endswith("**"):
            result.append(f"{path}/**")
        elif path.endswith("/**"):
            # Git reports a changed submodule, or a file that replaced the folder, as the folder itself.
            result.append(path[:-3])
    return list(dict.fromkeys(result))


def claude_edit_rules(patterns: list[str]) -> list[str]:
    """Translate policy patterns into Claude Code `Edit(...)` rules anchored at the project root.

    An Edit rule covers every built-in file-editing tool. In policy patterns `*` also crosses
    `/`; in Claude rules it does not, so wildcards are widened. A rule may ask about slightly
    more than the policy protects, never about less.
    """
    if not patterns:
        return []
    paths = [path for pattern in patterns for path in _claude_paths(pattern)]
    return list(dict.fromkeys(f"Edit(/{path})" for path in [*paths, *GUARD_FILES]))


def _claude_paths(pattern: str) -> list[str]:
    # In a policy pattern `?` and a negated class also match `/`; in a Claude rule they do not.
    pattern = re.sub(r"\[!?\]?[^\]]*\]|\?",
                     lambda match: "*" if match[0].startswith(("?", "[!")) else match[0], pattern)
    segments = [item for item in normalize_project_path(pattern).split("/") if item not in ("", ".")]
    if not segments:
        return ["**"]
    split_wildcards = sum(1 for item in segments
                          for left, right in zip(_wildcard_parts(item), _wildcard_parts(item)[1:])
                          if left and right)
    if split_wildcards > _MAX_SPLIT_WILDCARDS:
        # Too many combinations to list: protect the whole literal folder instead.
        literal = []
        for item in segments:
            if any(char in item for char in "*?["):
                break
            literal.append(item)
        return ["/".join([*literal, "**"])]
    options = [_segment_options(item, last=index == len(segments) - 1)
               for index, item in enumerate(segments)]
    return ["/".join(choice) for choice in product(*options)]


def _wildcard_parts(segment: str) -> list[str]:
    while "**" in segment:
        segment = segment.replace("**", "*")
    return segment.split("*")


def _segment_options(segment: str, *, last: bool) -> list[str]:
    if segment == "**":
        return [segment]
    parts = _wildcard_parts(segment)
    prefix = "**/" if parts[0] == "" and len(parts) > 1 else ""
    suffix = "/**" if parts[-1] == "" and len(parts) > 1 and not last else ""
    # A wildcard between two literals matches inside one name or across folders.
    joins = [("*",) if not left or not right else ("*", "*/**/*")
             for left, right in zip(parts, parts[1:])]
    options = []
    for choice in product(*joins):
        text = parts[0]
        for join, part in zip(choice, parts[1:]):
            text += join + part
        options.append(prefix + text + suffix)
    return options


def managed_permissions_record(record: dict[str, Any] | None) -> list[str]:
    """Return the ask rules recorded in a projection ledger; damaged evidence owns nothing."""
    rules = (record or {}).get("managed-permissions")
    if not isinstance(rules, list) or not all(isinstance(rule, str) for rule in rules):
        return []
    return rules


def merge_permission_settings(
    existing: str | None,
    wanted: list[str],
    previous: list[str],
) -> tuple[dict[str, Any], bool]:
    """Add the wanted ask rules and drop recorded ones that are no longer wanted.

    With rules wanted, the shell guard hook is installed too; without them it is removed.
    Every other setting, rule, and their order are preserved.
    """
    try:
        settings = json.loads(existing) if existing is not None else {}
    except ValueError as error:
        raise RuntimeError("Cannot read Claude settings JSON; existing settings were preserved.") from error
    if not isinstance(settings, dict):
        raise RuntimeError("Claude settings must be a JSON object.")
    original = deepcopy(settings)
    permissions = settings.get("permissions", {})
    if not isinstance(permissions, dict):
        raise RuntimeError("Claude settings permissions must be an object.")
    ask = permissions.get("ask", [])
    if not isinstance(ask, list) or not all(isinstance(rule, str) for rule in ask):
        raise RuntimeError("Existing Claude permission rules are malformed; settings were preserved.")
    retired = {rule for rule in previous if rule not in wanted}
    kept = [rule for rule in ask if rule not in retired]
    kept += [rule for rule in wanted if rule not in kept]
    if kept != ask:
        if kept:
            permissions["ask"] = kept
        else:
            permissions.pop("ask", None)
        if permissions:
            settings["permissions"] = permissions
        else:
            settings.pop("permissions", None)
    _merge_shell_guard(settings, bool(wanted))
    return settings, settings != original


def _merge_shell_guard(settings: dict[str, Any], wanted: bool) -> None:
    """Add or retire the shell guard entry; an entry the project edited stays as it is."""
    hooks = settings.get("hooks", {})
    if not isinstance(hooks, dict):
        raise RuntimeError("Claude settings hooks must be an object.")
    entries = hooks.get("PreToolUse", [])
    if not isinstance(entries, list) or not all(
            isinstance(entry, dict) and isinstance(entry.get("hooks", []), list) for entry in entries):
        raise RuntimeError("Existing Claude hook entries are malformed; settings were preserved.")
    command = SHELL_GUARD_HOOK["hooks"][0]["command"]
    present = any(isinstance(item, dict) and item.get("command") == command
                  for entry in entries for item in entry.get("hooks") or [])
    if wanted and not present:
        settings.setdefault("hooks", {})["PreToolUse"] = [*entries, deepcopy(SHELL_GUARD_HOOK)]
    elif not wanted and SHELL_GUARD_HOOK in entries:
        hooks["PreToolUse"] = [entry for entry in entries if entry != SHELL_GUARD_HOOK]
        if not hooks["PreToolUse"]:
            del hooks["PreToolUse"]
        if not hooks:
            del settings["hooks"]
