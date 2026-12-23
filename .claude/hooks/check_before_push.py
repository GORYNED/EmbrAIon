"""Claude Code hook (PreToolUse, Bash and PowerShell): a `git push` from a checkout of this repository runs the privacy check first.

A pushed commit stays reachable by its hash, so a private name must be found before the push; the `privacy` workflow sees it only afterwards.
Every commit that no remote has yet is checked (`tools/check_privacy.py --unpushed`). Exit code 0: go on. 2: the push is stopped and the agent
reads the reason on stderr. The hook reads the command's text, so a push hidden in a script is not seen; the workflow is the second line.
Standard library only; Python 3.10 or newer.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

CHECK = Path(__file__).resolve().parents[2] / "tools" / "check_privacy.py"
#: Options of `git` itself (before the subcommand) that take the next word as their value.
_WITH_VALUE = {"-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
#: Words that may stand before the command that really runs.
_BEFORE = {"{", "!", "if", "then", "else", "elif", "do", "while", "until", "time", "timeout", "command", "builtin", "env", "nohup", "nice"}
#: Commands that change the folder, in Bash and PowerShell.
_CHANGE_FOLDER = {"cd", "chdir", "pushd", "sl", "set-location", "push-location"}
#: Options of `git push` that push many refs, and what `git log` calls these refs.
_MANY = {"--all": "--branches", "--branches": "--branches", "--mirror": "--all", "--tags": "--tags"}


def _folder(base: Path, given: str) -> Path:
    if os.name == "nt":  # Git Bash writes `/d/work` for `D:/work`
        given = re.sub(r"^/([A-Za-z])(?=/|$)", r"\1:", given)
    return base / Path(given).expanduser()


def _words(part: str, powershell: bool) -> list[str]:
    lexer = shlex.shlex(part, posix=True, punctuation_chars=False)
    lexer.whitespace_split, lexer.commenters = True, ""
    if powershell:
        lexer.escape = ""  # a backslash is an ordinary character there
    try:
        return list(lexer)
    except ValueError:  # an unclosed quote, because the split cut through a quoted text
        return part.split()


def _sources(words: list[str]) -> list[str]:
    """What `git push <words>` pushes, in the words of `git log`."""
    many = [_MANY[word] for word in words if word in _MANY]
    named = [word for word in words if not word.startswith("-")][1:]  # the first one is the remote
    sources = [source for word in named if (source := word.lstrip("+").split(":")[0])]
    sources = ["--branches" if "*" in source else source for source in sources]
    if not sources and set(many) <= {"--tags"}:
        sources = ["HEAD"]
    return sources + many


def pushes(command: str, cwd: Path, powershell: bool = False) -> list[tuple[Path, list[str]]]:
    """(folder, what is pushed) of every `git push` in this shell command."""
    found, here = [], cwd
    for part in re.split(r"&&|\|\||[;|&\n()]", command):
        words = _words(part, powershell)
        while words and (words[0] in _BEFORE or re.match(r"^([A-Za-z_]\w*=|\d+[smhd]?$)", words[0])):
            words.pop(0)
        if words and words[0].lower() in _CHANGE_FOLDER:
            here = _folder(here, next((word for word in words[1:] if not word.startswith("-")), "."))
        if not words or re.split(r"[\\/]", words[0])[-1].lower() not in ("git", "git.exe"):
            continue
        folder, index = here, 1
        while index < len(words) and words[index].startswith("-"):
            if words[index] == "-C" and index + 1 < len(words):
                folder = _folder(folder, words[index + 1])
                index += 1
            elif words[index] in _WITH_VALUE:
                index += 1
            index += 1
        if index < len(words) and words[index] == "push":
            found.append((folder, _sources(words[index + 1:])))
    return found


def git(folder: Path, *arguments: str) -> str | None:
    done = subprocess.run(["git", *arguments], cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return done.stdout.strip() if done.returncode == 0 else None


def stop(reason: str) -> int:
    print("The push is stopped: " + reason, file=sys.stderr)
    print("privacy check did not pass")
    return 2


def main() -> int:
    event = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    cwd = Path(event.get("cwd") or os.getcwd())
    command = (event.get("tool_input") or {}).get("command") or ""
    for folder, sources in pushes(command, cwd, event.get("tool_name") == "PowerShell"):
        if not folder.is_dir():
            return stop(f"its folder was not found ({folder}), so the privacy check cannot tell what is pushed. Write the folder as a plain "
                        "path, without a variable, with forward slashes or in quotes.")
        top = git(folder, "rev-parse", "--show-toplevel")
        if top is None or not (Path(top) / "tools" / CHECK.name).is_file():
            continue  # a push of another repository
        spec = importlib.util.spec_from_file_location("check_privacy", CHECK)
        check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check)
        check.ROOT = Path(top)
        refs = {source if source.startswith("--") or git(folder, "rev-parse", "--verify", "--quiet", source + "^{commit}") else "HEAD"
                for source in sources}
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = check.main(["--no-branch", *(f"--unpushed={ref}" for ref in sorted(refs))])
        if code != 0:
            return stop("the privacy check did not pass. Change the commit that is named: a new commit on top would still publish it.\n"
                        + output.getvalue())
    return 0


if __name__ == "__main__":
    sys.exit(main())
