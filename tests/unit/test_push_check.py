"""The Claude Code hook that runs the privacy check before a push."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
HOOK = REPOSITORY / ".claude" / "hooks" / "check_before_push.py"


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hook = load("check_before_push", HOOK)


class PushTests(unittest.TestCase):
    HERE = Path("start")

    def find(self, command, powershell=False):
        return hook.find_push(command, self.HERE, powershell)

    def test_a_push_that_comes_first_is_read(self):
        for command in ("git push", "git push -u origin", "git -c a.b=c push", "git --no-pager push", "git push 2>&1 | tail -5",
                        "git push > log.txt && gh pr create", "# publish\ngit push", "git push -o ci.skip origin", "git push --repo origin",
                        "git \\\n  push", "git push # note\ngh pr create"):
            self.assertEqual((self.HERE, ["HEAD"]), self.find(command), command)
        for command in ("git -C other push", "cd other && git push", "cd other; git push", 'git -C "other" push', "cd other\ngit push"):
            self.assertEqual((self.HERE / "other", ["HEAD"]), self.find(command), command)
        self.assertEqual((self.HERE / "work (x)", ["HEAD"]), self.find('git -C "work (x)" push'))
        self.assertEqual((self.HERE / "a" / "b", ["HEAD"]), self.find("cd a && git -C b push"))

    def test_a_push_after_another_command_must_be_run_alone(self):
        for command in ("git add -A && git commit -m x && git push", "git checkout other; git push", "git status\ngit push", "(cd a && git push)",
                        "cd a && git pull; cd b && git push", "cd - ; git push", "if true; then git push; fi", "timeout -k 5 60 git push",
                        "A=1 git push", "out=$(git push)", "{ git push; }", "git push; git commit -m x; git push", "git --git-dir=x push",
                        "git commit -F - <<'EOF'\nit's done\nEOF\ngit push", "# don't\ntrue; git push; echo 'x'", "true | xargs git push",
                        "git -C $(git rev-parse --show-toplevel) push", "git -C $(a $(b)) push", "echo `git push`",
                        "git add -A && git -C ${REPO} push", "git commit -m $'don\\'t x' && git push && echo 'ok'",
                        "git commit -am x && git -C /My\\ Dir push", "true; C:\\\\Git\\\\git.exe push"):
            with self.assertRaises(hook.Unclear, msg=command):
                self.find(command)
        for command in ("$out = git push", "try { git push } catch { throw }", "if ($?) { git push }", "true; & 'C:\\Git\\git.exe' push",
                        "git -C (git rev-parse --show-toplevel) push", "git commit -m @' \nx\n'@; git push"):
            with self.assertRaises(hook.Unclear, msg=command):
                self.find(command, powershell=True)

    def test_a_windows_path_is_read_as_the_shell_reads_it(self):
        for command in (r"git -C D:\work\x push", r"cd D:\work\x; git push", r"Set-Location D:\work\x; git push",
                        r"set-location -LiteralPath 'D:\work\x'; git push", r"& 'C:\Program Files\Git\git.exe' -C D:\work\x push",
                        "git -C D:\\work\\x `\n  push"):
            self.assertEqual((self.HERE / r"D:\work\x", ["HEAD"]), self.find(command, powershell=True), command)
        self.assertEqual((self.HERE / "D:workx", ["HEAD"]), self.find(r"git -C D:\work\x push"), "Bash removes the backslashes")

    def test_what_is_pushed(self):
        for command, refs in (("git push -u origin a +b:c", ["a", "b"]), ("git push --all", ["--branches"]), ("git push --mirror", ["--all"]),
                              ("git push --tags", ["HEAD", "--tags"]), ("git push origin a --tags", ["a", "--tags"]),
                              ("git push origin 'refs/heads/*'", ["--branches"]),
                              ("git push origin 'refs/tags/*'", ["--tags"]), ("git push origin 'refs/*'", ["--all"]), ("git push origin :", ["--branches"]),
                              ("git push origin tag v9", ["v9"]), ("git push origin -o x a", ["a"]),
                              ("git push origin :gone", []), ("git push origin --delete gone", [])):
            self.assertEqual((self.HERE, refs), self.find(command), command)

    def test_other_commands_are_not_a_push(self):
        for command in ("git status", "git stash push", "git -C $(pwd) stash push", "git -C ${A} status # git push", "(git status)",
                        "cat <<\\EOF\ngit push\nEOF", "cat <<'END-OF-FILE'\ngit push\nEND-OF-FILE", 'git commit -m "git push"', "echo git push", "git log --grep push", "",
                        "cat > a.md <<'EOF'\ncd project\ngit push\nEOF", "git commit -m \"$(cat <<'EOF'\nit's\n\ngit push is checked\nEOF\n)\""):
            self.assertIsNone(self.find(command), command)
        for command in ("git commit -m @'\nit's\ngit push\n'@", "<# git push #> git status"):
            self.assertIsNone(self.find(command, powershell=True), command)
        self.assertEqual((self.HERE, ["HEAD"]), self.find("git push *>&1", powershell=True))

    def test_a_long_command_is_read_quickly(self):
        started = time.monotonic()
        self.assertEqual(0, hook.count_pushes("cat <<'EOF' > a.cpp\n" + "std::cout << value << other;\n" * 5000 + "(" * 5000, False))
        self.assertLess(time.monotonic() - started, 10)


class PushedCommitsTests(unittest.TestCase):
    PRIVATE = "see /home/ivanov/work\n"  # privacy: ok

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name) / "\u043f\u0440\u043e\u0435\u043a\u0442"
        remote = Path(folder.name) / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.repo)], check=True, capture_output=True)
        self.git("config", "user.email", "a@example.com")
        self.git("config", "user.name", "a")
        self.git("remote", "add", "origin", str(remote))
        self.commit("tools/check_privacy.py", "# only marks a checkout of this repository\n")
        self.commit("old.txt", self.PRIVATE)
        self.git("push", "-q", "origin", "main")

    def git(self, *arguments):
        subprocess.run(["git", *arguments], cwd=self.repo, check=True, capture_output=True)

    def commit(self, name, text):
        path = self.repo / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "change")

    def push(self, command="git push"):
        event = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.repo)}, ensure_ascii=False)
        done = subprocess.run([sys.executable, str(HOOK)], input=event.encode("utf-8"), capture_output=True, timeout=60)
        return done.returncode, done.stderr.decode("utf-8", "replace")

    def test_what_a_remote_already_has_does_not_stop_a_clean_push(self):
        self.commit("a.txt", "fine\n")
        self.assertEqual((0, ""), self.push())

    def test_a_private_path_stops_the_push_even_when_a_later_commit_removes_it(self):
        self.commit("a.txt", self.PRIVATE)
        self.commit("a.txt", "fine\n")
        code, reason = self.push()
        self.assertEqual(2, code)
        self.assertRegex(reason, r"[0-9a-f]{7,} a\.txt:1: user-folder")

    def test_the_branch_that_is_named_is_checked(self):
        self.git("checkout", "-q", "-b", "other")
        self.commit("a.txt", self.PRIVATE)
        self.git("checkout", "-q", "main")
        self.assertEqual(0, self.push()[0])
        self.assertEqual(2, self.push("git push origin other")[0])

    def test_every_branch_and_tag_that_is_pushed_is_checked(self):
        self.git("checkout", "-q", "-b", "other")
        self.commit("a.txt", self.PRIVATE)
        self.git("checkout", "-q", "main")
        self.assertEqual(0, self.push()[0])
        self.assertEqual(2, self.push("git push --all")[0])
        self.assertEqual(0, self.push("git push --tags")[0])
        self.git("tag", "x", "other")
        self.assertEqual(2, self.push("git push --tags")[0])

    def test_a_branch_named_like_a_folder_is_checked(self):
        self.git("checkout", "-q", "-b", "tools")
        self.commit("a.txt", "fine\n")
        self.assertEqual((0, ""), self.push("git push origin tools"))

    def test_a_folder_that_cannot_be_found_stops_the_push(self):
        for command in ("git -C missing push", 'cd "$FOLDER" && git push', "git -C `pwd` push"):
            code, reason = self.push(command)
            self.assertEqual(2, code, command)
            self.assertIn("folder", reason)

    def test_a_name_that_cannot_be_read_stops_the_push(self):
        code, reason = self.push('git push origin "$BRANCH"')
        self.assertEqual(2, code)
        self.assertIn("without a variable", reason)

    def test_a_commit_made_in_the_same_command_is_not_pushed_unchecked(self):
        code, reason = self.push("git add -A && git commit -m x && git push")
        self.assertEqual(2, code)
        self.assertIn("separate command", reason)

    def test_another_repository_is_left_alone(self):
        (self.repo / "tools" / "check_privacy.py").unlink()
        self.commit("a.txt", self.PRIVATE)
        self.assertEqual((0, ""), self.push())


if __name__ == "__main__":
    unittest.main()
