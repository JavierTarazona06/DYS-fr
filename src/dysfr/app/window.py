"""The real window: pywebview over WebView2. V1 hardens it with what the P1 pilot measured."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import MutableMapping

from dysfr.app.build import build

# WebView2 is a whole Edge: left alone, it calls Microsoft a few seconds after opening. Without name
# resolution it cannot reach anything, whatever a future version of Edge decides to do.
OFFLINE = ("--disable-background-networking --disable-component-update --disable-domain-reliability --disable-sync "
           '--no-first-run --host-resolver-rules="MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"')
ARGUMENTS = "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"


def stay_offline(environment: MutableMapping[str, str] = os.environ) -> None:
    """Call it before the window exists. Keeps the arguments that were already there, such as a debugging port."""
    if OFFLINE not in environment.get(ARGUMENTS, ""):
        environment[ARGUMENTS] = f"{environment.get(ARGUMENTS, '')} {OFFLINE}".strip()


def ui_folder() -> Path:
    """`ui/` next to the packaged program, or in the repository."""
    bundled = getattr(sys, "_MEIPASS", None)
    return Path(bundled) / "ui" if bundled else Path(__file__).resolve().parents[3] / "ui"


def main() -> int:
    stay_offline()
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
