"""The real window: pywebview over WebView2. The reasons and the measurements are in docs/adr/ADR-001-P1.md."""
from __future__ import annotations

import json
import logging
import os
import shutil
import socket
import sys
import threading
from pathlib import Path
from typing import Any, Mapping, MutableMapping
from urllib.parse import quote
from wsgiref.simple_server import WSGIServer

from dysfr.app.build import build
from dysfr.app.paths import data_folder
from dysfr.platform.instance import SingleInstance, bring_to_front

log = logging.getLogger(__name__)
TITLE = "DYS-fr"
SIZE = (1100, 760)
# --page of each theme in ui/styles/themes.css: what shows until the page is painted.
BACKGROUNDS = {"creme": "#FFF4D9", "clair": "#E8F7FF", "sombre": "#211345", "contraste": "#000000"}
# WebView2 is a whole Edge: left alone, it calls Microsoft a few seconds after opening. Without name resolution
# its network cannot reach anything. Its sign-in (oneauth.dll) uses the network of Windows instead, so it must not
# load at all: that takes the two OneAuth names together. They are not documented: smoke_test_v2.py says if a new
# Edge stops obeying them.
# This list replaces the one of pywebview, which only holds ElasticOverscroll.
OFFLINE = ("--disable-features=ElasticOverscroll,msOneAuthWAM,msForceOneAuthWAM --disable-background-networking "
           "--disable-component-update --disable-domain-reliability --disable-sync "
           '--no-first-run --host-resolver-rules="MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"')
ARGUMENTS = "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"
# Right click: only what serves to write. "Reload" would lose the text.
MENU = frozenset({"undo", "redo", "cut", "copy", "paste", "pasteAndMatchStyle", "selectAll"})
# Edge refuses to open pages on these, and pywebview picks a port at random without looking.
FORBIDDEN_PORTS = frozenset({1719, 1720, 1723, 2049, 3659, 4045, 4190, 5060, 5061, 6000, 6566, *range(6665, 6670), 6679, 6697, 10080})
NO_WEBVIEW2 = ("Il manque un composant de Windows : « WebView2 ».\n\n"
               "Installe « Microsoft Edge WebView2 Runtime », puis ouvre DYS-fr de nouveau.")


def stay_offline(environment: MutableMapping[str, str] = os.environ) -> None:
    """Call it before the window exists. Keeps the arguments that were already there, such as a debugging port."""
    if OFFLINE not in environment.get(ARGUMENTS, ""):
        environment[ARGUMENTS] = f"{environment.get(ARGUMENTS, '')} {OFFLINE}".strip()


def ui_folder() -> Path:
    """`ui/` next to the packaged program, or in the repository."""
    bundled = getattr(sys, "_MEIPASS", None)
    return Path(bundled) / "ui" if bundled else Path(__file__).resolve().parents[3] / "ui"


def page_url(settings: Mapping[str, Any]) -> str:
    """The page with the settings in it: the right theme and the right Minou are there from the first paint."""
    return f"{ui_folder() / 'index.html'}?settings={quote(json.dumps(settings))}"


def page_port() -> int:
    """A free port for the local server of the page."""
    while True:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        if port not in FORBIDDEN_PORTS:
            return port


def fit(size: tuple[int, int], screen: tuple[int, int]) -> tuple[int, int]:
    """Small laptops with 125 % or 150 % scaling are narrower than our favourite size."""
    return min(size[0], max(480, screen[0] - 40)), min(size[1], max(480, screen[1] - 90))


def only_editing(_sender: Any, args: Any) -> None:
    """Handler of ContextMenuRequested."""
    items = args.MenuItems
    for index in reversed(range(items.Count)):
        if items[index].Name not in MENU:
            items.RemoveAt(index)
    if not items.Count:
        args.Handled = True


class Host:
    """The window as the other threads see it: they may call it before it exists and after it is gone."""

    def __init__(self) -> None:
        self.window: Any = None
        self._handle, self._wanted, self._open, self._lock = 0, False, True, threading.Lock()
        self._page = threading.Event()      # it is there, or never will be

    def emit(self, event: dict) -> None:
        """The engine starts before the page: what it says meanwhile waits here."""
        self._page.wait()
        if not self._open:
            return
        try:                            # ASCII JSON is also a safe JavaScript literal, whatever the text holds
            self.window.run_js(f"window.__dysfr_dispatch?.({json.dumps(event)})")
        except Exception:
            if self._open:              # never the event in the log: it holds the text
                log.exception("a %s event did not reach the window", event.get("type"))

    def focus(self) -> None:
        """Somebody opened DYS-fr again."""
        with self._lock:
            handle, self._wanted = self._handle, not self._handle
        if handle:
            bring_to_front(handle)

    def shown(self) -> None:
        with self._lock:
            self._handle = self.window.native.Handle.ToInt32()
            wanted = self._wanted
        if wanted:
            bring_to_front(self._handle)

    def loaded(self) -> None:
        self._page.set()

    def closing(self) -> None:
        self._open = False
        self._page.set()


def _load_dotnet() -> None:
    try:
        import clr
        for name in ("System.Windows.Forms", "System.Collections", "System.Threading", "System.Reflection"):
            clr.AddReference(name)
    except Exception:                   # pywebview tries again on its own, with another .NET
        log.warning("the early load of .NET failed", exc_info=True)


def _import_webview() -> Any:
    """.NET loads while Python imports the rest: 1.9 s instead of 2.8 s. The join matters, because pythonnet
    replaces the `clr` module while it loads, and pywebview must not see it halfway."""
    early = threading.Thread(target=_load_dotnet, name="dotnet")
    early.start()
    import webview
    early.join()
    from webview.platforms import edgechromium, winforms

    if winforms.renderer != "edgechromium":     # pywebview would open Internet Explorer, which cannot run ui/
        return None
    ready = edgechromium.EdgeChrome.on_webview_ready

    def on_webview_ready(self: Any, sender: Any, args: Any) -> None:
        ready(self, sender, args)
        if args.IsSuccess:
            sender.CoreWebView2.Settings.AreDefaultContextMenusEnabled = True
            sender.CoreWebView2.ContextMenuRequested += only_editing

    # pywebview has no setting for these two. The second one deletes the folder of WebView2 on closing and
    # waits up to 3 s for it; ours stays in the data folder, and InPrivate keeps the text out of it.
    edgechromium.EdgeChrome.on_webview_ready = on_webview_ready
    edgechromium.EdgeChrome.clear_user_data = lambda self: None
    # Its local server keeps 5 connections waiting and Windows refuses the rest: half a second lost each time,
    # and a page without one of its files if Python is busy for long.
    WSGIServer.request_queue_size = 128
    return webview


def open_window() -> int:
    """Returns once the window is closed and the engines are stopped."""
    instance = SingleInstance()
    if not instance.first:
        instance.ask_first_to_focus()
        return 0
    host = Host()
    instance.on_focus_request(host.focus)
    stay_offline()
    storage = data_folder() / "webview"
    shutil.rmtree(storage / "EBWebView" / "BrowserMetrics", ignore_errors=True)     # 4 MB more on each start
    webview = _import_webview()
    if webview is None:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, NO_WEBVIEW2, TITLE, 0x30)
        return 1
    webview.settings["ALLOW_FILE_URLS"] = False
    api, service = build(host.emit)
    service.start()                                 # Java needs seconds: it starts while the window is being made
    settings = api.settings_get()
    screen = webview.screens[0]
    width, height = fit(SIZE, (screen.width, screen.height))
    host.window = window = webview.create_window(
        TITLE, page_url(settings), js_api=api, width=width, height=height, min_size=(480, 480),
        text_select=True, zoomable=True, background_color=BACKGROUNDS[settings["theme"]])
    window.events.shown += host.shown
    window.events.loaded += host.loaded
    window.events.closing += instance.release       # first: whoever opens DYS-fr now gets a new window
    window.events.closing += host.closing
    try:
        webview.start(http_server=True, http_port=page_port(), private_mode=True, storage_path=str(storage),
                      debug=bool(os.environ.get("DYSFR_DEBUG")))
    finally:
        host.closing()
        service.close()                             # the window is already hidden: nobody waits for Java
    return 0


def main() -> int:
    code = open_window()
    logging.shutdown()
    os._exit(code)                                  # a normal exit waits about 2 s for .NET; the job ends the children
