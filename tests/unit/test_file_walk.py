from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from embraion.common import iter_text_files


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

    def test_skipped_folders_are_left_out(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for folder in ("docs", "build", "node_modules"):
                (root / folder).mkdir()
                (root / folder / f"{folder}.md").write_text("x", encoding="utf-8")

            self.assertEqual(["docs.md"], [path.name for path in iter_text_files(root)])


if __name__ == "__main__":
    unittest.main()
