from __future__ import annotations

import json
import os
import subprocess
import sys
import sysconfig
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import yaml

from .environment import child_environment

TEXT_SUFFIXES = {".md", ".yaml", ".yml", ".json", ".toml", ".txt", ".py", ".ps1", ".sh"}
SKIP_PARTS = {".git", ".venv", "node_modules", "dist", "build", "__pycache__", "Library"}


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def run(cmd: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        env=child_environment(),
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=check,
    )


def framework_root(start: Path | None = None) -> Path:
    env = os.getenv("EMBRAION_HOME")
    if env:
        candidate = Path(env).expanduser().resolve()
        if (candidate / "framework.yaml").is_file():
            return candidate

    current = (start or Path.cwd()).resolve()
    for candidate in [current, *current.parents]:
        if (candidate / "framework.yaml").is_file() and (candidate / "core" / "catalog.yaml").is_file():
            return candidate

    source_candidate = Path(__file__).resolve().parents[3]
    if (
        (source_candidate / "framework.yaml").is_file()
        and (source_candidate / "core" / "catalog.yaml").is_file()
    ):
        return source_candidate

    packaged_candidates = [
        Path(sysconfig.get_path("data")) / "share" / "embraion",
        Path(sys.prefix) / "share" / "embraion",
    ]
    for candidate in packaged_candidates:
        if (
            (candidate / "framework.yaml").is_file()
            and (candidate / "core" / "catalog.yaml").is_file()
        ):
            return candidate.resolve()

    raise RuntimeError(
        "Could not locate the EmbrAIon framework data. Reinstall EmbrAIon or set EMBRAION_HOME."
    )


def find_project_root(start: Path | None = None) -> Path | None:
    current = (start or Path.cwd()).resolve()

    try:
        # Git's location variables override -C and could redirect project
        # discovery to an unrelated repository before any policy is loaded.
        environment = child_environment()
        for name in (
            "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
            "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
            "GIT_NAMESPACE", "GIT_PREFIX",
        ):
            environment.pop(name, None)
        result = subprocess.run(
            ["git", "-C", str(current), "rev-parse", "--show-toplevel"],
            env=environment, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, check=True,
        )
        return Path(result.stdout.strip()).resolve()
    except Exception:
        pass

    for candidate in (current, *current.parents):
        if (candidate / ".embraion" / "project.yaml").is_file():
            return candidate

    return None


def project_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    return find_project_root(current) or current


def read_yaml(path: Path) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.MarkedYAMLError as error:
        if error.problem_mark is not None:
            error.problem_mark.name = str(path)
        raise
    except yaml.reader.ReaderError as error:
        error.name = str(path)
        raise


def yaml_error_text(error: yaml.YAMLError) -> str:
    """Name the file, place and problem of a YAML error without quoting the file content."""
    mark = getattr(error, "problem_mark", None)
    if mark is not None:
        place = f"{mark.name}, line {mark.line + 1}, column {mark.column + 1}: "
    else:
        name = getattr(error, "name", None)
        place = f"{name}: " if name else ""
    problem = getattr(error, "problem", None) or getattr(error, "reason", None) or "the file cannot be read"
    return f"{place}not valid YAML: {problem}"


def atomic_write_bytes(path: Path, content: bytes, *, mode: int | None = None) -> None:
    """Replace a directory entry without following final links or shared inodes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if mode is None and path.exists() and not path.is_symlink():
        mode = stat.S_IMODE(path.stat().st_mode)
    descriptor, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
        if mode is not None:
            temporary.chmod(mode)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_yaml(path: Path, data: Any) -> None:
    atomic_write_bytes(path, yaml.safe_dump(data, sort_keys=False, allow_unicode=True).encode("utf-8"))


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    atomic_write_bytes(path, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def framework_version(root: Path) -> str:
    data = read_yaml(root / "framework.yaml") or {}
    version = data.get("version")
    if not version:
        raise RuntimeError(f"Missing version in {root / 'framework.yaml'}")
    return str(version)


def iter_files(root: Path, skip: set[str]) -> Iterable[Path]:
    """List the files under root without entering the folders named in skip.

    A folder that disappears during the walk is passed over: pathlib's rglob
    raises FileNotFoundError for it on Python 3.11.
    """

    def unreadable(error: OSError) -> None:
        if not isinstance(error, (FileNotFoundError, NotADirectoryError, PermissionError)):
            raise error

    for directory, dirs, files in os.walk(root, onerror=unreadable):
        dirs[:] = [name for name in dirs if name not in skip]
        for name in files:
            yield Path(directory) / name


def iter_text_files(root: Path) -> Iterable[Path]:
    for path in iter_files(root, SKIP_PARTS):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if any(part in SKIP_PARTS for part in relative.parts):
            continue
        if relative.parts[:2] == (".embraion", "state"):
            continue
        if path.suffix.lower() in TEXT_SUFFIXES or path.name in {".gitignore", ".editorconfig"}:
            yield path


def state_root(project: Path) -> Path:
    path = project / ".embraion" / "state"
    path.mkdir(parents=True, exist_ok=True)
    return path
