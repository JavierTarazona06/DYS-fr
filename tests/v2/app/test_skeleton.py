"""Open -> correct with the fakes -> undo one edit -> close, in a real process. The real engine is in test_union.py."""
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from dysfr import fakes
from dysfr.app.service import Service
from dysfr.contracts import Edit, EngineError, edit_from_dict

ROOT = Path(__file__).resolve().parents[3]


class Headless:
    """`python -m dysfr --headless` with a reader that never blocks for ever."""

    def __init__(self) -> None:
        self.process = subprocess.Popen(
            [sys.executable, "-m", "dysfr", "--headless"], cwd=ROOT, text=True, encoding="utf-8",
            env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "DYSFR_FAKE": "1"}, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.lines: queue.Queue = queue.Queue()
        threading.Thread(target=lambda: [self.lines.put(json.loads(x)) for x in self.process.stdout], daemon=True).start()

    def call(self, name, *args):
        self.process.stdin.write(json.dumps({"id": name, "call": name, "args": args}) + "\n")
        self.process.stdin.flush()

    def wait(self, wanted):
        while True:
            message = self.lines.get(timeout=20)
            if wanted(message):
                return message

    def close(self) -> int:
        self.process.stdin.close()
        return self.process.wait(timeout=20)


def test_open_correct_undo_and_close():
    app, text = Headless(), "👋 Je sui contant. Il fait bau."
    app.call("correct", {"request_id": "r1", "revision": 1, "text": text, "level": "equilibre"})
    base = app.wait(lambda m: m.get("event", {}).get("type") == "result")["event"]["result"]
    assert base["status"] == "corrected" and base["original"] == text
    better = app.wait(lambda m: m.get("event", {}).get("result", {}).get("stage") == "advanced"
                      and m["event"]["result"]["applied"][0]["original"] == "bau")["event"]["result"]
    # The window counts in UTF-16: slice as JavaScript would.
    wide = text.encode("utf-16-le")
    piece = lambda a, b: wide[2 * a:2 * b].decode("utf-16-le")
    for edit in base["applied"] + better["applied"]:
        assert piece(edit["start"], edit["end"]) == edit["original"]
    kept = [e for e in base["applied"] if e["original"] == "contant"]       # «sui» undone by the user
    out = piece(0, kept[0]["start"]) + kept[0]["replacement"] + piece(kept[0]["end"], len(wide) // 2)
    assert out == "👋 Je sui content. Il fait bau."
    app.call("nothing_like_this")
    assert "AttributeError" in app.wait(lambda m: m.get("id") == "nothing_like_this")["error"]
    assert app.close() == 0


def collect(service_args, *requests, until):
    """Runs the service in this process and returns the events until `until(event)`."""
    events, done = [], threading.Event()

    def emit(event):
        events.append(event)
        if until(event):
            done.set()

    first = service_args.pop("first")
    service = Service(fakes.FakePipeline(first, service_args.get("second")), emit, first=first, **service_args)
    service.start()
    for request in requests:
        service.correct(request)
    assert done.wait(10)
    time.sleep(0.05)
    service.close()
    return events


def request(n, text="Je sui là."):
    return {"request_id": f"r{n}", "revision": n, "text": text, "level": "equilibre"}


def test_a_newer_request_silences_the_older_one():
    slow = fakes.FakeProposer(delay_s=0.1)
    events = collect({"first": slow}, request(1), request(2), request(3),
                     until=lambda e: e["type"] == "result" and e["result"]["revision"] == 3)
    assert [e["result"]["revision"] for e in events if e["type"] == "result"] == [3]
    assert slow.closed


def test_a_dead_engine_returns_the_text_untouched():
    events = collect({"first": fakes.FakeProposer(fail=True)}, request(1), until=lambda e: e["type"] == "result")
    assert [e["type"] for e in events if e["type"] != "status"] == ["error", "result"]
    assert events[-1]["result"]["status"] == "failed" and events[-1]["result"]["applied"] == []


def test_a_text_sent_while_the_engine_starts_waits_for_it():
    engine, started = fakes.FakeProposer(), threading.Event()
    engine.prepare = lambda: (time.sleep(0.3), started.set())
    propose = engine.propose
    engine.propose = lambda *a: propose(*a) if started.is_set() else (_ for _ in ()).throw(EngineError("too early"))
    events = collect({"first": engine}, request(1), until=lambda e: e["type"] == "result")
    assert [e["type"] for e in events] == ["status", "result"] and events[-1]["result"]["status"] == "corrected"


def test_an_engine_that_died_is_started_again_once():
    engine, starts = fakes.FakeProposer(fail=True), []
    engine.prepare = lambda: (starts.append(1), setattr(engine, "fail", len(starts) < 2))
    events = collect({"first": engine}, request(1), until=lambda e: e["type"] == "result")
    assert [e.get("engine") or e["result"]["status"] for e in events] == ["ready", "starting", "ready", "corrected"]
    assert len(starts) == 2


def test_a_broken_ai_leaves_the_base_result_alone():
    ai = fakes.FakeProposer("llm:FAKE", fail=True)
    ai.prepare = lambda: (_ for _ in ()).throw(EngineError("no memory"))
    events = collect({"first": fakes.FakeProposer(), "second": ai}, request(1),
                     until=lambda e: e["type"] == "status" and e["advanced"] == "failed")
    assert [e["result"]["stage"] for e in events if e["type"] == "result"] == ["base"]


def test_a_word_in_the_dictionary_is_not_corrected():
    events = collect({"first": fakes.FakeProposer(), "dictionary": lambda: ["sui"]}, request(1),
                     until=lambda e: e["type"] == "result")
    assert events[-1]["result"]["status"] == "nothing_found"


@pytest.mark.skipif(os.name != "nt", reason="Windows jobs")
def test_children_die_with_a_killed_parent():
    code = ("import subprocess, sys, time; from dysfr.platform.job import tie_children; tie_children(); tie_children();"
            "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); print(c.pid, flush=True); time.sleep(60)")
    parent = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True,
                              env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    child = parent.stdout.readline().strip()
    parent.kill()
    parent.wait()
    alive = lambda: f'"{child}"' in subprocess.run(["tasklist", "/FI", f"PID eq {child}", "/FO", "CSV", "/NH"],
                                                   capture_output=True, text=True).stdout
    end = time.time() + 5
    while alive() and time.time() < end:
        time.sleep(0.1)
    assert not alive()


def test_edit_from_wire_shape_is_not_a_contract_edit():
    """The wire adds `explanation`: a wire object read as codepoints must fail loudly."""
    edit = fakes.FakeProposer().propose("Je sui", [])[0]
    from dysfr.contracts import edit_to_wire, utf16_offsets
    with pytest.raises(TypeError):
        edit_from_dict(edit_to_wire(edit, utf16_offsets("Je sui")))
    assert isinstance(edit, Edit)
