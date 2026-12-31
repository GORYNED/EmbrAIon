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
from pathlib import Path
from typing import Any

from .claude_guard import _case_insensitive_paths
from .policy import path_matches
from .protected_paths import GUARD_FILES, local_match_patterns, protected_patterns

TOOLS = frozenset({"Bash", "PowerShell"})

# Longest first, so `>>` is not read as two `>`.
_OPERATORS = ("&>>", "<<<", "<<-", "&&", "||", "|&", ">>", ">|", ">&", "&>", "<<", "<&",
              ";", "&", "|", "(", ")", "<", ">")
_REDIRECTS = frozenset({">", ">>", ">|", "&>", "&>>", ">&"})
_INPUTS = frozenset({"<", "<<<", "<&"})
# Words that run the next word as the command.
_PREFIXES = frozenset({"sudo", "env", "command", "nohup", "time", "exec", "then", "do", "else", "if", "!", "{"})
_SHELLS = frozenset({"bash", "sh", "zsh"})
_POWERSHELL_SHELLS = frozenset({"powershell", "pwsh"})
# Options of powershell.exe that take a value, so it is not read as the command.
_POWERSHELL_HOST_VALUES = frozenset({
    "-executionpolicy", "-ep", "-ex", "-windowstyle", "-w", "-version", "-v", "-inputformat", "-outputformat",
    "-workingdirectory", "-wd",
})
# Cmdlets that hand items down a pipeline, and those that pass them on unchanged.
_ITEM_SOURCES = {"get-childitem": "get-childitem", "gci": "get-childitem", "ls": "get-childitem",
                 "dir": "get-childitem", "get-item": "get-item", "gi": "get-item"}
_PIPE_FILTERS = frozenset({"where-object", "where", "?", "sort-object", "sort", "select-object", "select"})
_FILTER_BLOCK = re.compile(r"(?i)(\|\s*(?:where-object|where|\?)\s*)\{[^{}]*\}")
_CHANGE_DIRECTORY = frozenset({"cd", "pushd", "set-location", "push-location", "chdir", "sl"})
# Every operand is written, created or removed.
_ALL_OPERANDS = frozenset({"tee", "rm", "rmdir", "unlink", "shred", "truncate", "touch"})
_DESTINATION = frozenset({"cp", "ln", "install", "rsync"})
_POWERSHELL_ALIASES = {
    "rm": "remove-item", "ri": "remove-item", "del": "remove-item", "erase": "remove-item",
    "rd": "remove-item", "rmdir": "remove-item", "mv": "move-item", "mi": "move-item",
    "move": "move-item", "cp": "copy-item", "cpi": "copy-item", "copy": "copy-item",
    "sc": "set-content", "ac": "add-content", "clc": "clear-content", "ni": "new-item",
    "ren": "rename-item", "rni": "rename-item", "tee": "tee-object",
}
_POWERSHELL_COMMANDS = frozenset(_POWERSHELL_ALIASES.values()) | {"out-file"}
_PATH_PARAMETERS = ("-path", "-literalpath", "-filepath")
_VALUE_PARAMETERS = frozenset({
    *_PATH_PARAMETERS, "-destination", "-value", "-encoding", "-erroraction", "-warningaction",
    "-itemtype", "-type", "-filter", "-include", "-exclude", "-stream", "-width", "-inputobject",
    "-delimiter", "-newname", "-name", "-variable", "-credential", "-depth",
})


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
                     powershell: bool = False, dos: bool = False) -> list[str]:
    """Return the protected paths that the plain forms in one command line write to."""
    match = local_match_patterns([*patterns, *GUARD_FILES])
    insensitive = _case_insensitive_paths(root)
    if insensitive:
        match = [pattern.casefold() for pattern in match]
    hits: list[str] = []

    def check(raw: str, base: Path, *, removes: bool = False) -> None:
        """Record a write; `removes` also means the path itself is replaced, with what is under it."""
        full = _resolve(raw, base)
        if full is None:
            return
        # A write goes through links. Removing or replacing a link leaves what it points to.
        try:
            if removes and not raw.endswith(("/", "\\")):
                real = os.path.join(os.path.realpath(os.path.dirname(full)), os.path.basename(full))
            else:
                real = os.path.realpath(full)
        except (OSError, ValueError):  # A path the system cannot resolve is still checked as written.
            real = full
        for path in (full, real):
            relative = _relative(path, root)
            if relative is None:
                continue
            candidate = relative.casefold() if insensitive else relative
            # A removed folder takes the protected folders under it with it.
            parent_of_protected = removes and any(
                pattern.startswith("" if candidate == "." else candidate + "/") for pattern in match)
            if parent_of_protected or (candidate != "." and path_matches(candidate, match)):
                hits.append(relative)
                return

    def put(sources: list[str], target: str, base: Path) -> None:
        """Check a copy or move target; into a folder, each file is written under its own name."""
        full = _resolve(target, base)
        if full is not None and (os.path.isdir(full) or target.endswith(("/", "\\"))):
            names = [source.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1] for source in sources]
            # A name the text does not say (a variable, a pipeline) still lands in the folder.
            if not names or any(mark in name for name in names for mark in "$`%"):
                check(full, base)
            for name in names:
                check(os.path.join(full, name), base)
        else:
            check(target, base)

    base = cwd
    outer: list[Path] = []
    pushed: list[Path] = []
    piped: list[tuple[str, Path]] = []  # Items a PowerShell pipeline carries to the next command.
    if powershell:  # A filter's script block only chooses items; its braces must not end the pipeline.
        command = _FILTER_BLOCK.sub(r"\1 _", command)
    for words, redirects, boundary in _commands(command, powershell=powershell):
        for target in redirects:
            check(target, base)
        while words and (words[0].lower() in _PREFIXES or re.match(r"[A-Za-z_][A-Za-z0-9_]*=", words[0])):
            words = words[1:]
        if words:
            name = words[0].replace("\\", "/").rsplit("/", 1)[-1].lower().removesuffix(".exe")
            arguments = words[1:]
            if dos:  # `/q` and `/y` are switches of cmd commands, not paths.
                arguments = [word for word in arguments if not re.fullmatch(r"/[A-Za-z?](:.*)?", word)]
            source = _ITEM_SOURCES.get(name) if powershell else None
            if powershell:
                name = _POWERSHELL_ALIASES.get(name, name)
            if name in ("popd", "pop-location"):
                base = pushed.pop() if pushed else cwd
            elif name in _CHANGE_DIRECTORY:
                if name in ("pushd", "push-location"):
                    pushed.append(base)
                operands = _operands(arguments)
                target = _resolve(operands[-1], base) if operands else None
                # An unknown folder (a variable, `~`, `cd -`) falls back to where the session is.
                base = cwd if target is None or operands[-1] == "-" else Path(target)
            elif name in _SHELLS:
                for index, word in enumerate(arguments[:-1]):
                    if re.fullmatch(r"-[a-z]*c", word):
                        hits += protected_writes(arguments[index + 1], root, base, patterns)
                        break
            elif name in _POWERSHELL_SHELLS:
                script = _powershell_script(name, arguments)
                if script:
                    hits += protected_writes(script, root, base, patterns, powershell=True)
            elif name == "cmd":
                for index, word in enumerate(arguments):
                    if word.lower() in ("/c", "/k", "//c", "//k"):
                        # Backslashes are literal in cmd, as in the PowerShell reading.
                        hits += protected_writes(" ".join(arguments[index + 1:]), root, base, patterns,
                                                 powershell=True, dos=True)
                        break
            elif powershell and name in _POWERSHELL_COMMANDS:
                _powershell_writes(name, arguments, base, check, put)
                if name in ("remove-item", "move-item") and not _powershell_parameters(arguments)[1]:
                    for item, folder in piped:
                        check(item, folder, removes=True)
            else:
                _unix_writes(name, arguments, root, base, check, put)
            if source and boundary == "|":
                piped = [(item, base) for item in _powershell_parameters(arguments)[1] or ["."]]
                if source == "get-childitem":  # What a linked folder holds is removed, not the link.
                    piped = [(_link_target(item, base), folder) for item, folder in piped]
            elif powershell and boundary == "|" and not arguments and not piped:
                piped = [(words[0], base)]  # A path written as the first stage: `'a/b' | Remove-Item`.
            elif boundary != "|" or name not in _PIPE_FILTERS:
                piped = []
        if boundary == "(":
            outer.append(base)
        elif boundary == ")" and outer:
            base = outer.pop()
    return list(dict.fromkeys(hits))


def _link_target(item: str, base: Path) -> str:
    """Return where a link leads, or the word itself when it is no link."""
    full = _resolve(item, base)
    try:
        return os.path.realpath(full) if full is not None and os.path.islink(full) else item
    except (OSError, ValueError):
        return item


def _operands(arguments: list[str], valued: tuple[str, ...] = ()) -> list[str]:
    """Return the words that are not options; `valued` options also consume the next word."""
    found: list[str] = []
    skip = options_over = False
    for word in arguments:
        if skip:
            skip = False
        elif not options_over and word == "--":
            options_over = True
        elif not options_over and word.startswith("-") and len(word) > 1:
            skip = word in valued
        else:
            found.append(word)
    return found


def _unix_writes(name: str, arguments: list[str], root: Path, base: Path, check, put) -> None:
    if name in _ALL_OPERANDS:
        for word in _operands(arguments):
            check(word, base, removes=name in ("rm", "rmdir", "unlink"))
    elif name == "mv" or name in _DESTINATION:
        named = None
        # In rsync `-t`, `-m`, `-o` and `-g` are plain flags.
        target_options = () if name == "rsync" else ("-t", "--target-directory")
        valued = ("-e", "--exclude") if name == "rsync" else (*target_options, "-m", "-o", "-g")
        for index, word in enumerate(arguments):
            if word in target_options and index + 1 < len(arguments):
                named = arguments[index + 1]
            elif word.startswith("--target-directory="):
                named = word.split("=", 1)[1]
        operands = _operands(arguments, valued)
        sources = operands if named else operands[:-1]
        if not named and len(operands) < 2:
            return
        if name == "mv":
            for word in sources:
                check(word, base, removes=True)
        put(sources, (named + "/") if named else operands[-1], base)
    elif name in ("sed", "perl"):
        letters = "nErsz" if name == "sed" else "0-9nplawsE"
        if not any(word.startswith("--in-place") or re.match(rf"-[{letters}]*i", word) for word in arguments):
            return
        files: list[str] = []
        script_given = False
        skip = False
        for word in arguments:
            if skip:
                skip = False
            elif word in ("-f", "--file", "--expression") or re.fullmatch(r"-[A-Za-z0-9]*[eE]", word) and (
                    name == "perl" or word.endswith("e")):
                skip = script_given = True
            elif word.startswith(("--expression=", "--file=")):
                script_given = True
            elif not word.startswith("-"):
                files.append(word)
        for word in files if script_given else files[1:]:
            check(word, base)
    elif name == "dd":
        for word in arguments:
            if word.startswith("of="):
                check(word[3:], base)
    elif name in ("curl", "wget"):
        _download_writes(name, arguments, base, check)
    elif name == "git":
        rest = list(arguments)
        while rest and rest[0].startswith("-"):
            option = rest.pop(0)
            if option in ("-C", "-c", "--git-dir", "--work-tree") and rest:
                value = rest.pop(0)
                if option == "-C":
                    folder = _resolve(value, base)
                    if folder is None:
                        return
                    base = Path(folder)
        if not rest:
            return
        action, arguments = rest[0], rest[1:]

        def restore(word: str) -> None:
            top = re.match(r":(?:/|\(top\))(.*)", word)  # Counted from the project root.
            check(top[1] or ".", root, removes=True) if top else check(word, base, removes=True)

        forced = any(word in ("--force", "--discard-changes") or re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*", word)
                     for word in arguments)
        # A forced switch of branches throws away every uncommitted change.
        if forced and (action == "switch" or action == "checkout" and "--" not in arguments):
            check(".", root, removes=True)
        if action == "rm":
            for word in _operands(arguments):
                check(word, base, removes=True)
        elif action == "mv":
            operands = _operands(arguments)
            for word in operands[:-1]:
                check(word, base, removes=True)
            if len(operands) > 1:
                put(operands[:-1], operands[-1], base)
        elif action == "restore":
            flags = {letter for word in arguments if re.fullmatch(r"-[SWqpm23]+", word) for letter in word}
            staged = "--staged" in arguments or "S" in flags
            if staged and not ("--worktree" in arguments or "W" in flags):
                return  # Only the index changes.
            for word in _operands(arguments, ("-s", "--source")):
                restore(word)
        elif action == "checkout":
            if "--" in arguments:
                for word in arguments[arguments.index("--") + 1:]:
                    restore(word)
            # With these options the operands are branches and commits, not paths.
            elif not {"-b", "-B", "--orphan", "-t", "--track", "--detach"} & set(arguments):
                # Without `--` git takes a word that is no branch as a path.
                for word in _operands(arguments):
                    restore(word)


def _download_writes(name: str, arguments: list[str], base: Path, check) -> None:
    """Check the files curl and wget are told to write."""
    if name == "curl":
        long, short = ("--output",), r"-[sSLfkvgiIqn#O]*o(.*)"
    else:  # `-o` is wget's log file.
        long, short = ("--output-document", "--output-file"), r"-[qcNvbxr]*[Oo](.*)"
    targets: list[str] = []
    folder = ""
    remote_name = False
    for index, word in enumerate(arguments):
        following = arguments[index + 1] if index + 1 < len(arguments) else ""
        option, _, value = word.partition("=")
        attached = re.fullmatch(short, word)
        if option in long:
            targets.append(value or following)
        elif name == "curl" and option == "--output-dir":
            folder = value or following
        elif attached:
            targets.append(attached[1] or following)
        if name == "curl" and (word in ("--remote-name", "--remote-name-all")
                               or re.fullmatch(r"-[sSLfkvgiIqn#]*O[sSLfkvgiIqn#O]*", word)):
            remote_name = True
    if remote_name:  # `-O` saves under the last part of the URL, in the current folder.
        for word in arguments:
            address = word.split("://", 1)
            if len(address) == 2:
                path = re.split(r"[?#]", address[1])[0]
                if "/" in path:
                    targets.append(path.rsplit("/", 1)[1])
    for target in targets:
        if target and target != "-":
            check(os.path.join(folder, target), base)


def _powershell_script(name: str, arguments: list[str]) -> str:
    """Return the command text that `powershell` or `pwsh` is given, or nothing."""
    skip = False
    for index, word in enumerate(arguments):
        option = word.lower()
        if skip:
            skip = False
        elif len(option) > 1 and "-command".startswith(option):
            return " ".join(arguments[index + 1:])
        elif len(option) > 1 and "-file".startswith(option):
            return ""
        elif option.startswith("-"):
            # PowerShell takes any beginning of -ExecutionPolicy.
            skip = option in _POWERSHELL_HOST_VALUES or (len(option) > 2 and "-executionpolicy".startswith(option))
        else:  # Windows PowerShell reads a bare word as a command, pwsh as a script file.
            return " ".join(arguments[index:]) if name == "powershell" else ""
    return ""


def _powershell_parameters(arguments: list[str]) -> tuple[dict[str, list[str]], list[str], list[str]]:
    """Return the named parameters, the paths, and the positional words after the path."""
    named: dict[str, list[str]] = {}
    positional: list[str] = []
    parameter = None
    for word in arguments:
        if word.startswith("-") and len(word) > 1:
            key, _, value = word.partition(":")
            key = key.lower()
            parameter = key if key in _VALUE_PARAMETERS and not value else None
            if value:
                named.setdefault(key, []).extend(value.split(","))
        elif parameter:
            named.setdefault(parameter, []).extend(word.split(","))
            parameter = None
        else:
            positional.append(word)
    paths = [item for key in _PATH_PARAMETERS for item in named.get(key, [])]
    if not paths and positional:
        paths, positional = positional[0].split(","), positional[1:]
    return named, paths, positional


def _powershell_writes(name: str, arguments: list[str], base: Path, check, put) -> None:
    named, paths, positional = _powershell_parameters(arguments)
    if name == "remove-item":
        for word in [*paths, *(item for word in positional for item in word.split(","))]:
            check(word, base, removes=True)
    elif name in ("copy-item", "move-item"):
        targets = named.get("-destination") or positional[:1]
        if name == "move-item":
            for word in paths:
                check(word, base, removes=True)
        for target in targets:
            put(paths, target, base)
    elif name == "new-item":
        for folder in paths or ["."]:
            for item in named.get("-name") or [""]:
                check(os.path.join(folder, item) if item else folder, base)
    elif name == "rename-item":
        for word in paths:
            check(word, base, removes=True)
            for new in named.get("-newname") or positional[:1]:
                check(os.path.join(os.path.dirname(word), new), base)
    else:  # The content of the other commands is not a path.
        for word in paths:
            check(word, base)


def _resolve(raw: str, base: Path) -> str | None:
    """Return the absolute path a word names, or None when the text does not say."""
    text = raw.strip()
    if not text or any(mark in text for mark in "$`%") or text.startswith("~"):
        return None
    # Git Bash writes `C:\work` as `/c/work`.
    if os.name == "nt" and re.match(r"/[A-Za-z](/|$)", text):
        text = f"{text[1]}:{text[2:] or '/'}"
    path = Path(text)
    return os.path.normpath(path if path.is_absolute() else base / path)


def _relative(full: str, root: Path) -> str | None:
    """Return a project-relative path, or None outside the project."""
    for start in (root, root.resolve()):
        if os.path.splitdrive(full)[0].lower() != os.path.splitdrive(str(start))[0].lower():
            continue
        try:
            relative = os.path.relpath(full, start)
        except ValueError:  # A Windows device name such as `nul` is on no drive.
            continue
        if relative != ".." and not relative.startswith(".." + os.sep):
            return Path(relative).as_posix()
    return None


def _commands(command: str, *, powershell: bool):
    """Split a command line into (words, output redirect targets, boundary) in one pass."""
    words: list[str] = []
    redirects: list[str] = []
    pending: str | None = None  # The operator whose operand comes next.
    for kind, text in _tokens(command, powershell=powershell):
        if kind == "word":
            if pending in _REDIRECTS:
                if not (pending == ">&" and re.fullmatch(r"\d+|-", text)):
                    redirects.append(text)
            elif pending is None:
                words.append(text)
            pending = None
        elif text in _REDIRECTS or text in _INPUTS:
            pending = text
        else:
            yield words, redirects, text
            words, redirects, pending = [], [], None
    yield words, redirects, ""


def _tokens(command: str, *, powershell: bool):
    """Yield ("word", text) and ("operator", text); quoted operators stay part of their word.

    Comments are dropped, and so are here-document bodies, which are data. A brace that opens
    or closes a block separates commands.
    """
    escape = "`" if powershell else "\\"
    length, index = len(command), 0
    word: list[str] = []
    started = False
    heredocs: list[str] = []
    expect_delimiter = False
    quoted = False
    for_cmd = False  # The words belong to `cmd`, where a backslash separates folders.
    while index < length:
        char = command[index]
        if char == escape and index + 1 < length and not (for_cmd and not powershell and command[index + 1].isalnum()):
            if command[index + 1] not in "\r\n":
                word.append(command[index + 1])
                started = True
            index += 3 if command[index + 1:index + 3] == "\r\n" else 2
            continue
        if powershell and command.startswith(("@'", '@"'), index) and command[index + 2:index + 3] in ("\r", "\n"):
            end = command.find("\n" + command[index + 1] + "@", index + 2)
            end = length if end < 0 else end
            word.append(command[index + 2:end].strip("\r\n"))
            started, quoted, index = True, True, end + 3
            continue
        if powershell and char == "{" and word and word[-1] == "$":  # `${name}` is a variable.
            end = command.find("}", index)
            end = length - 1 if end < 0 else end
            word.append(command[index:end + 1])
            index = end + 1
            continue
        if char in "'\"":
            quoted = True
            end = index + 1
            while end < length and command[end] != char:
                if command[end] == escape and char == '"' and end + 1 < length:
                    if command[end + 1] in (escape, '"', "$", "`"):
                        end += 1
                word.append(command[end])
                end += 1
            started, index = True, end + 1
            continue
        operator = next((item for item in _OPERATORS if command.startswith(item, index)), None)
        brace = powershell and char in "{}"
        if operator is None and not brace and char not in " \t\r\n" and not (char == "#" and not started) \
                and not (char == "`" and not powershell):
            word.append(char)
            started, index = True, index + 1
            continue
        if started:
            text = "".join(word)
            # A digit right before a redirection is its file descriptor, not an operand.
            if not (operator and operator[0] in "<>" and text.isdigit()):
                if expect_delimiter:
                    # `1<<2` in arithmetic is a shift, not a here-document.
                    if not text.isdigit():
                        heredocs.append(text)
                    expect_delimiter = False
                elif text in ("{", "}") and not quoted:
                    yield "operator", ";"
                else:
                    for_cmd = for_cmd or text.lower() in ("cmd", "cmd.exe")
                    yield "word", text
            word, started, quoted = [], False, False
        if operator in (";", "&", "&&", "||", "|") or char == "\n":
            for_cmd = False
        if operator in ("<<", "<<-"):
            expect_delimiter = True
            index += len(operator)
        elif operator:
            yield "operator", operator
            index += len(operator)
        elif char == "#":
            end = command.find("\n", index)
            index = length if end < 0 else end
        elif char == "\n":
            yield "operator", ";"
            index += 1
            while heredocs and index < length:
                end = command.find("\n", index)
                end = length if end < 0 else end
                if command[index:end].strip() == heredocs[0]:
                    heredocs.pop(0)
                index = end + 1
        elif brace or char == "`":
            yield "operator", ";"
            index += 1
        else:
            index += 1
    if started and not expect_delimiter:
        yield "word", "".join(word)
