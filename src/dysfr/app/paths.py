"""Where the application keeps what it writes. Never the text of the person."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def data_folder() -> Path:
    """%LOCALAPPDATA%\\DYS-fr in the packaged program. From source it is build/v2/data, so that developing
    never touches the real settings of whoever uses this computer. DYSFR_DATA overrides both."""
    if os.environ.get("DYSFR_DATA"):
        return Path(os.environ["DYSFR_DATA"])
    if getattr(sys, "frozen", False):
        mark = Path(sys.executable).with_name("data-folder.txt")        # only the test installer leaves it
        name = mark.read_text(encoding="utf-8").strip() if mark.is_file() else "DYS-fr"
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / name
    return Path(__file__).resolve().parents[3] / "build" / "v2" / "data"
