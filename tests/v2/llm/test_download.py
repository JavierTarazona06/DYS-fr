"""The model download against a local server: nothing here touches the network."""
from __future__ import annotations

import hashlib
import shutil
import threading
from collections import namedtuple
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from dysfr.engines.llm import download
from dysfr.engines.llm.download import Downloader, Model

CONTENT = bytes(range(256)) * 40            # 10 KB, read in chunks of 1 KB


class Server(ThreadingHTTPServer):
    daemon_threads = True
    ranges = True                           # honours Range
    cut_after = None                        # closes the connection after so many bytes
    gate = None                             # waits for this event after the first chunk
    status = 200

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.asked: list[dict] = []


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        server = self.server
        server.asked.append(dict(self.headers))
        if server.status != 200:
            self.send_error(server.status)
            return
        wanted, start = self.headers.get("Range"), 0
        if wanted and server.ranges:
            start = int(wanted.split("=")[1].rstrip("-"))
        body = CONTENT[start:]
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body[:1024])
        self.wfile.flush()
        if server.gate:
            server.gate.wait(10)
        self.wfile.write(body[1024:server.cut_after])
        self.close_connection = True

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    with Server() as running:
        threading.Thread(target=running.serve_forever, args=(0.02,), daemon=True).start()
        yield running
        running.shutdown()


@pytest.fixture(autouse=True)
def small_chunks(monkeypatch):
    monkeypatch.setattr(download, "CHUNK", 1024)


def model(server, **changes) -> Model:
    values = {"id": "m1", "label": "Modèle", "filename": "m1.gguf", "size_bytes": len(CONTENT),
              "url": f"http://127.0.0.1:{server.server_port}/m1.gguf", "sha256": hashlib.sha256(CONTENT).hexdigest()}
    return Model(**{**values, **changes})


def fetch(downloader, wanted):
    assert downloader.start(wanted)
    downloader.join(20)
    return downloader.progress()


def test_download_progress_and_final_file(server, tmp_path):
    seen, wanted = [], model(server)
    downloader = Downloader(tmp_path / "modèles", seen.append)
    assert downloader.info(wanted)["state"] == "absent"
    end = fetch(downloader, wanted)
    assert (end.state, end.received, end.total, end.reason) == ("done", len(CONTENT), len(CONTENT), "")
    assert downloader.path(wanted).read_bytes() == CONTENT and not list(tmp_path.rglob("*.part"))
    received = [p.received for p in seen]
    assert received == sorted(received) and len(received) > 5
    assert [s for i, s in enumerate(p.state for p in seen) if i == len(seen) - 2] == ["verifying"]
    assert set(end.event()) == {"type", "model_id", "received", "total", "state"}
    info = downloader.info(wanted)
    assert info["state"] == "ready" and set(info) == {"id", "label", "size_bytes", "state", "ram_ok"}
    assert fetch(downloader, wanted).state == "done" and len(server.asked) == 1       # already there: no request


def test_cancel_and_go_on_from_there(server, tmp_path):
    first_chunk = threading.Event()
    server.gate = threading.Event()
    wanted = model(server)
    downloader = Downloader(tmp_path, lambda p: p.received >= 1024 and first_chunk.set())
    assert downloader.start(wanted) and first_chunk.wait(10)
    assert downloader.info(wanted)["state"] == "downloading"
    assert downloader.start(wanted) is False                    # one at a time
    downloader.cancel()
    server.gate.set()
    downloader.join(20)
    assert downloader.progress().state == "cancelled" and not downloader.installed(wanted)
    kept = (tmp_path / "m1.gguf.part").stat().st_size
    assert 1024 <= kept < len(CONTENT)
    assert fetch(Downloader(tmp_path), wanted).state == "done"  # another run of the program
    assert server.asked[-1]["Range"] == f"bytes={kept}-"
    assert downloader.path(wanted).read_bytes() == CONTENT


def test_a_server_without_ranges_starts_over(server, tmp_path):
    server.ranges = False
    (tmp_path / "m1.gguf.part").write_bytes(CONTENT[:3000])
    assert fetch(Downloader(tmp_path), model(server)).state == "done"
    assert (tmp_path / "m1.gguf").read_bytes() == CONTENT


def test_a_cut_connection_keeps_what_was_received(server, tmp_path):
    server.cut_after = 4096
    downloader = Downloader(tmp_path)
    end = fetch(downloader, model(server))
    assert (end.state, end.reason) == ("failed", "network") and (tmp_path / "m1.gguf.part").stat().st_size == 4096
    server.cut_after = None
    assert fetch(downloader, model(server)).state == "done"


def test_a_wrong_hash_is_never_kept(server, tmp_path):
    end = fetch(Downloader(tmp_path), model(server, sha256="0" * 64))
    assert (end.state, end.reason) == ("failed", "hash") and list(tmp_path.iterdir()) == []


def test_a_damaged_partial_file_is_found_and_the_next_try_works(server, tmp_path):
    (tmp_path / "m1.gguf.part").write_bytes(b"x" * 3000)
    downloader = Downloader(tmp_path)
    assert fetch(downloader, model(server)).reason == "hash"
    assert fetch(downloader, model(server)).state == "done"


def test_more_bytes_than_announced(server, tmp_path):
    end = fetch(Downloader(tmp_path), model(server, size_bytes=len(CONTENT) - 1500))
    assert (end.state, end.reason) == ("failed", "size") and list(tmp_path.iterdir()) == []


def test_a_complete_partial_file_only_needs_the_check(server, tmp_path):
    (tmp_path / "m1.gguf.part").write_bytes(CONTENT)
    assert fetch(Downloader(tmp_path), model(server)).state == "done" and server.asked == []


def test_no_room_on_the_disk(server, tmp_path, monkeypatch):
    usage = namedtuple("usage", "total used free")
    monkeypatch.setattr(shutil, "disk_usage", lambda path: usage(10, 9, 1))
    end = fetch(Downloader(tmp_path), model(server))
    assert (end.state, end.reason) == ("failed", "disk") and server.asked == []


@pytest.mark.parametrize("status", [404, 503])
def test_the_server_refuses(server, tmp_path, status):
    server.status = status
    assert fetch(Downloader(tmp_path), model(server)).reason == "network"


def test_nobody_answers_and_a_folder_that_cannot_be_made(server, tmp_path):
    assert fetch(Downloader(tmp_path), model(server, url="http://127.0.0.1:9/m1.gguf")).reason == "network"
    (tmp_path / "file").write_text("")
    assert fetch(Downloader(tmp_path / "file"), model(server)).reason == "file"


def test_the_request_says_nothing_about_the_user(server, tmp_path):
    fetch(Downloader(tmp_path), model(server))
    assert set(server.asked[0]) <= {"Host", "User-Agent", "Accept-Encoding", "Connection"} and server.asked[0]["User-Agent"] == "dysfr"


def test_memory(server, monkeypatch):
    assert download.free_ram() > 0
    monkeypatch.setattr(download, "free_ram", lambda: 600 * 1024 * 1024)
    assert download.ram_ok(model(server)) and not download.ram_ok(model(server, size_bytes=3 * 1024**3))
    assert download.ram_ok(model(server, size_bytes=3 * 1024**3, ram_bytes=1024**2))     # measured: it does not load the whole file


@pytest.mark.parametrize("wrong", [{"filename": "../m1.gguf"}, {"sha256": "abc"}, {"size_bytes": 0}, {"url": "http://example.org/m1"}])
def test_a_wrong_catalogue_entry_is_refused(server, wrong):
    with pytest.raises(ValueError):
        model(server, **wrong)
