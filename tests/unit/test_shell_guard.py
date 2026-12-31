from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from embraion import cli
from embraion.protected_paths import SHELL_GUARD_HOOK, merge_permission_settings
from embraion.shell_guard import guard_shell
from embraion.versioning import resolve_project_runtime

WRITES = (
    "echo x >> migrations/001.sql",
    "echo x>migrations/001.sql",
    "printf x 2> ./migrations/new.sql",
    "cd migrations && echo x >> 001.sql",
    "cat notes.txt | tee -a migrations/001.sql",
    "sed -i 's/a/b/' migrations/001.sql",
    "perl -pi -e 's/a/b/' migrations/001.sql",
    "rm -f migrations/001.sql",
    "rm -rf migrations",
    "mv migrations/001.sql old.sql",
    "cp new.sql migrations/002.sql",
    "cp -t migrations new.sql",
    "git rm migrations/001.sql",
    "git checkout HEAD -- migrations/001.sql",
    "dd if=a of=migrations/001.sql",
    "FOO=1 sudo rm migrations/001.sql",
    "bash -c 'echo x >> migrations/001.sql'",
    "make build;\ntruncate -s 0 migrations/001.sql",
    "cat <<'EOF' > migrations/002.sql\nselect 1;\nEOF",
    "echo x >> .claude/settings.json",
    "cp new.sql migrations/002.sql 2>/dev/null",
    "cp new.sql migrations/002.sql 2>&1",
    "echo x >& migrations/001.sql",
    "cd \"$(git rev-parse --show-toplevel)\" && echo x >> migrations/001.sql",
    "cd ~/proj && echo x >> migrations/001.sql",
    "(cd web && npm ci) && rm migrations/001.sql",
    "NOW=$(date); rm migrations/001.sql",
    "(echo a; echo b)>migrations/x.sql",
    "sed -Ei 's/a/b/' migrations/001.sql",
    "sed -i -e 's/a/b/' migrations/001.sql",
    "perl -0pi -e 's/a/b/' migrations/001.sql",
    "perl -pi.bak -e 's/a/b/' migrations/001.sql",
    "git -C . rm migrations/001.sql",
    "mv new.sql migrations",
    "echo x >> \\\nmigrations/001.sql",
    "{ rm migrations/001.sql; }",
    "cp \"$f\" migrations/",
    "mv \"$TMP\" migrations",
    "for f in *.sql; do cp \"$f\" migrations/; done",
    "cp -t migrations \"$f\"",
    "function f { rm migrations/001.sql; }",
    "pushd web && npm ci && popd && rm migrations/001.sql",
    "x=$((1<<2))\nrm migrations/001.sql",
    "rsync -r -t new/ migrations/",
    "git checkout migrations/001.sql",
    "git checkout .",
    "git restore :/",
    "git checkout -- :/",
    "git restore ':(top)'",
    "cd web && git restore :/migrations/001.sql",
    "git restore ':(top)migrations'",
    "git checkout -f",
    "git checkout -f main",
    "git checkout --force main",
    "git switch -f main",
    "git switch --discard-changes main",
    "git checkout -- .",
    "git checkout HEAD -- .",
    "git restore .",
    "git restore src/..",
    "git restore --staged --worktree .",
    "git restore -SW .",
    "git checkout HEAD migrations/001.sql",
    "powershell -Command 'Remove-Item migrations/001.sql'",
    "pwsh -NoProfile -c 'Set-Content migrations/001.sql x'",
    "powershell.exe -ExecutionPolicy Bypass \"Remove-Item migrations/001.sql\"",
    "cmd /c del migrations\\001.sql",
    "cmd //c \"del /q /f migrations\\001.sql\"",
    "cmd /c copy /y new.sql migrations\\002.sql",
    "curl -o migrations/001.sql https://example.com/a",
    "curl -sSLo migrations/001.sql https://example.com/a",
    "curl --output migrations/001.sql https://example.com/a",
    "curl --output=migrations/001.sql https://example.com/a",
    "curl --output-dir migrations -O https://example.com/001.sql",
    "cd migrations && curl -O https://example.com/001.sql",
    "wget -O migrations/001.sql https://example.com/a",
    "wget -qOmigrations/001.sql https://example.com/a",
    "wget --output-document=migrations/001.sql https://example.com/a",
)

READS = (
    "cat migrations/001.sql",
    "ls migrations/",
    "grep -r drop migrations > report.txt",
    "cp migrations/001.sql /tmp/copy.sql",
    "python -m unittest 2>&1 | tail -5",
    "echo 'see migrations/001.sql' > notes.md",
    "git commit -m 'migrations/001.sql > old'",
    "git log -- migrations/001.sql",
    "sed -n 1,5p migrations/001.sql",
    "cat <<'EOF' > notes.md\nrm migrations/001.sql\necho x > migrations/001.sql\nEOF",
    "rm build/output.txt",
    "echo x > \"$TARGET\"",
    "echo x > ../elsewhere/migrations/001.sql",
    "mv dist/app.js .",
    "git mv src/a.py .",
    "mv notes.txt docs/",
    "grep '>' migrations/001.sql",
    "(cd migrations && ls) > listing.txt",
    "sed -i 's/migrations/schema/' src/app.py",
    "tee copy.sql < migrations/001.sql",
    "echo ok # > migrations/001.sql",
    "cp \"$f\" docs/",
    "mv \"$f\" .",
    "pushd migrations && popd && rm build.txt",
    "find . -name '*.pyc' -exec rm {} \\;",
    "git checkout main",
    "git restore :/docs",
    "git checkout -- ':(top)src'",
    "git switch main",
    "git checkout -b x",
    "git restore --staged .",
    "git restore -S migrations/001.sql",
    "git restore src",
    "cd docs && git checkout .",
    "git checkout -b migrations-fix",
    "git checkout -b migrations/fix",
    "git checkout --track origin/migrations/fix",
    "curl -O https://example.com/migrations/a",
    "curl https://example.com/migrations/001.sql",
    "curl -o out.json https://example.com/migrations/001.sql",
    "wget -qO- https://example.com/migrations/001.sql",
    "cmd /c dir migrations",
    "cmd /c type migrations\\001.sql",
    "powershell -Command 'Get-Content migrations/001.sql'",
    "pwsh -File build.ps1 migrations/001.sql",
)


class ShellGuardTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        (self.root / ".embraion").mkdir()
        (self.root / "migrations").mkdir()
        self.policy = self.root / ".embraion" / "policy.yaml"
        self.policy.write_text("sources:\n  protected: [migrations/**]\n", encoding="utf-8")

    def decide(self, command: str, *, tool: str = "Bash", cwd: Path | None = None) -> dict:
        return guard_shell({"hook_event_name": "PreToolUse", "tool_name": tool,
                            "tool_input": {"command": command}, "cwd": str(cwd or self.root)})

    def test_plain_writes_ask(self) -> None:
        for command in WRITES:
            with self.subTest(command=command):
                decision = self.decide(command)
                self.assertEqual("ask", decision["hookSpecificOutput"]["permissionDecision"])

    def test_reads_and_other_writes_stay_silent(self) -> None:
        for command in READS:
            with self.subTest(command=command):
                self.assertEqual({}, self.decide(command))

    def test_powershell_forms(self) -> None:
        for command in ("Add-Content migrations\\001.sql 'x'", "'x' | Out-File -FilePath migrations/001.sql",
                        "Remove-Item .\\migrations -Recurse", "Copy-Item a.sql -Destination migrations\\b.sql",
                        "Copy-Item new.sql migrations\\b.sql -ErrorAction Stop", "Set-Content -Path:migrations/a x",
                        "rm a.txt,migrations\\001.sql", "ni -ItemType File -Path migrations -Name b.sql",
                        "Copy-Item $src migrations", "Get-ChildItem *.sql | Copy-Item -Destination migrations",
                        "Get-Item a.sql | Move-Item -Destination migrations",
                        "try { Set-Content migrations/a.sql x } catch { }",
                        "1..3 | ForEach-Object {Add-Content migrations/a.sql $_}",
                        "if ($ok) { Get-Date } else { Remove-Item migrations/a.sql }",
                        "@'\ndon't\n'@ | Set-Content migrations/a.sql"):
            with self.subTest(command=command):
                self.assertTrue(self.decide(command, tool="PowerShell"))
        for command in ("Get-Content migrations\\001.sql", "Add-Content .gitignore '.claude/settings.json'",
                        "Set-Content notes.md -Value 'migrations/001.sql'", "mv dist\\app.js .",
                        "Set-Content ${env:TEMP}\\a.txt x", "@'\nrm migrations/a.sql\n'@ | Set-Content notes.md"):
            with self.subTest(command=command):
                self.assertEqual({}, self.decide(command, tool="PowerShell"))

    def test_powershell_pipelines_and_nested_shells(self) -> None:
        for command in ("Get-ChildItem migrations | Remove-Item", "gci -Path migrations -Recurse | Remove-Item -Force",
                        "ls migrations | Sort-Object Name | rm", "Get-Item migrations/001.sql |\nRemove-Item",
                        "Get-ChildItem migrations | Move-Item -Destination old",
                        "'migrations/001.sql' | Remove-Item",
                        "Get-ChildItem migrations | Where-Object { $_.Length -gt 0 } | Remove-Item",
                        "gci migrations | ? { $_.Name } | Remove-Item",
                        "powershell -Exec Bypass -Command 'Remove-Item migrations/001.sql'",
                        "cmd /c del migrations\\001.sql", "pwsh -Command 'Remove-Item migrations/001.sql'"):
            with self.subTest(command=command):
                self.assertTrue(self.decide(command, tool="PowerShell"))
        for command in ("Get-ChildItem migrations", "Get-ChildItem migrations | Select-Object Name",
                        "Get-ChildItem migrations; Remove-Item build.txt",
                        "Get-ChildItem migrations | Out-String\nRemove-Item build.txt",
                        "Get-ChildItem build | Remove-Item", "Get-ChildItem migrations | Copy-Item -Destination old",
                        "cmd /c dir migrations", "powershell -Command 'Get-Content migrations/001.sql'"):
            with self.subTest(command=command):
                self.assertEqual({}, self.decide(command, tool="PowerShell"))

    def test_links_are_followed_for_writes_but_not_for_their_removal(self) -> None:
        (self.root / "migrations" / "001.sql").write_text("select 1;\n", encoding="utf-8")
        (self.root / "docs").mkdir()
        try:
            os.symlink("migrations", self.root / "mig-dir", target_is_directory=True)
            os.symlink(os.path.join("migrations", "001.sql"), self.root / "sql-link")
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"links cannot be created: {error}")
        for command in ("cp src/app.py mig-dir/002.sql", "cp src/app.py mig-dir", "echo x > sql-link",
                        "echo x >> mig-dir/001.sql", "cd mig-dir && echo x > 002.sql", "rm mig-dir/001.sql",
                        "rm -rf mig-dir/", "mv mig-dir/001.sql old.sql", "truncate -s 0 sql-link"):
            with self.subTest(command=command):
                self.assertTrue(self.decide(command))
        for command in ("rm sql-link", "rm mig-dir", "rm -rf mig-dir", "unlink sql-link", "mv sql-link docs/",
                        "mv mig-dir other-dir", "cat sql-link", "cp sql-link docs/copy.sql"):
            with self.subTest(command=command):
                self.assertEqual({}, self.decide(command))

    def test_non_ascii_event_is_read_as_utf8_bytes(self) -> None:
        self.policy.write_text("sources:\n  protected: [данные/**]\n", encoding="utf-8")
        event = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(self.root),
                            "tool_input": {"command": "echo x >> данные/a.txt"}}, ensure_ascii=False)
        stdin = io.TextIOWrapper(io.BytesIO(event.encode("utf-8")), encoding="cp1252")
        output = io.StringIO()
        with patch("sys.stdin", stdin), contextlib.redirect_stdout(output), \
                patch.object(cli, "resolve_project_runtime", return_value=None):
            self.assertEqual(0, cli.main(["policy", "guard-shell"]))
        self.assertTrue(output.getvalue().isascii())
        self.assertIn("ask", output.getvalue())

    def test_unresolved_runtime_blocks_the_scoped_guard_but_not_the_shell_guard(self) -> None:
        with patch.object(cli, "resolve_project_runtime", side_effect=RuntimeError("offline")), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(1, cli.main(["policy", "guard-shell"]))
            self.assertEqual(2, cli.main(["claude-native", "guard"]))

    def test_the_hook_never_installs_a_runtime(self) -> None:
        (self.root / ".embraion" / "project.yaml").write_text(
            "framework:\n  repository: GORYNED/EmbrAIon\n  version: 9.9.9\n", encoding="utf-8")
        with patch.dict(os.environ, {"EMBRAION_HOME": "", "EMBRAION_CACHE_HOME": str(self.root / "cache")}), \
                patch("embraion.versioning.ensure_cached_runtime", side_effect=AssertionError("installed")):
            self.assertIsNone(resolve_project_runtime(["policy", "guard-shell"], "1.0.0", start=self.root))

    def test_absolute_path_and_subfolder_session(self) -> None:
        target = (self.root / "migrations" / "001.sql").as_posix()
        self.assertTrue(self.decide(f"echo x >> '{target}'"))
        self.assertTrue(self.decide("echo x >> 001.sql", cwd=self.root / "migrations"))

    def test_without_protected_paths_nothing_asks(self) -> None:
        self.policy.write_text("sources:\n  protected: []\n", encoding="utf-8")
        self.assertEqual({}, self.decide("echo x >> .claude/settings.json"))

    def test_failure_never_blocks_the_command(self) -> None:
        event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(self.root),
                 "tool_input": {"command": "echo secret-token >> migrations/001.sql"}}
        for policy, payload in (("sources: [", json.dumps(event)), ("sources: 3\n", json.dumps(event)),
                                ("sources:\n  protected: [migrations/**]\n", "not json")):
            with self.subTest(policy=policy, payload=payload[:10]):
                self.policy.write_text(policy, encoding="utf-8")
                output, error = io.StringIO(), io.StringIO()
                with patch("sys.stdin", io.StringIO(payload)), patch.object(cli, "resolve_project_runtime", return_value=None), \
                        contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
                    code = cli.main(["policy", "guard-shell"])
                self.assertEqual(1, code)
                self.assertEqual("", output.getvalue())
                self.assertNotIn("secret-token", error.getvalue())

    def test_hook_settings_are_added_once_and_retired(self) -> None:
        own = {"matcher": "Read", "hooks": [{"type": "command", "command": "own"}]}
        existing = json.dumps({"hooks": {"PreToolUse": [own]}})
        added, _ = merge_permission_settings(existing, ["Edit(/a)"], [])
        self.assertEqual([own, SHELL_GUARD_HOOK], added["hooks"]["PreToolUse"])
        again, changed = merge_permission_settings(json.dumps(added), ["Edit(/a)"], ["Edit(/a)"])
        self.assertFalse(changed)
        removed, _ = merge_permission_settings(json.dumps(added), [], ["Edit(/a)"])
        self.assertEqual({"hooks": {"PreToolUse": [own]}}, removed)
        self.assertEqual(added["hooks"]["PreToolUse"], again["hooks"]["PreToolUse"])


if __name__ == "__main__":
    unittest.main()
