"""The real window: pywebview over WebView2. V1 hardens it with what the P1 pilot measured."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from dysfr.app.build import build


def ui_folder() -> Path:
    """`ui/` next to the packaged program, or in the repository."""
    bundled = getattr(sys, "_MEIPASS", None)
    return Path(bundled) / "ui" if bundled else Path(__file__).resolve().parents[3] / "ui"


def main() -> int:
    import webview                      # only here: headless mode and the tests do not need it

    window = None

    def emit(event: dict) -> None:
        # ASCII JSON is also a safe JavaScript literal, whatever the text holds.
        window.run_js(f"window.__dysfr_dispatch?.({json.dumps(event)})")

    api, service = build(emit)
    window = webview.create_window("DYS-fr", str(ui_folder() / "index.html"), js_api=api, width=1100,
                                   height=760, min_size=(480, 480), text_select=True, zoomable=True,
                                   background_color="#FBF5E6")
    window.events.loaded += service.start
    window.events.closing += service.close
    webview.start(http_server=True, debug=bool(os.environ.get("DYSFR_DEBUG")))
    return 0
