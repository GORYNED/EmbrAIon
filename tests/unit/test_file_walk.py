from __future__ import annotations

import errno
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from embraion.common import framework_root, iter_text_files
from embraion.validation import collect_issues


class TextFileWalkTests(unittest.TestCase):
    def test_folder_removed_during_the_walk_is_passed_over(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "kept.md").write_text("x", encoding="utf-8")
            (root / "removed").mkdir()
            real = os.scandir

            def scandir(path="."):
                # Another process removes its temporary folder between the listing and the visit.
                if os.path.basename(os.fspath(path)) == "removed" and os.path.isdir(path):
                    os.rmdir(path)
                return real(path)

            with patch("os.scandir", scandir):
                names = [path.name for path in iter_text_files(root)]

            self.assertEqual(["kept.md"], names)

    def test_other_read_errors_still_surface(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with patch("os.scandir", side_effect=OSError(errno.EIO, "disk error")):
                with self.assertRaises(OSError):
                    list(iter_text_files(Path(temporary)))

    def test_file_removed_after_it_was_listed_is_not_an_issue(self) -> None:
        root = framework_root()
        missing = [root / "removed.md", root / "removed.json", root / "docs" / "removed.yaml"]

        with patch("embraion.validation.iter_text_files", lambda _root: iter(missing)):
            issues = collect_issues(root)

        self.assertEqual([], [item for item in issues if "removed." in item["path"]])

    def test_skipped_folders_are_left_out(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for folder in ("docs", "build", "node_modules"):
                (root / folder).mkdir()
                (root / folder / f"{folder}.md").write_text("x", encoding="utf-8")

            self.assertEqual(["docs.md"], [path.name for path in iter_text_files(root)])


if __name__ == "__main__":
    unittest.main()
