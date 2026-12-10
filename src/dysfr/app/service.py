"""Runs corrections in a worker thread, the AI in another, and reports them as bridge events."""
from __future__ import annotations

import logging
import threading
import time
from typing import Any, Callable, Mapping, Sequence

from dysfr.contracts import Pipeline, Proposer, Result, result_to_wire

log = logging.getLogger(__name__)
FAILED = "Le correcteur ne répond pas. Votre texte n’a pas été modifié."
Emit = Callable[[dict], None]


class Service:
    """Only the newest request matters: a new one cancels whatever was running or waiting.

    `emit` receives wire events and may be called from any thread. The AI has its own thread, so a new
    text never waits for a sentence it is still reading. `second` may say with `state()` that it is
    "off" or "unavailable"; without that method it is always on.
    """

    def __init__(self, pipeline: Pipeline, emit: Emit, *, first: Proposer, second: Proposer | None = None,
                 explain: Callable[[str], str] = lambda key: "",
                 dictionary: Callable[[], Sequence[str]] = tuple) -> None:
        self._pipeline, self._emit, self._explain, self._dictionary = pipeline, emit, explain, dictionary
        self._first, self._second = first, second
        self._ai_missing: Callable[[], str] = getattr(second, "state", lambda: "") if second else lambda: "off"
        self._state = {"engine": "starting", "advanced": self._ai_missing() or "starting"}
        self._wake, self._waiting, self._current, self._closed = threading.Condition(), None, "", False
        self._to_read: tuple[Result, str, frozenset[str]] | None = None     # a base result for the AI
        self._ai_turn = threading.Lock()    # one start or stop of the AI at a time
        self._tried = threading.Event()     # the engine has started, or has failed to
        self._threads = [threading.Thread(target=self._work, name="corrections", daemon=True),
                         threading.Thread(target=self._read, name="ai", daemon=True),
                         threading.Thread(target=self._prepare, name="prepare", daemon=True)]

    def start(self) -> None:
        for thread in self._threads:
            thread.start()

    def status(self) -> dict[str, str]:
        return dict(self._state)

    def correct(self, request: Mapping[str, Any]) -> dict[str, bool]:
        with self._wake:
            if self._closed:
                return {"accepted": False}
            self._waiting, self._to_read, self._current = dict(request), None, request["request_id"]
            self._wake.notify_all()
        return {"accepted": True}

    def cancel(self, request_id: str) -> None:
        with self._wake:
            if self._current == request_id:
                self._waiting, self._to_read, self._current = None, None, ""

    def ai_changed(self) -> None:
        """The person turned the AI on or off, or its model has just arrived. Returns at once."""
        threading.Thread(target=self._follow_ai, name="ai-switch", daemon=True).start()

    def close(self) -> None:
        with self._wake:
            self._closed, self._waiting, self._to_read, self._current = True, None, None, ""
            self._wake.notify_all()
        self._tried.set()
        for proposer in filter(None, (self._first, self._second)):
            proposer.close()

    def _prepare(self) -> None:
        try:
            self._start_up("engine", self._first)
        finally:
            self._tried.set()
        if not self._ai_missing():
            self._start_ai()

    def _follow_ai(self) -> None:
        missing = self._ai_missing()
        if not missing:
            self._start_ai()
            return
        if hasattr(self._second, "rest"):
            self._second.rest()                 # also cuts short a model that is still loading
        with self._ai_turn:
            if self._ai_missing():
                self._set("advanced", missing)

    def _start_ai(self) -> bool:
        with self._ai_turn:                     # who comes while it loads waits for the same start
            if self._closed or self._ai_missing():
                return False
            if self._state["advanced"] in ("ready", "working"):
                return True
            self._set("advanced", "starting")
            return self._start_up("advanced", self._second)

    def _start_up(self, name: str, proposer: Proposer) -> bool:
        try:
            proposer.prepare()
            state = "ready"
        except Exception as error:      # the window must open even with a broken engine
            if not self._closed:
                log.error("%s could not start: %s", proposer.name, type(error).__name__)
            state = "failed"
        self._set(name, state)
        return state == "ready"

    def _set(self, name: str, state: str) -> None:
        self._state[name] = state
        if not self._closed:
            self._emit({"type": "status", **self._state})

    def _work(self) -> None:
        self._tried.wait()              # a text sent while Java starts waits for it instead of failing
        while True:
            with self._wake:
                self._wake.wait_for(lambda: self._closed or self._waiting)
                if self._closed:
                    return
                request, self._waiting = self._waiting, None
            try:
                self._run(request)
            except Exception:           # never the text in the log: only the traceback
                log.exception("correction failed")
                self._send(Result(request["request_id"], request["revision"], "base", "failed", request["text"]))

    def _run(self, request: Mapping[str, Any]) -> None:
        level, words = request.get("level", "equilibre"), frozenset(self._dictionary())
        began = time.perf_counter()
        correct = lambda: self._pipeline.base(request["request_id"], request["revision"], request["text"], level, words)
        base = correct()
        if base.status in ("failed", "partial") and self._current == base.request_id:
            self._set("engine", "starting")                 # it may have died: once more with a new one
            if self._start_up("engine", self._first):
                base = correct()
        log.info("base: %s in %.0f ms", base.status, (time.perf_counter() - began) * 1000)
        self._send(base)
        if base.status == "failed":
            return
        with self._wake:
            if self._current == base.request_id and not self._ai_missing():
                self._to_read = base, level, words
                self._wake.notify_all()

    def _read(self) -> None:
        while True:
            with self._wake:
                self._wake.wait_for(lambda: self._closed or self._to_read)
                if self._closed:
                    return
                (base, level, words), self._to_read = self._to_read, None
            try:
                self._improve(base, level, words)
            except Exception:           # the first correction is already on the screen
                log.exception("the AI failed")

    def _improve(self, base: Result, level: str, words: frozenset[str]) -> None:
        spans = self._pipeline.sentences(base)
        if not spans or not self._start_ai():
            return
        wanted = lambda: self._current == base.request_id and not self._ai_missing()       # noqa: E731
        with self._ai_turn:                     # against turning it off at this very moment
            if not wanted():
                return
            self._set("advanced", "working")
        began = time.perf_counter()
        for span in spans:
            better = self._pipeline.advanced(base, span, level, words) if wanted() else None
            if better is not None:
                self._send(better)
        log.info("ai: %d sentences in %.0f ms", len(spans), (time.perf_counter() - began) * 1000)
        with self._ai_turn:
            if self._state["advanced"] == "working":
                self._set("advanced", "failed" if getattr(self._second, "fallen", lambda: False)() else "ready")

    def _send(self, result: Result) -> None:
        if self._current != result.request_id:
            return
        if result.status == "failed":
            self._emit({"type": "error", "code": "engine_unavailable", "message": FAILED,
                        "request_id": result.request_id, "revision": result.revision})
        self._emit({"type": "result", "result": result_to_wire(result, self._explain)})
