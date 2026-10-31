"""The recipe. The slow test runs over dist/v2/DYS-fr if `build.py freeze` has been run."""
import importlib.util
import json
import os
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
    for name in ("_internal/pyarrow/lib.pyd", "_internal/numpy-2.3.4.dist-info/METADATA", "engine/jre/bin/java.exe",
                 "_internal/webview/js/api.js", "ui/index.html"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
    assert build.forbidden_in(tmp_path, ["json", "streamlit", "webview"]) == [
        "_internal/numpy-2.3.4.dist-info", "_internal/pyarrow", "engine/jre/bin/java.exe", "streamlit"]


def test_the_spec_leaves_out_everything_forbidden():
    text = (WINDOWS / "dysfr.spec").read_text(encoding="utf-8")
    for name in set(build.FORBIDDEN) - {"tornado", "PyInstaller"}:      # those two have no import path from dysfr
        assert f'"{name}"' in text, name


@pytest.mark.slow
@pytest.mark.skipif(not (build.BUNDLE / "DYS-fr.exe").is_file(), reason="run build.py freeze first")
def test_the_frozen_program_works():
    manifest = json.loads((build.BUNDLE / build.MANIFEST).read_text(encoding="utf-8"))
    assert not build.forbidden_in(build.BUNDLE, manifest["modules"])
    done = subprocess.run([sys.executable, "-X", "utf8", str(WINDOWS / "smoke_test_v2.py"), str(build.BUNDLE)],
                          capture_output=True, text=True, encoding="utf-8", timeout=120, env={**os.environ, "DYSFR_FAKE": "1"})
    assert done.returncode == 0, done.stderr[-2000:]
