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


def _folder(base: Path, given: str) -> Path:
    if os.name == "nt":  # Git Bash writes `/d/work` for `D:/work`
        given = re.sub(r"^/([A-Za-z])(?=/|$)", r"\1:", given)
    return base / Path(given).expanduser()


def pushes(command: str, cwd: Path) -> list[tuple[Path, list[str]]]:
    """(folder, what is pushed) of every `git push` in this shell command."""
    found, here = [], cwd
    for part in re.split(r"&&|\|\||[;|&\n()]", command):
        try:
            words = shlex.split(part)
        except ValueError:  # an unclosed quote, because the split cut through a quoted text
            words = part.split()
        while words and (words[0] in _BEFORE or re.match(r"^([A-Za-z_]\w*=|\d+[smhd]?$)", words[0])):
            words.pop(0)
        if len(words) > 1 and words[0] == "cd":
            here = _folder(here, words[1])
        if not words or Path(words[0]).name.lower() not in ("git", "git.exe"):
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
            named = [word for word in words[index + 1:] if not word.startswith("-")][1:]  # the first one is the remote
            sources = [word.lstrip("+").split(":")[0] for word in named]
            found.append((folder if folder.is_dir() else cwd, [source for source in sources if source] or ["HEAD"]))
    return found


def git(folder: Path, *arguments: str) -> str | None:
    done = subprocess.run(["git", *arguments], cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return done.stdout.strip() if done.returncode == 0 else None


def main() -> int:
    event = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    cwd = Path(event.get("cwd") or os.getcwd())
    for folder, sources in pushes((event.get("tool_input") or {}).get("command") or "", cwd):
        top = git(folder, "rev-parse", "--show-toplevel")
        if top is None or not (Path(top) / "tools" / CHECK.name).is_file():
            continue  # a push of another repository
        spec = importlib.util.spec_from_file_location("check_privacy", CHECK)
        check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check)
        check.ROOT = Path(top)
        refs = {source if git(folder, "rev-parse", "--verify", "--quiet", source + "^{commit}") else "HEAD" for source in sources}
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = check.main(["--no-branch", *(f"--unpushed={ref}" for ref in sorted(refs))])
        if code != 0:
            print("The push is stopped: the privacy check did not pass. Change the commit that is named: a new commit on top would still "
                  "publish it.\n" + output.getvalue(), file=sys.stderr)
            print("privacy check did not pass")
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
