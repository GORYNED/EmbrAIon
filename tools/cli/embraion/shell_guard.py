"""Ask before a plain shell command writes into a protected path.

Claude Code's `Edit(...)` ask rules cover its editing tools, not `echo >> file` or `rm file`.
This PreToolUse hook reads the command text and finds the plain forms: redirections and the
common file commands with literal paths. It is not a sandbox. A script, a program that opens
files itself, or a path held in a variable is not seen; `embraion enforcement check --local`
finds those changes afterwards.
"""

from __future__ import annotations

import os
import re
import shlex
from pathlib import Path
from typing import Any

from .claude_guard import _case_insensitive_paths
from .policy import path_matches
from .protected_paths import GUARD_FILES, local_match_patterns, protected_patterns

TOOLS = frozenset({"Bash", "PowerShell"})

_REDIRECTS = frozenset({">", ">>", ">|", "&>", "&>>"})
_SEPARATORS = frozenset({";", "&", "&&", "|", "||", "|&", "(", ")", "{", "}"})
# Words that run the next word as the command.
_PREFIXES = frozenset({"sudo", "env", "command", "nohup", "time", "exec", "then", "do", "else"})
# Every operand is written, created or removed.
_ALL_OPERANDS = frozenset({
    "tee", "rm", "rmdir", "unlink", "shred", "truncate", "touch", "mv",
    "set-content", "add-content", "clear-content", "out-file", "remove-item", "move-item",
    "rename-item", "new-item", "tee-object", "sc", "ac", "clc", "ri", "mi", "ni", "del", "erase",
    "rd", "ren", "rni", "move",
})
# Only the last operand, or the named destination, is written.
_DESTINATION = frozenset({"cp", "ln", "install", "rsync", "copy", "copy-item", "cpi"})
# These can take a whole folder away, so a parent of a protected folder counts too.
_REMOVES = frozenset({"rm", "rmdir", "mv", "remove-item", "move-item", "ri", "mi", "del", "erase", "rd", "move"})
_CHANGE_DIRECTORY = frozenset({"cd", "pushd", "set-location", "push-location", "chdir", "sl"})
_SHELLS = frozenset({"bash", "sh", "zsh"})
_HEREDOC = re.compile(r"(?<!<)<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")


def guard_shell(payload: Any) -> dict[str, Any]:
    """Return an `ask` decision for a command that writes into a protected path, else nothing."""
    if not isinstance(payload, dict) or payload.get("hook_event_name") != "PreToolUse":
        return {}
    tool, inputs, raw_cwd = payload.get("tool_name"), payload.get("tool_input"), payload.get("cwd")
    if tool not in TOOLS or not isinstance(inputs, dict) or not isinstance(raw_cwd, str):
        return {}
    command = inputs.get("command")
    if not isinstance(command, str) or not command:
        return {}
    cwd = Path(raw_cwd)
    root = _project_of(cwd)
    if root is None:
        return {}
    patterns = protected_patterns(root)
    if not patterns:
        return {}
    hits = protected_writes(command, root, cwd, patterns, powershell=tool == "PowerShell")
    if not hits:
        return {}
    shown = ", ".join(hits[:5]) + (f" (+{len(hits) - 5} more)" if len(hits) > 5 else "")
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": f"EmbrAIon: this command writes to a protected path: {shown}",
    }}


def _project_of(start: Path) -> Path | None:
    """Return the nearest folder with a policy, so a subfolder of the project is covered too."""
    for folder in (start, *start.parents):
        if (folder / ".embraion" / "policy.yaml").is_file():
            return folder
    return None


def protected_writes(command: str, root: Path, cwd: Path, patterns: list[str], *,
                     powershell: bool = False) -> list[str]:
    """Return the protected paths that the plain forms in one command line write to."""
    match = local_match_patterns([*patterns, *GUARD_FILES])
    insensitive = _case_insensitive_paths(root)
    if insensitive:
        match = [pattern.casefold() for pattern in match]
    hits: list[str] = []

    def check(raw: str, base: Path, *, removes: bool) -> None:
        relative = _relative(raw, base, root)
        if relative is None:
            return
        candidate = relative.casefold() if insensitive else relative
        # A removed folder takes the protected folders under it with it.
        parent_of_protected = removes and any(
            pattern.startswith("" if candidate == "." else candidate + "/") for pattern in match)
        if path_matches(candidate, match) or parent_of_protected:
            hits.append(relative)

    base = cwd
    for words in _commands(command, powershell=powershell):
        rest: list[str] = []
        index = 0
        while index < len(words):
            if words[index] in _REDIRECTS and index + 1 < len(words):
                check(words[index + 1], base, removes=False)
                index += 2
                continue
            rest.append(words[index])
            index += 1
        while rest and (rest[0].lower() in _PREFIXES or re.match(r"[A-Za-z_][A-Za-z0-9_]*=", rest[0])):
            rest = rest[1:]
        if not rest:
            continue
        name = rest[0].replace("\\", "/").rsplit("/", 1)[-1].lower().removesuffix(".exe")
        arguments = rest[1:]
        operands = [word for word in arguments if not word.startswith("-")]
        if name in _CHANGE_DIRECTORY and operands:
            base = base / operands[-1]
        elif name in _SHELLS and "-c" in arguments[:-1]:
            script = arguments[arguments.index("-c") + 1]
            hits += protected_writes(script, root, base, patterns)
        elif name in _ALL_OPERANDS:
            for word in operands:
                check(word, base, removes=name in _REMOVES)
        elif name in _DESTINATION and operands:
            target = _option_value(arguments, ("-t", "--target-directory", "-destination"))
            check(target or operands[-1], base, removes=False)
        elif name in ("sed", "perl") and any(
                word.startswith(("-i", "--in-place")) or re.fullmatch(r"-[a-z]*i[a-z]*", word)
                for word in arguments):
            for word in operands:
                check(word, base, removes=False)
        elif name == "dd":
            for word in operands:
                if word.startswith("of="):
                    check(word[3:], base, removes=False)
        elif name == "git" and operands:
            action, targets = operands[0], operands[1:]
            if action in ("rm", "mv", "restore") or (action == "checkout" and "--" in arguments):
                if action == "checkout":
                    targets = arguments[arguments.index("--") + 1:]
                for word in targets:
                    check(word, base, removes=action in ("rm", "mv"))
    return list(dict.fromkeys(hits))


def _option_value(arguments: list[str], names: tuple[str, ...]) -> str | None:
    for index, word in enumerate(arguments[:-1]):
        if word.lower() in names:
            return arguments[index + 1]
    return None


def _relative(raw: str, base: Path, root: Path) -> str | None:
    """Return a project-relative path, or None for a path outside the project or unknown here."""
    text = raw.strip().rstrip(",")
    if not text or "$" in text or "`" in text or text.startswith("~"):
        return None
    # Git Bash writes `C:\work` as `/c/work`.
    if os.name == "nt" and re.match(r"/[A-Za-z]/", text):
        text = f"{text[1]}:{text[2:]}"
    path = Path(text)
    full = os.path.normpath(path if path.is_absolute() else base / path)
    for start in (root, root.resolve()):
        relative = os.path.relpath(full, start) if _same_drive(full, start) else ".."
        if relative != ".." and not relative.startswith(".." + os.sep):
            return Path(relative).as_posix()
    return None


def _same_drive(first: str, second: Path) -> bool:
    return os.path.splitdrive(first)[0].lower() == os.path.splitdrive(str(second))[0].lower()


def _commands(command: str, *, powershell: bool) -> list[list[str]]:
    """Split a command line into simple commands; here-document bodies are data and are dropped."""
    if powershell:
        command = command.replace("\\", "/").replace("`\n", " ")
    command = command.replace("\\\r\n", " ").replace("\\\n", " ")
    lines: list[str] = []
    end: str | None = None
    for line in command.splitlines():
        if end is not None:
            if line.strip() == end:
                end = None
            continue
        lines.append(line)
        found = _HEREDOC.search(line)
        end = found[2] if found else None
    result: list[list[str]] = []
    pending = ""
    for line in lines:
        pending = f"{pending}\n{line}" if pending else line
        words = _words(pending)
        if words is None:  # An open quote continues on the next line.
            continue
        pending = ""
        current: list[str] = []
        for word in words:
            if word in _SEPARATORS:
                if current:
                    result.append(current)
                current = []
            else:
                current.append(word)
        if current:
            result.append(current)
    if pending:
        result.append(pending.split())
    return result


def _words(text: str) -> list[str] | None:
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        return list(lexer)
    except ValueError:
        return None
