"""Run every EmbrAIon check a project configures, as one command for CI."""

from __future__ import annotations

import argparse
import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any

import yaml

from .common import project_root, yaml_error_text
from .host_files import (
    command_line,
    edited_host_files,
    edited_message,
    merge_mode_hint,
    outdated_host_files,
    outdated_message,
)
from .policy import effective_policy, read_policy_config
from .project import CLAUDE_SETTINGS


def _error_line(error: Exception) -> str:
    """Name an error; a YAML error never quotes the file content."""
    text = yaml_error_text(error) if isinstance(error, yaml.YAMLError) else str(error)
    return f"ERROR: {type(error).__name__}: {text}"


def planned_checks(
    project: Path | None = None,
    *,
    base_ref: str | None = None,
    fail_on: str | None = None,
    all_files: bool | None = None,
) -> list[dict[str, Any]]:
    """Return the checks the project configuration selects, in run order.

    Explicit options override the policy `check` section, which overrides the defaults.
    """
    root = project_root(project)
    policy = read_policy_config(root) if (root / ".embraion" / "policy.yaml").is_file() else {}
    projection = policy.get("projection") or {}
    options = policy.get("check") or {}
    fail_on = fail_on or options.get("fail-on", "high")
    all_files = options.get("all-files", False) if all_files is None else all_files
    checks: list[dict[str, Any]] = [
        {"id": "validate", "argv": ["validate", "--strict"]},
        {"id": "routes", "argv": ["route", "--validate"]},
        {"id": "routing-authority", "argv": ["route", "--audit-authority"]},
    ]
    outdated = outdated_host_files(root)
    rows = {(row["host"], row["destination"]): row for row in outdated}
    for host in ("codex", "copilot", "claude-code"):
        components = list((projection.get(host) or {}).get("components") or [])
        if not components:
            continue
        row = rows.pop((host, "."), None)
        config_mode = (projection.get(host) or {}).get("config-mode", "replace") if "config" in components else None
        unguarded = row is not None and row.get("error", "").startswith(CLAUDE_SETTINGS)
        if unguarded:
            # The file must be verified although the policy does not declare its component.
            components = list(dict.fromkeys(components + row["components"]))
        elif row is not None and "error" not in row:
            # Installed components that the policy does not declare are out of date too.
            config_mode = config_mode or row["config-mode"]
            components = row["components"]
        argv = ["projection", "verify", "--host", host, "--json"]
        for component in components:
            argv += ["--component", component]
        if host == "codex" and "config" in components:
            argv += ["--config-mode", config_mode]
        hint = outdated_message(row) if row else None
        if host == "codex" and config_mode == "replace":
            hint = " ".join(filter(None, [hint, merge_mode_hint(root, components)])) or None
        checks.append({"id": f"projection-{host}", "argv": argv, **_hint(hint)})
    # A projection the policy does not declare is still checked once its files are known to be out of date.
    for row in rows.values():
        argv = ["projection", "verify", "--host", row["host"], "--json"]
        for component in row["components"]:
            argv += ["--component", component]
        if row["config-mode"] != "replace":
            argv += ["--config-mode", row["config-mode"]]
        suffix = ""
        if row["destination"] != ".":
            argv += ["--destination", row["destination"]]
            suffix = f":{row['destination']}"
        checks.append({"id": f"projection-{row['host']}{suffix}", "argv": argv, "hint": outdated_message(row)})
    # Hand edits fail also where the policy declares no components.
    for row in edited_host_files(root):
        name = f"projection-{row['host']}" + ("" if row["destination"] == "." else f":{row['destination']}")
        if any(check["id"] == name for check in checks):
            if not (projection.get(row["host"]) or {}).get("components"):
                continue  # The outdated selection is verified as a whole.
            name += ":edited"
        checks.append({"id": name, "argv": None, "failed": edited_message(row)})
    claude = list((projection.get("claude-code") or {}).get("components") or [])
    required = [name for name, component in (("installed", "scoped-agents"), ("hooks", "hooks"))
                if component in claude]
    if required:
        checks.append({"id": "claude-native", "argv": ["claude-native", "status", "--require", ",".join(required)]})
    if (root / ".embraion" / "organization.yaml").is_file():
        argv = ["organization", "check", "--require-config", "--path", ".", "--json"]
        modes = options.get("organization")
        if modes is None:
            # Without a declaration the mode follows the base ref, as before.
            checks.append({"id": "organization", "argv": argv + (["--base-ref", base_ref] if base_ref else [])})
        else:
            if "full" in modes:
                checks.append({"id": "organization-full", "argv": argv})
            if "compare" in modes:
                if base_ref:
                    checks.append({"id": "organization-compare", "argv": argv + ["--base-ref", base_ref]})
                else:
                    checks.append({"id": "organization-compare", "argv": None, "not-run": "needs --base-ref",
                                   "base-required": True})
    if (root / ".embraion" / "decisions.yaml").is_file():
        if base_ref:
            checks.append({"id": "decisions", "argv": ["decisions", "check", "--require-config", "--path", ".",
                                                       "--base-ref", base_ref, "--json"]})
        else:
            checks.append({"id": "decisions", "argv": None, "not-run": "needs --base-ref",
                           "base-required": True})
    argv = ["security", "scan", "--path", ".", "--fail-on", fail_on]
    if all_files:
        argv.append("--all-files")
    checks.append({"id": "security", "argv": argv})
    # Project validation profiles run last, so the cheap configuration checks report first.
    declared = options.get("validation-profiles") or []
    for profile in declared:
        checks.append({"id": f"validation-{profile}", "argv": ["validation", "run", profile],
                       "validation-profile": profile})
    if not declared:
        checks.append({"id": "validation", "argv": None, "not-run": _validation_not_run(root)})
    return checks


def _hint(text: str | None) -> dict[str, str]:
    return {"hint": text} if text else {}


def _validation_not_run(root: Path) -> str:
    """Say why the project's own commands are not part of this check, so a pass does not imply them."""
    try:
        profiles = [name for name, commands in effective_policy(root)["validation"]["profiles"].items() if commands]
    except (OSError, RuntimeError, ValueError, AttributeError, TypeError, yaml.YAMLError):
        return "the validation profiles cannot be read"
    if not profiles:
        return "no project commands are configured in .embraion/validation.yaml"
    return (f"project commands are not part of this check. Profiles with commands: {', '.join(profiles)}. "
            "List them under check.validation-profiles in .embraion/policy.yaml, or run 'embraion validation run'")


def run_validation_step(project: Path, profile: str) -> tuple[int, str, dict[str, Any]]:
    """Run one declared validation profile as `embraion validation run` does.

    Only a `passed` result passes the step. A declared profile must prove something, so `skipped`
    (no commands), failures, timeouts, any other status, and errors such as an unknown profile or a
    required parameter without a default all fail it. Returns the exit code, a text report, and
    the evidence summary for the JSON report.
    """
    from .project_validation import run_validation_profile

    try:
        record = run_validation_profile(profile, project=project)
    except Exception as error:  # noqa: BLE001 - one broken profile must not stop the other checks
        return 2, _error_line(error) + "\n", {}
    status = record.get("status")
    lines = [f"Validation profile: {record.get('profile', profile)}", f"Status: {status}"]
    for item in record.get("commands") or []:
        exit_code = "-" if item.get("exit-code") is None else str(item["exit-code"])
        lines.append(f"[{str(item.get('status')).upper()}] {item.get('index')}/{record.get('command-count')} "
                     f"exit={exit_code} {item.get('command')}")
        lines.append(f"  log: {item.get('log-path')}")
        for stream in ("stdout", "stderr"):
            if item.get(stream) and item.get("status") != "passed":
                lines.extend(f"  {line}" for line in item[stream].rstrip().splitlines())
    lines.append(f"Evidence: {record.get('evidence-path')}")
    if status == "skipped":
        lines.append(f"A declared validation profile must run commands, and '{profile}' has none.")
    elif status != "passed":
        lines.append(f"A declared validation profile must pass, and '{profile}' did not.")
    evidence = {"profile": profile, "status": status, "evidence-path": record.get("evidence-path")}
    return (0 if status == "passed" else 1), "\n".join(lines) + "\n", evidence


def conflict_hint(argv: list[str], output: str) -> str | None:
    """Say what to do about edited files of a failed `projection verify`, instead of its whole report."""
    if argv[:2] != ["projection", "verify"]:
        return None
    try:
        plan = json.loads(output)
        edited = [name for name in plan["conflict"] if name != CLAUDE_SETTINGS]
        retired = list(plan["obsolete-modified"])
        # Other failures need the report itself.
        if plan["conflict"] != edited or plan.get("root-findings") or not edited + retired:
            return None
        other = len(plan["create"]) + len(plan["update"]) + len(plan["obsolete-owned"])
    except (ValueError, KeyError, TypeError):
        return None
    options = [item for item in argv[2:] if item != "--json"]
    if "--destination" not in options:
        options += ["--destination", "."]
    names = ", ".join((edited + retired)[:5])
    if len(edited + retired) > 5:
        names += f" (+{len(edited + retired) - 5} more)"
    text = (f"Edited or unowned files differ from what EmbrAIon generates: {names}. "
            f"Review them: {command_line(['embraion', 'projection', 'diff', *options])}.")
    if ".codex/config.toml" in edited:
        text += " .codex/config.toml may hold the project's own settings, so keep them."
    elif edited:
        text += (f" To drop the edits, run: {command_line(['embraion', 'install', *options, '--force'])}")
    if retired:
        text += " Delete the files that are no longer generated after the review."
    if other:
        text += f" {other} more file(s) are out of date."
    return text


def run_check(parser: argparse.ArgumentParser, argv: list[str]) -> tuple[int, str]:
    """Run one CLI command in this process and capture its output; any error fails only that check."""
    output = io.StringIO()
    with redirect_stdout(output), redirect_stderr(output):
        try:
            args = parser.parse_args(argv)
            code = int(args.func(args))
        except SystemExit as error:
            code = error.code if isinstance(error.code, int) else 2
        except subprocess.CalledProcessError as error:
            print(f"ERROR: {error}")
            code = error.returncode or 2
        except Exception as error:  # noqa: BLE001 - one broken check must not stop the others
            print(_error_line(error))
            code = 2
    return code, output.getvalue()
