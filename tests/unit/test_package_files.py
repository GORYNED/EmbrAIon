"""What `setup.py` puts into the published package."""

import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

REPOSITORY = Path(__file__).resolve().parents[2]


class PackageFilesTests(unittest.TestCase):
    def test_repository_only_privacy_check_is_not_published(self):
        setuptools = MagicMock()  # a test environment does not always have it
        with patch.dict(sys.modules, {"setuptools": setuptools}):
            runpy.run_path(str(REPOSITORY / "setup.py"))
        files = {name for _, names in setuptools.setup.call_args.kwargs["data_files"] for name in names}
        self.assertIn("tools/source.py", files)
        self.assertNotIn("tools/check_privacy.py", files)
        self.assertNotIn("tools/privacy-terms.sha256", files)


if __name__ == "__main__":
    unittest.main()
