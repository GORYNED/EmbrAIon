from __future__ import annotations

from pathlib import Path

from setuptools import setup

ROOT = Path(__file__).resolve().parent
DESTINATION = Path("share") / "embraion"

ROOT_FILES = (
    "framework.yaml",
    "AGENTS.md",
    "README.md",
    "README.ru.md",
    "CHANGELOG.md",
    "LICENSE",
    "TRADEMARKS.md",
    "TRADEMARKS.ru.md",
)

RESOURCE_DIRECTORIES = (
    "core",
    "extensions",
    "adapters",
    "schemas",
    "templates",
    "docs",
    "localization",
    "evals",
    "examples",
    "brand",
)

SKIP_NAMES = {".DS_Store"}
# Checks this repository only; the hashes of private names do not belong in a published package.
REPOSITORY_ONLY_TOOLS = {"check_privacy.py", "privacy-terms.sha256"}
# Raw evaluation reports are evidence for this repository and most of its size; no command reads them after installation.
REPOSITORY_ONLY_DIRECTORIES = {"evals/reports"}
SKIP_PARTS = {".git", ".venv", "__pycache__", "node_modules", "dist", "build"}


def _eligible(path: Path) -> bool:
    relative = path.relative_to(ROOT)
    return (
        path.is_file()
        and path.name not in SKIP_NAMES
        and not any(part in SKIP_PARTS for part in relative.parts)
        and not any(relative.is_relative_to(name) for name in REPOSITORY_ONLY_DIRECTORIES)
    )


def _collect_framework_files() -> list[tuple[str, list[str]]]:
    groups: dict[str, list[str]] = {}

    def add(path: Path) -> None:
        relative = path.relative_to(ROOT)
        destination = DESTINATION / relative.parent
        groups.setdefault(destination.as_posix(), []).append(relative.as_posix())

    for name in ROOT_FILES:
        path = ROOT / name
        if path.is_file():
            add(path)

    for name in RESOURCE_DIRECTORIES:
        directory = ROOT / name
        if directory.is_dir():
            for path in directory.rglob("*"):
                if _eligible(path):
                    add(path)

    tools = ROOT / "tools"
    if tools.is_dir():
        for path in tools.rglob("*"):
            if not _eligible(path):
                continue
            relative = path.relative_to(tools)
            if relative.parts[0] == "cli" or relative.as_posix() in REPOSITORY_ONLY_TOOLS:
                continue
            add(path)

    return [
        (destination, sorted(paths))
        for destination, paths in sorted(groups.items())
    ]


setup(data_files=_collect_framework_files())
