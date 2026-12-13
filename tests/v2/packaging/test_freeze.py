"""The recipe. The slow test runs over dist/v2/DYS-fr if `build.py freeze` has been run."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
WINDOWS = ROOT / "packaging" / "v2" / "windows"
spec = importlib.util.spec_from_file_location("dysfr_build", WINDOWS / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


@pytest.mark.parametrize("text, expected", [("2.0.0.dev0", "2.0.0.0"), ("2.1", "2.1.0.0"), ("2.0.0rc1", "2.0.0.0")])
def test_windows_version(text, expected):
    assert build.numeric(text) == expected


def test_forbidden_content_is_found_by_module_and_by_file(tmp_path):
    for name in ("_internal/pyarrow/lib.pyd", "_internal/numpy-2.3.4.dist-info/METADATA", "_internal/java.exe", "engine/jre/bin/java.exe",
                 "_internal/webview/js/api.js", "ui/index.html"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
    assert build.forbidden_in(tmp_path, ["json", "streamlit", "webview"]) == [
        "_internal/java.exe", "_internal/numpy-2.3.4.dist-info", "_internal/pyarrow", "streamlit"]


def engine(folder, vendor="Oracle Corporation"):
    for name in ("jre/bin/java.exe", "lt/languagetool-server.jar"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("x")
    (folder / "manifest.json").write_text(json.dumps({
        "java": {"vendor": vendor, "version": "25", "distributable": vendor == "Eclipse Adoptium"},
        "files": [{"path": "lt/languagetool-server.jar", "bytes": 1}]}))
    return folder


def test_an_engine_that_is_not_whole_stops_the_build_at_once(tmp_path):
    whole = engine(tmp_path / "engine")
    assert build.engine_manifest(whole)["java"]["version"] == "25"
    (whole / "lt" / "languagetool-server.jar").write_text("cut short")
    for folder in (whole, tmp_path / "nothing"):
        with pytest.raises(SystemExit, match="not whole|no engine"):
            build.freeze(folder)


def test_a_java_that_may_not_be_distributed_only_goes_into_test_builds(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "BUNDLE", tmp_path)
    monkeypatch.setattr(build.subprocess, "run", lambda *a, **k: pytest.fail("it reached the compiler"))
    (tmp_path / "DYS-fr.exe").write_text("x")
    for java in ({"vendor": "Oracle Corporation", "distributable": False}, {}):
        (tmp_path / build.MANIFEST).write_text(json.dumps({"java": java}))
        with pytest.raises(SystemExit, match="may not be distributed"):
            build.installer()


def test_the_spec_leaves_out_everything_forbidden():
    text = (WINDOWS / "dysfr.spec").read_text(encoding="utf-8")
    assert '"dysfr.fakes"' in text                                      # a stand-in must never correct somebody's text
    for name in set(build.FORBIDDEN) - {"tornado", "PyInstaller"}:      # those two have no import path from dysfr
        assert f'"{name}"' in text, name


@pytest.mark.slow
@pytest.mark.skipif(not (build.BUNDLE / "DYS-fr.exe").is_file(), reason="run build.py freeze first")
def test_the_frozen_program_works():
    manifest = json.loads((build.BUNDLE / build.MANIFEST).read_text(encoding="utf-8"))
    assert not build.forbidden_in(build.BUNDLE, manifest["modules"])
    done = subprocess.run([sys.executable, "-X", "utf8", str(WINDOWS / "smoke_test_v2.py"), str(build.BUNDLE)],
                          capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]


def test_the_program_of_the_ai_travels_with_its_licence_and_nothing_else(tmp_path):
    source, target = tmp_path / "llama", tmp_path / "bundle" / "llama"
    assert build.add_llama(source, target, "") is False and not target.exists()     # optional
    source.mkdir()
    for name in ("llama-server.exe", "ggml.dll", "ggml-cpu-x64.dll", "llama-server-impl.dll", "LICENSE-LLVM-OpenMP",
                 "llama-cli.exe", "llama-bench.exe", "llama-bench-impl.dll", "ggml-rpc.dll"):
        (source / name).write_bytes(b"MZ")
    with pytest.raises(SystemExit, match="licence"):
        build.add_llama(source, target, build.llama_licences(source))       # the licence of a library is not enough
    assert build.add_llama(source, target, "MIT License\nCopyright (c) The ggml authors") is True
    assert sorted(p.name for p in target.iterdir()) == ["LICENSE-LLVM-OpenMP", "LICENSES.txt", "ggml-cpu-x64.dll", "ggml.dll",
                                                        "llama-server-impl.dll", "llama-server.exe"]
