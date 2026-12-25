from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from embraion import cli
from embraion.protected_paths import SHELL_GUARD_HOOK, merge_permission_settings
from embraion.shell_guard import guard_shell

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
                        "Remove-Item .\\migrations -Recurse", "Copy-Item a.sql -Destination migrations\\b.sql"):
            with self.subTest(command=command):
                self.assertTrue(self.decide(command, tool="PowerShell"))
        self.assertEqual({}, self.decide("Get-Content migrations\\001.sql", tool="PowerShell"))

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
