"""The documents name files, folders and variables that exist. The archive of 0.1 is history and is left out."""
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).resolve().parents[3]
TRACKED = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, encoding="utf-8").stdout.splitlines()
DOCUMENTS = [name for name in TRACKED if name.endswith(".md") and not name.startswith("docs/archive/") and (ROOT / name).is_file()]
SOURCES = ("src/", "ui/", "bench/", "tests/v2/", "packaging/v2/", "tools/", "scripts/")
#: Read by the tools with which several agents built version 2, and by nothing else.
OF_THE_BOARD = {"DYSFR_LEASE", "DYSFR_AWAKE"}


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def headings(text):
    """The names that GitHub gives to the headings, for the links that end in #something."""
    titles = re.findall(r"^#+ (.+)$", text, re.M)
    return {re.sub(r"[^\w\- ]", "", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title).lower()).replace(" ", "-") for title in titles}


@pytest.mark.skipif(not DOCUMENTS, reason="not a Git checkout")
def test_every_link_leads_somewhere():
    lost = []
    for name in DOCUMENTS:
        for target in re.findall(r"\]\(([^)\s]+)\)", read(name)):
            if re.match(r"[a-z]+:", target):
                continue
            path, _, heading = unquote(target).partition("#")
            file = (ROOT / name).parent / path if path else ROOT / name
            if not file.exists() or heading and heading not in headings(file.read_text(encoding="utf-8")):
                lost.append(f"{name}: {target}")
    assert not lost


@pytest.mark.skipif(not DOCUMENTS, reason="not a Git checkout")
def test_every_path_in_the_code_layout_exists():
    """`ui/minou.js` and the like, from the root or from src/dysfr/. Names made by a build are not in Git."""
    lost = []
    for name in DOCUMENTS:
        for path in re.findall(r"`((?:[\w.-]+/)+[\w.-]*)`", read(name)):
            if path.startswith(SOURCES + ("docs/", "contracts/", "core/", "app/", "engines/", "platform/")) and not any(
                    (base / path).exists() for base in (ROOT, ROOT / "src/dysfr", (ROOT / name).parent)):
                lost.append(f"{name}: {path}")
    assert not lost


@pytest.mark.skipif(not DOCUMENTS, reason="not a Git checkout")
def test_every_variable_of_the_code_is_documented():
    code = "\n".join(read(name) for name in TRACKED if name.startswith(SOURCES) and name.endswith((".py", ".mjs", ".js", ".iss", ".spec")))
    assert set(re.findall(r"\bDYSFR_[A-Z_]+\b", code)) - OF_THE_BOARD <= set(re.findall(r"\bDYSFR_[A-Z_]+\b", read("docs/development.md")))
