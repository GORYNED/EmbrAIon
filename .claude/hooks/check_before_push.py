"""Claude Code hook (PreToolUse, Bash and PowerShell): a `git push` from a checkout of this repository runs the privacy check first.

A pushed commit stays reachable by its hash, so a private name must be found before the push; the `privacy` workflow sees it only afterwards.
Every commit that no remote has yet is checked (`tools/check_privacy.py --unpushed`). Exit code 0: go on. 2: the push is stopped and the agent
reads the reason on stderr.

The hook runs before the whole command, so it cannot see a commit that the same command makes. The push must therefore come first in its
command, at most after one `cd <folder> &&`; any other push is stopped with that advice. Not seen: a push inside a script, an alias or a quoted
text (`bash -c '...'`), the message of an annotated tag, and a text that only a merge commit adds. The workflow is the second line.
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
from bisect import bisect_right
from pathlib import Path

CHECK = Path(__file__).resolve().parents[2] / "tools" / "check_privacy.py"
#: Options of `git` itself (before the subcommand) that take the next word as their value.
_GIT_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
#: Options of `git push` that take the next word as their value.
_PUSH_VALUE = {"-o", "--push-option", "--receive-pack", "--exec", "--repo"}
#: Commands that change the folder, in Bash and PowerShell.
_CHANGE_FOLDER = {"cd", "chdir", "pushd", "sl", "set-location", "push-location"}
#: Commands that only print or search for the words after them.
_PRINT = {"echo", "printf", "write-output", "write-host", "grep", "rg", "select-string"}
#: Options of `git push` that push many refs, and what `git log` calls these refs.
_MANY = {"--all": "--branches", "--branches": "--branches", "--mirror": "--all", "--tags": "--tags"}
_HEREDOC = re.compile(r"""(?<!<)<<-?[ \t]*(?:\\?(\w+)|'([^'\n]+)'|"([^"\n]+)")""")
_HERE_STRING = re.compile(r"@(['\"])[ \t]*\n.*?\n\1@", re.DOTALL)
#: A quoted text, a comment or an escaped character, in the order in which they stand.
_BASH_TEXT = re.compile(r"""\$'(?:\\.|[^'\\])*'|'[^']*'|"(?:\\.|[^"\\])*"|(?:^|(?<=\s))\#[^\n]*|\\.""", re.DOTALL)
_POWERSHELL_TEXT = re.compile(r"""<\#.*?\#>|'[^']*'|"(?:`.|[^"`])*"|(?:^|(?<=\s))\#[^\n]*|`.""", re.DOTALL)
#: What the shell replaces inside a command, the innermost first; it can be a command itself.
_INNER = re.compile(r"\$?\(([^()]*)\)")
_BACKTICKS = re.compile(r"`([^`]*)`")


class Unclear(Exception):
    """A push whose commits cannot be told before the command runs."""


def _is_git(word: str) -> bool:
    return re.split(r"[\\/]", word)[-1].lower() in ("git", "git.exe")


def _after_options(words: list[str], index: int) -> int:
    """The place of the subcommand of `git`, where `index` is the place of the word after `git`."""
    while index < len(words) and words[index].startswith("-"):
        index += 2 if words[index] in _GIT_VALUE else 1
    return index


def _without_heredocs(command: str) -> str:
    lines = command.split("\n")
    places: dict[str, list[int]] = {}
    for index, line in enumerate(lines):
        places.setdefault(line.strip(), []).append(index)
    kept, index = [], 0
    while index < len(lines):
        kept.append(lines[index])
        for match in _HEREDOC.finditer(lines[index]):
            ends = places.get(match.group(1) or match.group(2) or match.group(3), [])
            after = bisect_right(ends, index)
            index = ends[after] if after < len(ends) else index
        index += 1
    return "\n".join(kept)


def _without_comments(command: str, powershell: bool) -> str:
    return (_POWERSHELL_TEXT if powershell else _BASH_TEXT).sub(lambda match: "" if match.group(0)[0] in "#<" else match.group(0), command)


def count_pushes(command: str, powershell: bool) -> int:
    """How often `git push` stands in the command, outside quoted texts and comments. `Q` stands for a text that does not matter."""
    def plain(match: re.Match[str]) -> str:
        text = match.group(0)
        if text[0] in "#<":
            return ""
        if text[0] in "'\"":
            return "git" if _is_git(text[1:-1]) else "Q"
        if text[0] == "$" or not (text[1].isalnum() or text[1] in "._-/\\"):  # `$'...'`, or an escaped space or sign
            return "Q"
        return text[1].replace("\\", "/")

    def take_out(match: re.Match[str]) -> str:
        parts.append(match.group(1))
        return "Q"

    parts: list[str] = []
    command = _HERE_STRING.sub("Q", command) if powershell else _without_heredocs(command)
    command = (_POWERSHELL_TEXT if powershell else _BASH_TEXT).sub(plain, command)
    command = re.sub(r"\$\{[^{}]*\}", "Q", command)
    if not powershell:
        command = _BACKTICKS.sub(take_out, command)
    found = 1
    while found:
        command, found = _INNER.subn(take_out, command)
    count = 0
    for part in re.split(r"[;|&\n(){}]", "\n".join([command, *parts])):
        words = part.split()
        if words and words[0].lower() not in _PRINT:
            places = (_after_options(words, index + 1) for index, word in enumerate(words) if _is_git(word))
            count += sum(place < len(words) and words[place] == "push" for place in places)
    return count


def _statements(command: str, powershell: bool) -> list[tuple[list[str], str]]:
    """The first two simple commands as (words, what stands after them), read as the shell reads them, without redirections."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|()<>\n")
    lexer.whitespace_split, lexer.commenters, lexer.whitespace = True, "", " \t"
    if powershell:
        lexer.escape = "`"
    found: list[tuple[list[str], str]] = []
    words: list[str] = []
    skip = False
    while len(found) < 2:
        try:
            token = lexer.get_token()
        except ValueError:  # an unclosed quote
            token = None
        if token is None:
            found.append((words, ""))
            break
        if skip:
            skip = False
        elif token and not token.strip(";&|()<>\n"):
            if "<" in token or ">" in token:  # a redirection: `2>&1`, `> file`
                skip = True
                if words and (words[-1].isdigit() or powershell and words[-1] == "*"):
                    words.pop()
            elif powershell and token == "&" and not words:
                pass  # the call operator: `& "C:\...\git.exe" push`
            else:
                found.append((words, token.strip("\n") or "\n"))
                words = []
        else:
            words.append(token)
    return found


def _folder(base: Path, given: str) -> Path:
    if os.name == "nt":  # Git Bash writes `/d/work` for `D:/work`
        given = re.sub(r"^/([A-Za-z])(?=/|$)", r"\1:", given)
    return base / Path(given).expanduser()


def _sources(words: list[str]) -> list[str]:
    """What `git push <words>` pushes, in the words of `git log`. Empty when it only deletes."""
    many, named, index = [], [], 0
    while index < len(words):
        word = words[index]
        if word in _MANY:
            many.append(_MANY[word])
        elif not word.startswith("-"):
            named.append(word)
        index += 2 if word in _PUSH_VALUE else 1
    refs = [word.lstrip("+") for word in named[1:] if word != "tag"]  # the first one is the remote
    if "--delete" in words or "-d" in words:
        return []
    sources = [ref.split(":")[0] if "*" not in ref and ref != ":" else "--tags" if ref.startswith("refs/tags/")
               else "--all" if ref.startswith("refs/*") else "--branches" for ref in refs]
    if not refs and set(many) <= {"--tags"}:
        sources = ["HEAD"]
    return [source for source in sources if source] + many


def find_push(command: str, cwd: Path, powershell: bool = False) -> tuple[Path, list[str]] | None:
    """(folder, what is pushed) when the command is a push, None when it has none. Raises Unclear for a push that cannot be read for sure."""
    command = command.replace("\r\n", "\n")
    command = command.replace("`\n", " ") if powershell else command.replace("\\\n", "")
    count = count_pushes(command, powershell)
    statements = _statements(_without_comments(command, powershell).strip(), powershell)
    folder = cwd
    words, after = statements[0]
    if words and words[0].lower() in _CHANGE_FOLDER and after in ("&&", ";", "\n") and len(statements) > 1:
        paths = [word for word in words[1:] if word.lower() not in ("--", "-path", "-literalpath")]
        if len(paths) == 1 and not paths[0].startswith("-"):
            folder, words = _folder(cwd, paths[0]), statements[1][0]
    if words and _is_git(words[0]):
        place = _after_options(words, 1)
        if place < len(words) and words[place] == "push":
            options = words[1:place]
            if count > 1 or any(option.startswith(("--git-dir", "--work-tree")) for option in options):
                raise Unclear
            for index, option in enumerate(options[:-1]):
                if option == "-C" and (index == 0 or options[index - 1] not in _GIT_VALUE):
                    folder = _folder(folder, options[index + 1])
            return folder, _sources(words[place + 1:])
    if count:
        raise Unclear
    return None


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
    try:
        push = find_push(command, cwd, event.get("tool_name") == "PowerShell")
    except Unclear:
        return stop("the privacy check runs before this command and cannot tell what it will push. Run the push as a separate command: "
                    "`git push ...` or `git -C <folder> push ...`, with nothing before it.")
    if push is None:
        return 0
    folder, sources = push
    if not folder.is_dir():
        return stop(f"its folder was not found ({folder}), so the privacy check cannot tell what is pushed. Write the folder as a plain "
                    "path, without a variable, with forward slashes or in quotes.")
    top = git(folder, "rev-parse", "--show-toplevel")
    if top is None or not (Path(top) / "tools" / CHECK.name).is_file():
        return 0  # a push of another repository
    for source in sources:
        if not source.startswith("--") and git(folder, "rev-parse", "--verify", "--quiet", source + "^{commit}") is None:
            return stop(f"`{source}` is not a branch, tag or commit here. Write its name, without a variable.")
    if not sources:
        return 0  # it only deletes
    spec = importlib.util.spec_from_file_location("check_privacy", CHECK)
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    check.ROOT = Path(top)
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        code = check.main(["--no-branch", *(f"--unpushed={source}" for source in sorted(set(sources)))])
    if code == 2:
        return stop("the privacy check could not run.\n" + output.getvalue())
    if code != 0:
        return stop("the privacy check did not pass. Change the commit that is named: a new commit on top would still publish it.\n"
                    + output.getvalue())
    return 0


if __name__ == "__main__":
    sys.exit(main())
