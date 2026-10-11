"""The LanguageTool supervisor: against a stub server, and (slow) against its own JVM."""
from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from dysfr.contracts import EngineError
from dysfr.engines.lt.server import LTServer, default_paths

ROOT = Path(__file__).resolve().parents[3]


class Stub:
    """Answers like LanguageTool. `script` decides what happens to each request."""

    def __init__(self) -> None:
        self.script: list[str] = []
        self.texts: list[str] = []
        self.busy = self.most_busy = 0
        stub = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self) -> None:
                stub.busy += 1
                stub.most_busy = max(stub.most_busy, stub.busy)
                body = self.rfile.read(int(self.headers["Content-Length"])).decode()
                stub.texts.append(urllib.parse.parse_qs(body, keep_blank_values=True)["text"][0])
                what = stub.script.pop(0) if stub.script else "ok"
                time.sleep(0.05 if what != "slow" else 1.5)
                stub.busy -= 1
                if what == "drop":
                    self.close_connection = True
                    self.connection.close()
                    return
                content = b"not json" if what == "garbage" else json.dumps({"matches": [{"offset": 0}]}).encode()
                self.send_response(500 if what == "500" else 200)
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)

            def log_message(self, *args) -> None:
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.http.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


@pytest.fixture
def stub():
    server = Stub()
    yield server
    server.http.shutdown()
    server.http.server_close()


@pytest.fixture
def server(stub):
    with_stub = LTServer(url=stub.url, request_timeout_s=1)
    yield with_stub
    with_stub.close()


def test_text_travels_whole(server, stub):
    text = "Salut 👋 & à = « œuf » +\r\n50 %"
    assert server.check(text) == [{"offset": 0}]
    assert stub.texts == [text]


def test_blank_text_is_not_sent(server, stub):
    assert server.check(" \n") == [] and stub.texts == []


@pytest.mark.parametrize("what", ["500", "garbage", "slow"])
def test_bad_answer_is_an_engine_error_and_the_next_one_works(server, stub, what):
    stub.script = [what]
    with pytest.raises(EngineError) as error:
        server.check("secret")
    assert "secret" not in str(error.value) and error.value.__cause__ is None
    assert server.check("suite") == [{"offset": 0}]


def test_closed_idle_connection_is_retried_once(server, stub):
    server.check("un")
    stub.script = ["drop"]
    assert server.check("deux") == [{"offset": 0}]
    stub.script = ["drop", "drop"]
    with pytest.raises(EngineError):
        server.check("trois")


def test_one_request_at_a_time(server, stub):
    threads = [threading.Thread(target=server.check, args=(str(i),)) for i in range(5)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert stub.most_busy == 1 and len(stub.texts) == 5


def test_missing_files_and_path_launcher_are_refused(tmp_path):
    with pytest.raises(EngineError):
        LTServer(java=tmp_path / "java.exe", lt_dir=tmp_path).start()
    with pytest.raises(EngineError, match="orphan"):
        LTServer(java=Path("C:/Program Files/Common Files/Oracle/Java/javapath/java.exe"), lt_dir=tmp_path).start()


def test_close_is_final_and_safe_at_any_moment(tmp_path):
    server = LTServer(java=tmp_path / "java.exe", lt_dir=tmp_path)
    server.close()
    server.close()
    with pytest.raises(EngineError):
        server.start()
    with pytest.raises(EngineError):
        server.check("texte")


def test_closing_during_the_start_does_not_launch_again(tmp_path, monkeypatch):
    for name in ("java.exe", "languagetool-server.jar"):
        (tmp_path / name).touch()
    server, launches = LTServer(java=tmp_path / "java.exe", lt_dir=tmp_path), []
    monkeypatch.setattr(server, "_launch", lambda: launches.append(1))
    monkeypatch.setattr(server, "_wait", lambda: bool(setattr(server, "_closed", True)))
    with pytest.raises(EngineError, match="closed"):
        server.start()
    assert launches == [1]


# --- With a JVM of its own ---------------------------------------------------------------------

def _alive(pid: int) -> bool:
    out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
    return "java.exe" in out


needs_engine = pytest.mark.skipif(not all(p.exists() for p in default_paths()), reason="no Java or LanguageTool")


@pytest.mark.slow
@needs_engine
def test_real_server_is_fast_restarts_and_leaves_nothing():
    server = LTServer()
    try:
        server.start()
        first = server.pid
        server.start()
        assert server.pid == first
        times = []
        for i in range(15):
            begin = time.perf_counter()
            assert server.check(f"Les {i + 2} enfant joue dans le grand jardin de ma tante numéro {i}.")
            times.append((time.perf_counter() - begin) * 1000)
        assert statistics.median(times) <= 250
        subprocess.run(["taskkill", "/F", "/PID", str(first)], capture_output=True)
        server._process.wait(10)                                # dies while idle: the connection stays open
        with pytest.raises(EngineError):
            server.check("Les enfant joue.")
        server.start()                                          # a dead JVM is replaced
        assert server.pid != first and server.check("Les enfant joue.")
        last = server.pid
    finally:
        server.close()
    assert not _alive(first) and not _alive(last)


@pytest.mark.slow
@needs_engine
def test_killing_the_parent_kills_the_jvm():
    code = ("from dysfr.engines.lt.server import LTServer; s = LTServer(); s.start();"
            "print(s.pid, flush=True); input()")
    parent = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                              env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    pid = int(parent.stdout.readline())
    assert _alive(pid)
    subprocess.run(["taskkill", "/F", "/PID", str(parent.pid)], capture_output=True)
    parent.wait(10)
    end = time.monotonic() + 5
    while _alive(pid) and time.monotonic() < end:
        time.sleep(0.1)
    assert not _alive(pid)
