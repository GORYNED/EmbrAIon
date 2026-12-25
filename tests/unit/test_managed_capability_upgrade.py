from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from embraion import __version__
from embraion.project import normalize_project_config, update_project


OLD_PIN = "0.19.2"


class ManagedCapabilityUpgradeTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name)
        self.config = self.project / ".embraion"
        self.config.mkdir()
        self.manifest = self.config / "project.yaml"
        self.inventory = self.config / "external-capabilities.yaml"
        self._write(self.manifest, {
            "framework": {"repository": "GORYNED/EmbrAIon", "version": OLD_PIN},
            "project": {"name": "Consumer"}, "capabilities": {},
        })
        self.host_managed = {
            "id": "spec-kit", "kind": "host-managed", "source": "host:spec-kit",
            "version": "1.2.3", "license": "MIT", "hosts": ["codex"],
            "host-requirements": {"codex": ["plugins"]}, "env-vars": ["SPEC_KIT_TOKEN"],
            "access": "external-execution", "data-class": "PRIVATE",
        }
        self.digest_managed = {
            "id": "other-plugin", "kind": "host-managed", "source": "host:other-plugin",
            "digest": "sha256:" + "a" * 64, "license": "MIT", "hosts": ["copilot"],
            "env-vars": [], "access": "read-only", "data-class": "PUBLIC",
        }

    @staticmethod
    def _write(path: Path, value: object) -> None:
        path.write_text(yaml.safe_dump(value, sort_keys=False), encoding="utf-8")

    def _inventory(self, *entries: dict) -> None:
        self._write(self.inventory, {"schema-version": 1, "capabilities": list(entries)})

    @staticmethod
    def _artifact() -> dict[str, object]:
        return {"schema": 1, "source": "github-release", "release": f"v{__version__}",
                "asset": f"embraion-{__version__}-py3-none-any.whl",
                "digest": "sha256:" + "b" * 64}

    def test_invalid_inventory_rejects_update_before_any_config_writes(self) -> None:
        self._inventory({**self.host_managed, "kind": "unsupported"}, self.digest_managed)
        before = (self.manifest.read_bytes(), self.inventory.read_bytes())
        with patch("embraion.project.resolve_release_artifact", return_value=self._artifact()):
            with self.assertRaisesRegex(RuntimeError, "Invalid external capability inventory"):
                update_project(self.project)
        self.assertEqual(before, (self.manifest.read_bytes(), self.inventory.read_bytes()))
        self.assertFalse((self.config / "routing.yaml").exists())

    def test_invalid_inventory_is_rejected_without_echoing_secret(self) -> None:
        self._inventory({**self.host_managed, "token": "sensitive-value"})
        with self.assertRaises(RuntimeError) as failure:
            normalize_project_config(self.project, version=__version__)
        self.assertNotIn("sensitive-value", str(failure.exception))
        self.assertEqual(OLD_PIN, yaml.safe_load(self.manifest.read_text(encoding="utf-8"))["framework"]["version"])

    def test_host_managed_metadata_survives_update_without_bundle(self) -> None:
        self._inventory(self.host_managed, self.digest_managed)
        normalize_project_config(self.project, version=__version__)
        upgraded = yaml.safe_load(self.inventory.read_text(encoding="utf-8"))
        self.assertEqual([self.host_managed, self.digest_managed], upgraded["capabilities"])

    def test_absent_inventory_is_not_created(self) -> None:
        normalize_project_config(self.project, version=__version__)
        self.assertFalse(self.inventory.exists())


if __name__ == "__main__":
    unittest.main()
