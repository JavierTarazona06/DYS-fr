"""The optional AI inside the application: off by default, and never in the way of the first correction."""
import threading
import time

import pytest

from dysfr import fakes
from dysfr.app.api import Api
from dysfr.app.models import GEMMA, Ai
from dysfr.app.service import Service
from dysfr.app.settings import Store
from dysfr.contracts import EngineError
from dysfr.engines.llm.download import Model

SMALL = Model("small", "Small", "small.gguf", "http://127.0.0.1:9/small.gguf", 4, "0" * 64)


class Server:
    """Instead of llama-server. Answers what the table says, when it is allowed to."""
    def __init__(self, model, binary, *, gpu, spare_ram):
        self.spare_ram, self.model, self.gpu, self.starts, self.closed, self.asked = spare_ram, model, gpu, 0, False, []
        self.open, self.broken = threading.Event(), False
        self.open.set()

    @property
    def running(self):
        return self.starts > 0 and not self.closed and not self.broken

    def start(self):
        if self.broken:
            raise EngineError("no memory")
        self.starts += 1

    def chat(self, messages, *, max_tokens, timeout_s):
        self.asked.append(messages[-1]["content"])
        self.open.wait(10)
        if self.broken:
            raise EngineError("no memory")
        return messages[-1]["content"].replace("bau", "beau")

    def close(self):
        self.closed = True
        self.open.set()


class Room:
    """The bridge and the service with a stand-in LanguageTool and the real `Ai`."""
    def __init__(self, tmp_path, *, on=False, model=True, binary=True):
        self.events, self.servers, self.changed = [], [], threading.Condition()
        self.store, self.folder = Store(tmp_path), tmp_path / "models"
        self.store.update({"advanced_enabled": on})
        self.folder.mkdir()
        program = tmp_path / "llama-server.exe"
        if model:
            (self.folder / SMALL.filename).write_bytes(b"GGUF")
        if binary:
            program.write_bytes(b"MZ")
        self.ai = Ai(lambda: self.store.settings, self.emit, model=SMALL, folder=self.folder, binary=program, server=self.serve)
        first = fakes.FakeProposer()
        self.service = Service(fakes.FakePipeline(first, self.ai), self.emit, first=first, second=self.ai)
        self.ai.on_ready = self.service.ai_changed
        self.api = Api(self.service, self.store, self.ai)
        self.service.start()

    def serve(self, *args, **options):
        self.servers.append(Server(*args, **options))
        return self.servers[-1]

    def emit(self, event):
        with self.changed:
            self.events.append(event)
            self.changed.notify_all()

    def wait(self, check):
        with self.changed:
            assert self.changed.wait_for(lambda: any(check(e) for e in self.events), 10), self.events
            return next(e for e in self.events if check(e))

    def advanced(self, state):
        return self.wait(lambda e: e["type"] == "status" and e["advanced"] == state)

    def correct(self, n, text):
        self.api.correct({"request_id": f"r{n}", "revision": n, "text": text, "level": "equilibre"})

    def result(self, n, stage):
        return self.wait(lambda e: e["type"] == "result" and e["result"]["revision"] == n and e["result"]["stage"] == stage)["result"]


@pytest.fixture
def room(tmp_path):
    rooms = []

    def make(**options):
        rooms.append(Room(tmp_path, **options))
        return rooms[-1]
    yield make
    for each in rooms:
        each.service.close()


def test_it_is_off_until_the_person_turns_it_on(room):
    r = room()
    r.correct(1, "Il fait bau.")
    r.result(1, "base")
    time.sleep(0.05)
    assert r.api.status()["advanced"] == "off" and r.servers == []
    assert [m["state"] for m in r.api.models_status()] == ["ready"]

    r.api.settings_set({"advanced_enabled": True})
    r.advanced("ready")
    assert r.servers[0].gpu is False                    # what ADR-004 measured
    r.correct(2, "Il fait bau.")
    assert [e["replacement"] for e in r.result(2, "advanced")["applied"]] == ["beau"]

    r.api.settings_set({"advanced_enabled": False})
    r.advanced("off")
    assert r.servers[0].closed and len(r.servers) == 1  # the memory comes back at once


def test_a_new_text_does_not_wait_for_the_sentence_the_ai_is_reading(room):
    r = room(on=True)
    r.advanced("ready")
    server = r.servers[0]
    server.open.clear()
    r.correct(1, "Il fait bau.")
    r.advanced("working")
    r.correct(2, "Je sui là. Il fait bau.")
    assert r.result(2, "base")["status"] == "corrected"      # with the AI still busy with the first text
    server.open.set()
    r.result(2, "advanced")
    assert not any(e["type"] == "result" and e["result"]["revision"] == 1 and e["result"]["stage"] == "advanced" for e in r.events)


def test_without_the_model_or_its_program_nothing_starts(room, tmp_path):
    r = room(on=True, model=False)
    assert r.api.status()["advanced"] == "unavailable" and r.api.models_status()[0]["state"] == "absent"
    assert r.api.models_download("another") == {"accepted": False}
    (r.folder / SMALL.filename).write_bytes(b"GGUF")        # as the download leaves it
    r.ai.on_ready()
    r.advanced("ready")


def test_without_its_program_the_window_offers_nothing(room):
    r = room(on=True, binary=False)
    assert r.api.models_status() == [] and r.api.models_download(SMALL.id) == {"accepted": False}
    assert r.api.status()["advanced"] == "unavailable" and r.servers == []


def test_an_ai_that_cannot_start_is_tried_again_with_the_next_text(room, monkeypatch):
    monkeypatch.setattr(Server, "start", lambda self: (_ for _ in ()).throw(EngineError("no memory")))
    r = room(on=True)
    r.advanced("failed")
    monkeypatch.undo()
    r.correct(1, "Il fait bau.")
    assert r.result(1, "base") and r.result(1, "advanced")


def test_an_ai_that_falls_while_reading_does_not_say_that_it_has_finished(room):
    r = room(on=True)
    r.advanced("ready")
    r.servers[0].broken = True          # as when it left the memory and there is no longer room for it
    r.correct(1, "Il fait bau.")
    r.advanced("working")
    r.advanced("failed")
    assert r.result(1, "base")["status"] == "corrected" and r.api.status()["advanced"] == "failed"
    r.servers[0].broken = False
    r.correct(2, "Il fait bau.")
    assert r.result(2, "advanced")


def test_turned_off_while_it_reads_it_ends_as_off(room):
    r = room(on=True)
    r.advanced("ready")
    r.servers[0].open.clear()
    r.correct(1, "Il fait bau.")
    r.advanced("working")
    r.api.settings_set({"advanced_enabled": False})
    r.advanced("off")
    time.sleep(0.1)
    assert r.api.status()["advanced"] == "off"
    assert not any(e["type"] == "result" and e["result"]["stage"] == "advanced" for e in r.events)


def test_the_model_is_pinned():
    assert "/resolve/main/" not in GEMMA.url and GEMMA.url.startswith("https://") and GEMMA.licence


def test_the_packaged_program_finds_its_ai_wherever_it_is_opened_from(monkeypatch, tmp_path):
    from dysfr.app import build
    for name in ("DYSFR_ENGINE", "DYSFR_LLAMA", "DYSFR_FAKE"):
        monkeypatch.setenv(name, "")            # so that what the program sets is undone as well
        monkeypatch.delenv(name)
    monkeypatch.setenv("DYSFR_DATA", str(tmp_path / "data"))
    program = tmp_path / "engine" / "llama" / "llama-server.exe"
    program.parent.mkdir(parents=True)
    program.write_bytes(b"MZ")
    monkeypatch.setattr(build.sys, "frozen", True, raising=False)
    monkeypatch.setattr(build.sys, "executable", str(tmp_path / "DYS-fr.exe"))
    api, _ = build.build(lambda event: None)
    assert [model["state"] for model in api.models_status()] == ["absent"]
