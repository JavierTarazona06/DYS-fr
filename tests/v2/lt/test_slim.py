"""The recipe that makes LanguageTool French-only (packaging/v2/engine)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ENGINE = Path(__file__).resolve().parents[3] / "packaging" / "v2" / "engine"


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ENGINE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build_engine, verify_engine = _script("build_engine"), _script("verify_engine")


@pytest.mark.parametrize("path, kept", [
    ("languagetool-server.jar", True), ("languagetool.jar", False), ("README.md", True),
    ("third-party-licenses/LGPL-2.1.txt", True), ("META-INF/org/languagetool/language-module.properties", True),
    ("libs/french-pos-dict.jar", True), ("libs/english-pos-dict.jar", True), ("libs/dutch-pos-dict.jar", False),
    ("libs/languagetool-gui-commons.jar", True), ("libs/some-new-library.jar", True), ("libs/junit.jar", False),
    ("org/languagetool/rules/fr/grammar.xml", True), ("org/languagetool/resource/en/multiwords.txt", True),
    ("org/languagetool/resource/de/hunspell/de_DE.dict", False), ("org/languagetool/rules/de/grammar.xml", False),
    ("org/languagetool/resource/de/common_words.txt", True), ("org/languagetool/rules/de/GermanSpellerRule.class", True),
    ("org/languagetool/language/German.class", True), ("org/languagetool/MessagesBundle_fr.properties", True),
])
def test_what_is_kept(path, kept):
    assert build_engine.keep(Path(path)) is kept


def test_the_release_check_uses_every_name_of_the_calendar():
    """Day and month names come from Java's own tables: another Java could change them."""
    texts = verify_engine.dates(2027)
    assert len(texts) == 12 and all(day in text for text in texts for day in verify_engine.DAYS)
    assert all(name in text and short in text for text, (name, short) in zip(texts, verify_engine.MONTHS))
    assert texts[11].startswith("La réunion aura lieu le mardi 28 décembre 2027.")       # the right one goes first
    assert set(texts) <= set(verify_engine.corpus())


def _fake_sources(tmp_path: Path, vendor: str) -> tuple[Path, Path]:
    lt, jdk = tmp_path / "source", tmp_path / "jdk"
    for name in ("languagetool-server.jar", "libs/french-pos-dict.jar", "libs/hanlp.jar"):
        (lt / name).parent.mkdir(parents=True, exist_ok=True)
        (lt / name).write_bytes(b"x")
    jdk.mkdir()
    (jdk / "release").write_text(f'IMPLEMENTOR="{vendor}"\nJAVA_VERSION="21.0.5"\n', encoding="utf-8")
    return lt, jdk


def _build(*args: object) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ENGINE / "build_engine.py"), *map(str, args)], capture_output=True, text=True)


def test_a_release_refuses_a_jdk_that_cannot_be_distributed(tmp_path):
    lt, jdk = _fake_sources(tmp_path, "Oracle Corporation")
    done = _build("--lt", lt, "--jdk", jdk, "--out", tmp_path / "out", "--release")
    assert done.returncode == 1 and "may NOT be distributed" in done.stdout and not (tmp_path / "out").exists()


def test_never_deletes_a_folder_that_is_not_an_engine(tmp_path):
    lt, jdk = _fake_sources(tmp_path, "Eclipse Adoptium")
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "thesis.txt").write_text("mine", encoding="utf-8")
    for out in (tmp_path / "out", lt / "engine", tmp_path):
        assert _build("--lt", lt, "--jdk", jdk, "--out", out).returncode != 0
    assert (tmp_path / "out" / "thesis.txt").read_text(encoding="utf-8") == "mine" and (lt / "libs/hanlp.jar").exists()


@pytest.mark.slow
def test_real_build_is_small_and_answers(tmp_path):
    from dysfr.engines.lt.server import LTServer, default_paths
    java, lt = default_paths()
    jdk = java.parent.parent
    if not (jdk / "bin" / "jlink.exe").is_file() or not lt.is_dir():
        pytest.skip("no JDK with jlink or no LanguageTool")
    done = _build("--lt", lt, "--jdk", jdk, "--out", tmp_path / "engine")
    assert done.returncode == 0, done.stdout + done.stderr
    manifest = json.loads((tmp_path / "engine" / "manifest.json").read_text(encoding="utf-8"))
    assert sum(manifest["bytes"].values()) <= build_engine.MAX_BYTES
    assert manifest["java"]["distributable"] is (manifest["java"]["vendor"] == "Eclipse Adoptium")
    server = LTServer(tmp_path / "engine/jre/bin/java.exe", tmp_path / "engine/lt")
    try:
        server.start()
        assert {m["rule"]["id"] for m in server.check("Le lundi 28 décembre 2027, les enfant joue au ballon.")}
    finally:
        server.close()
