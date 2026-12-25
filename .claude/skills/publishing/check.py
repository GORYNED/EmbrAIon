"""Fetches what goryned.com currently accepts and says what publishing/ of a project still lacks.

    python <this file> [project folder]

The contract comes from the address below (GORYNED_PUBLISHING_URL replaces it) into a temporary folder; only data is
downloaded, nothing of it is run. In the site repository the local files are used. MISSING lines make the folder
unusable (exit code 1); CONSIDER lines are recommended parts that are not there; exit code 2 means nothing was checked.
It checks that things are present; the site's validator checks the rest.
"""

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

URL = "https://goryned.com/publishing/"
SITE = Path(__file__).resolve().parents[3]
SAFE_NAME = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*(/[A-Za-z0-9_-][A-Za-z0-9_.-]*)*")


def download(url):
    """The bytes at `url`, refused when they are too many to be a part of the contract."""
    with urlopen(Request(url, headers={"User-Agent": "publishing-check"}), timeout=30) as response:
        data = response.read(1_000_001)
    if len(data) > 1_000_000:
        raise ValueError(f"{url} is too large")
    return data


def fetch_contract(base):
    """Saves every file the site's index names into a new temporary folder and returns that folder."""
    base = base.rstrip("/") + "/"
    folder = Path(tempfile.mkdtemp(prefix="goryned-publishing-"))
    for name in json.loads(download(base + "index.json"))["files"]:
        if not SAFE_NAME.fullmatch(name):
            raise ValueError(f"unexpected file name in the index: {name}")
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(download(base + name))
    return folder


def contract():
    """The schema, the recommended parts and a line that says where the rules are."""
    local = SITE / "config/publishing"
    if not os.environ.get("GORYNED_PUBLISHING_URL") and (local / "project.schema.json").is_file():
        where = "rules: docs/publishing/project-publishing.md, template: config/publishing/template/"
    else:
        local = fetch_contract(os.environ.get("GORYNED_PUBLISHING_URL") or URL)
        where = f"rules: {local / 'rules.md'}; schema, page rules and template beside it"
    read = lambda name: json.loads((local / name).read_text(encoding="utf-8"))
    return read("project.schema.json"), read("recommended.json"), where


def lookup(data, dotted):
    """The value at a dotted path, or None."""
    for key in dotted.split("."):
        data = data.get(key) if isinstance(data, dict) else None
    return data


def required_fields(schema, data, prefix=""):
    """Required by the schema and absent, including inside the objects that are there."""
    for key in schema.get("required", []):
        if key not in data:
            yield prefix + key
    for key, child in schema.get("properties", {}).items():
        value = data.get(key)
        if isinstance(value, dict):
            yield from required_fields(child, value, f"{prefix}{key}.")
        elif isinstance(value, list):
            for index, entry in enumerate(value):
                if isinstance(entry, dict):
                    yield from required_fields(child.get("items", {}), entry, f"{prefix}{key}[{index}].")


def named_files(project):
    """Every (field, path) project.json names."""
    for key in ("descriptions", "legal.privacyPolicy", "page"):
        for name, path in (lookup(project, key) or {}).items():
            yield f"{key}.{name}", path
    for name, image in (project.get("images") or {}).items():
        for index, entry in enumerate(image if isinstance(image, list) else [image]):
            label = f"images.{name}[{index}]" if isinstance(image, list) else f"images.{name}"
            yield label, entry.get("path")


def check(root, schema, recommended):
    """The MISSING and CONSIDER lines for the publishing/ folder of the project at `root`."""
    folder = root / "publishing"
    manifest = folder / "project.json"
    if not manifest.is_file():
        return ["publishing/project.json"], []
    text = manifest.read_text(encoding="utf-8")
    try:
        project = json.loads(text)
    except ValueError as error:
        return [f"publishing/project.json is not valid JSON: {error}"], []

    missing, consider = list(required_fields(schema, project)), []
    if re.search(r"TODO|REPLACE_ME", text):
        missing.append("project.json still has TODO or REPLACE_ME")

    for field, path in named_files(project):
        file = folder / str(path)
        if not path or not file.is_file() or not file.stat().st_size:
            missing.append(f"{field}: no file at publishing/{path}")
        elif field.startswith("legal."):
            policy = file.read_text(encoding="utf-8-sig")
            if re.search(r"\{\{|\[\[", policy) or re.search(r"(?im)^status:\s*['\"]?DRAFT", policy):
                missing.append(f"{field}: publishing/{path} is a draft or has placeholders")

    if (folder / "page.html").is_file() and "page" not in project:
        missing.append("page: publishing/page.html is not declared, so the site ignores it")

    for field, why in recommended.items():
        if not lookup(project, field):
            consider.append(f"{field}: {why}")
    policy = lookup(project, "legal.privacyPolicy")
    if policy and "ru" not in policy:
        consider.append("legal.privacyPolicy.ru: the Russian page shows the English text")
    if not policy and list(folder.glob("legal/*.md")):
        consider.append("publishing/legal/ has policy files that project.json does not name")
    return missing, consider


def main():
    """Prints what is missing and what to consider; returns the exit code."""
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    try:
        schema, recommended, where = contract()
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"UNREACHABLE the contract could not be read: {error}. Nothing was checked.")
        return 2
    print(where)
    try:
        missing, consider = check(root, schema, recommended)
    except (AttributeError, TypeError, ValueError) as error:
        missing, consider = [f"a part of publishing/ has the wrong shape, compare it with the schema: {error}"], []
    for line in missing:
        print(f"MISSING {line}")
    for line in consider:
        print(f"CONSIDER {line}")
    print(f"{len(missing)} missing, {len(consider)} to consider")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
