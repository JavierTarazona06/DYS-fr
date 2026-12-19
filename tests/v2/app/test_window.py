"""The window host. The tour is slow: it needs a desktop and a Python with pywebview."""
import json
import os
import re
import subprocess
import threading
import uuid
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import pytest

from dysfr.app import paths, window
from dysfr.app.settings import CHOICES
from dysfr.contracts import DEFAULT_SETTINGS

PYTHON = Path(os.environ.get("DYSFR_WEBVIEW_PYTHON", "Z:/Proyectos/Data/DYS-fr-pilots/P1/.venv/Scripts/python.exe"))


class FakeWindow:
    def __init__(self, error: Exception | None = None) -> None:
        self.scripts, self.error = [], error
        self.native = SimpleNamespace(Handle=SimpleNamespace(ToInt32=lambda: 77))

    def run_js(self, script: str) -> None:
        if self.error:
            raise self.error
        self.scripts.append(script)


@pytest.fixture
def host(monkeypatch):
    fronted = []
    monkeypatch.setattr(window, "bring_to_front", fronted.append)
    host = window.Host()
    host.window, host.fronted = FakeWindow(), fronted
    host.loaded()
    return host


def test_events_travel_as_ascii_literals(host):
    host.emit({"type": "error", "message": "</script> « é » 👋 \u2028"})
    script = host.window.scripts[0]
    assert script.isascii()
    assert json.loads(script[script.index("(") + 1:-1])["message"] == "</script> « é » 👋 \u2028"


def test_an_event_that_fails_never_leaves_the_text_in_the_log(host, caplog):
    host.window.error = RuntimeError("closed")
    host.emit({"type": "result", "result": {"original": "mon secret"}})
    assert "result event" in caplog.text and "mon secret" not in caplog.text


def test_nothing_is_sent_once_the_window_is_closing(host, caplog):
    host.closing()
    host.window.error = RuntimeError("closed")
    host.emit({"type": "status"})
    assert not caplog.records


def test_what_the_engine_says_before_the_page_exists_waits_for_it():
    host = window.Host()
    engine = threading.Thread(target=host.emit, args=({"type": "status", "engine": "ready"},))
    engine.start()
    engine.join(0.05)
    assert engine.is_alive()
    host.window = FakeWindow()
    host.loaded()
    engine.join(5)
    assert len(host.window.scripts) == 1


def test_an_engine_that_is_waiting_for_the_page_does_not_hold_the_close(caplog):
    host = window.Host()
    engine = threading.Thread(target=host.emit, args=({"type": "status"},))
    engine.start()
    host.closing()                  # the window never came to exist
    engine.join(5)
    assert not engine.is_alive() and not caplog.records


def test_a_second_start_waits_for_the_window(host):
    host.focus()
    host.focus()
    assert host.fronted == []
    host.shown()
    assert host.fronted == [77]
    host.focus()
    assert host.fronted == [77, 77]


def test_two_threads_asking_at_once_do_not_lose_the_request(host):
    threads = [threading.Thread(target=call) for call in (host.focus, host.shown)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert host.fronted == [77]


def test_the_page_never_lands_on_a_port_that_edge_refuses(monkeypatch):
    offered = iter([6000, 5060, 50123])

    class Probe:
        __enter__, __exit__ = lambda self: self, lambda *_: None
        bind, getsockname = lambda *_: None, lambda self: ("127.0.0.1", next(offered))

    monkeypatch.setattr(window.socket, "socket", Probe)
    assert window.page_port() == 50123


@pytest.mark.parametrize("screen, size", [((1920, 1080), (1100, 760)), ((1093, 614), (1053, 524)), ((400, 300), (480, 480))])
def test_the_window_fits_in_the_screen(screen, size):
    assert window.fit(window.SIZE, screen) == size


def test_the_window_opens_with_the_page_of_its_theme():
    css = (window.ui_folder() / "styles" / "themes.css").read_text(encoding="utf-8")
    pages = [f"{page:0<7}" for page in re.findall(r"--page: (#\w+)", css)]
    assert [color.lower() for color in window.BACKGROUNDS.values()] == pages and tuple(window.BACKGROUNDS) == CHOICES["theme"]


def test_the_page_takes_the_settings_with_it():
    address, query = window.page_url({**DEFAULT_SETTINGS, "theme": "sombre", "pet_hat": "magic"}).split("?settings=")
    assert address.endswith("index.html") and not set(query) & set("&#+ \"{}")
    saved = json.loads(unquote(query))
    assert (saved["theme"], saved["pet_hat"], saved["font_size"]) == ("sombre", "magic", 20)


class Items(list):
    Count = property(len)
    RemoveAt = list.pop


@pytest.mark.parametrize("names, left", [
    (["undo", "cut", "copy", "paste", "selectAll", "reload", "print", "inspectElement"], ["undo", "cut", "copy", "paste", "selectAll"]),
    (["back", "reload", "saveAs"], []),
])
def test_right_click_only_offers_what_serves_to_write(names, left):
    args = SimpleNamespace(MenuItems=Items(SimpleNamespace(Name=n) for n in names), Handled=False)
    window.only_editing(None, args)
    assert [i.Name for i in args.MenuItems] == left
    assert args.Handled is (not left)


def test_only_the_packaged_program_writes_in_the_real_data_folder(monkeypatch, tmp_path):
    monkeypatch.delenv("DYSFR_DATA", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert paths.data_folder().parts[-3:] == ("build", "v2", "data")
    monkeypatch.setattr(paths.sys, "frozen", True, raising=False)
    monkeypatch.setattr(paths.sys, "executable", str(tmp_path / "DYS-fr.exe"))
    assert paths.data_folder() == tmp_path / "DYS-fr"
    (tmp_path / "data-folder.txt").write_text("DYS-fr prueba\n", encoding="utf-8")       # left by the test installer
    assert paths.data_folder() == tmp_path / "DYS-fr prueba"
    monkeypatch.setenv("DYSFR_DATA", str(tmp_path / "é"))
    assert paths.data_folder() == tmp_path / "é"


@pytest.mark.slow
@pytest.mark.skipif(not PYTHON.is_file(), reason="no Python with pywebview")
def test_the_real_window_corrects_undoes_cancels_comes_back_and_closes(tmp_path):
    data = tmp_path / "données é"
    env = {**os.environ, "DYSFR_FAKE": "1", "DYSFR_DATA": str(data), "DYSFR_INSTANCE": f"DYS-fr-test-{uuid.uuid4().hex}"}

    def tour(*options):
        done = subprocess.run([str(PYTHON), "-X", "utf8", str(Path(__file__).with_name("window_tour.py")), *options],
                              capture_output=True, text=True, encoding="utf-8", timeout=90, env=env)
        seen = json.loads(done.stdout.strip().splitlines()[-1])
        assert "error" not in seen, (seen, done.stderr[-2000:])
        return seen

    seen = tour()
    assert seen["look"] == ["creme", "rgb(255, 244, 217)", "round none violet"]
    assert seen["corrected"] == "👋 Je suis content. 👋👋 Il fait beau."
    assert seen["after_undo"] == "👋 Je sui content. 👋👋 Il fait beau."
    text, status = seen["after_cancel"]
    assert text == seen["after_undo"] and "a changé" in status
    assert seen["second"] == 0 and seen["restored"]
    assert seen["closed_s"] < 3
    # Chosen the last time, and there from the first paint.
    again = tour("--peek")
    assert again["look"] == ["sombre", "rgb(33, 19, 69)", "square beret ginger"]
    assert again["first"] == ["sombre", "ginger"]
    written = [f for f in data.rglob("*") if f.is_file()]
    assert written and not [f for f in written if b"contant" in (body := f.read_bytes()) or "contant".encode("utf-16-le") in body]
