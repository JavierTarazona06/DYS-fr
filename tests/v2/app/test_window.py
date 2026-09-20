"""The real window. Slow: it needs a desktop and a Python with pywebview."""
import json
import os
import subprocess
from pathlib import Path

import pytest

PYTHON = Path(os.environ.get("DYSFR_WEBVIEW_PYTHON", "Z:/Proyectos/Data/DYS-fr-pilots/P1/.venv/Scripts/python.exe"))


@pytest.mark.slow
@pytest.mark.skipif(not PYTHON.is_file(), reason="no Python with pywebview")
def test_the_real_window_corrects_undoes_and_closes():
    done = subprocess.run([str(PYTHON), "-X", "utf8", str(Path(__file__).with_name("window_tour.py"))],
                          capture_output=True, text=True, encoding="utf-8", timeout=90)
    seen = json.loads(done.stdout.strip().splitlines()[-1])
    assert seen.get("after_undo") == "👋 Je sui content. Il fait beau.", (seen, done.stderr[-2000:])
