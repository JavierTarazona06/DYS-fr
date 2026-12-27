"""Supervisor of the `llama-server` child process: the optional AI.

DYS-fr runs it on the processor: `app/models.py` passes `gpu=False`, because that is what ADR-004 measured.
With `gpu=True`, the default but only used in the tests, it tries the graphics card first and falls back to
the processor.

The model leaves the memory after some minutes without work and comes back with the next request. Anything
that goes wrong is an `EngineError`, and the correction of the first stage stays as it was.
"""
from __future__ import annotations

import ctypes
import http.client
import json
import os
import secrets
import socket
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

from dysfr.contracts import EngineError
from dysfr.platform.job import tie_children

from .download import SPARE_RAM, free_ram

HOST = "127.0.0.1"
CONTEXT = 1024                      # one sentence at a time: more only takes memory
IDLE_S = 7 * 60
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# Without `--no-repack` the processor keeps a second copy of the weights: 4.25 GB instead of 2.72, and no faster (ADR-004).
_DEVICES = {"gpu": ("-ngl", "99"), "cpu": ("-ngl", "0", "--device", "none", "--no-repack")}


def default_binary() -> Path:
    """`DYSFR_LLAMA` in development; `engine/llama/` in the package (the official build, ADR-004)."""
    return Path(os.environ.get("DYSFR_LLAMA") or Path(os.environ.get("DYSFR_ENGINE", "engine"), "llama", "llama-server.exe"))


def physical_cores() -> int:
    """Threads beyond the physical cores slow the model down."""
    logical = os.cpu_count() or 2
    if os.name != "nt":
        return max(logical // 2, 1)

    class Entry(ctypes.Structure):
        _fields_ = [("mask", ctypes.c_size_t), ("relation", ctypes.c_int), ("rest", ctypes.c_uint64 * 2)]

    size = ctypes.c_uint32(0)
    query = ctypes.windll.kernel32.GetLogicalProcessorInformation
    query(None, ctypes.byref(size))
    table = (Entry * max(size.value // ctypes.sizeof(Entry), 1))()
    if not size.value or not query(ctypes.byref(table), ctypes.byref(size)):
        return max(logical // 2, 1)
    return sum(entry.relation == 0 for entry in table) or 1


class LlamaServer:
    def __init__(self, model: Path, binary: Path | None = None, *, gpu: bool = True, idle_s: float = IDLE_S,
                 start_timeout_s: float = 120, spare_ram: int = SPARE_RAM, command: Sequence[str] = ()) -> None:
        """`command` replaces the binary in the tests: a program that talks like llama-server."""
        self.model, self.binary = Path(model), Path(binary or default_binary())
        self.idle_s, self.start_timeout_s, self.spare_ram = idle_s, start_timeout_s, spare_ram
        self.device = ""                                # how it was started; "gpu" without a usable card runs on the processor
        self._devices = ["gpu", "cpu"] if gpu else ["cpu"]
        self._command, self._key = list(command), ""
        self._process: subprocess.Popen | None = None
        self._port = 0
        self._lock, self._closed = threading.RLock(), False
        self._timer: threading.Timer | None = None

    @property
    def pid(self) -> int | None:
        return self._process.pid if self._process else None

    @property
    def running(self) -> bool:
        process = self._process
        return process is not None and process.poll() is None

    def start(self) -> None:
        """Load the model. Safe to call twice, and again after it left the memory."""
        with self._lock:
            if self._closed:
                raise EngineError("llama-server: already closed")
            if not self.running:
                self._check()
                self._start_somewhere()
            self._rest_later()

    def chat(self, messages: Sequence[Mapping[str, str]], *, max_tokens: int, timeout_s: float) -> str:
        """One deterministic answer. The common start of the messages is kept in the server's cache."""
        self.start()
        body = json.dumps({"messages": list(messages), "max_tokens": max_tokens, "temperature": 0, "seed": 1,
                           "cache_prompt": True, "stream": False,
                           "chat_template_kwargs": {"enable_thinking": False}})      # some would reason aloud first
        with self._lock:
            self._stop_timer()
            try:
                choice = self._ask("POST", "/v1/chat/completions", body, timeout_s)["choices"][0]
                if choice.get("finish_reason") == "length":     # half a sentence would read as words removed
                    raise EngineError("llama-server: unfinished answer")
                return str(choice["message"]["content"])
            except TimeoutError:
                self._kill()                            # it would go on computing an answer nobody waits for
                raise EngineError("llama-server: too slow") from None
            except (OSError, http.client.HTTPException, ValueError, LookupError, TypeError) as exc:
                if self._died() and len(self._devices) > 1:
                    self._devices.remove(self.device)   # the graphics driver took it down: next time without it
                raise EngineError(f"llama-server: {type(exc).__name__}") from None
            finally:
                self._rest_later()

    def unload(self) -> None:
        """Free the memory now. The next request loads the model again."""
        with self._lock:
            self._stop_timer()
            self._kill()

    def close(self) -> None:
        """Safe to call twice, or while it loads or answers: it does not wait for them."""
        self._closed = True
        process = self._process
        if process is not None:
            process.kill()
        self.unload()

    # --- internals ---------------------------------------------------------------------------

    def _check(self) -> None:
        if not self._command and not self.binary.is_file():
            raise EngineError("llama-server: the program is missing")
        if not self.model.is_file():
            raise EngineError("llama-server: the model is missing")
        free = free_ram()
        if free and free < self.model.stat().st_size + self.spare_ram:
            raise EngineError("llama-server: not enough free memory")

    def _start_somewhere(self) -> None:
        for device in list(self._devices):
            if self._closed:
                break
            self._launch(device)
            if self._wait():
                self.device = device
                self._devices = self._devices[self._devices.index(device):]     # what failed is not tried again
                return
            self._kill()
        raise EngineError("llama-server: it does not start")

    def _launch(self, device: str) -> None:
        with socket.socket() as probe:
            probe.bind((HOST, 0))
            self._port = probe.getsockname()[1]
        # Without a key, any web page open in the browser could use the model: it answers every origin.
        self._key = secrets.token_hex(16)
        command = [*(self._command or [str(self.binary)]), "-m", str(self.model), "--host", HOST, "--port", str(self._port),
                   "-c", str(CONTEXT), "-np", "1", "-t", str(physical_cores()), *_DEVICES[device], "--offline", "--no-webui",
                   "--cache-ram", "0"]          # else it may keep up to 8 GB of earlier requests
        try:
            tie_children()
            self._process = subprocess.Popen(command, env={**os.environ, "LLAMA_API_KEY": self._key}, stdin=subprocess.DEVNULL,
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_NO_WINDOW)
        except OSError as exc:
            raise EngineError(f"llama-server: {type(exc).__name__}") from None

    def _wait(self) -> bool:
        end = time.monotonic() + self.start_timeout_s
        while time.monotonic() < end and self.running and not self._closed:
            try:
                # Windows insists for two seconds on a port nobody listens to yet: a short knock first.
                socket.create_connection((HOST, self._port), timeout=0.2).close()
                if self._ask("GET", "/health", None, 2).get("status") == "ok":
                    return self.running
            except (OSError, http.client.HTTPException, ValueError, AttributeError):
                pass
            time.sleep(0.05)
        return False

    def _died(self) -> bool:
        """The connection breaks a moment before Windows reports the end of the process."""
        try:
            return self._process is None or self._process.wait(1) is not None
        except subprocess.TimeoutExpired:
            return False

    def _ask(self, method: str, path: str, body: str | None, timeout_s: float) -> Any:
        connection = http.client.HTTPConnection(HOST, self._port, timeout=timeout_s)
        try:
            connection.request(method, path, body, {"Content-Type": "application/json", "Authorization": f"Bearer {self._key}"})
            answer = connection.getresponse()
            content = answer.read()
        finally:
            connection.close()
        if answer.status != 200:
            raise http.client.HTTPException(str(answer.status))
        return json.loads(content)

    def _rest_later(self) -> None:
        self._stop_timer()
        if self.running and self.idle_s:
            self._timer = threading.Timer(self.idle_s, self.unload)
            self._timer.daemon = True
            self._timer.start()

    def _stop_timer(self) -> None:
        timer, self._timer = self._timer, None
        if timer is not None:
            timer.cancel()

    def _kill(self) -> None:
        process, self._process = self._process, None
        if process is not None:
            process.kill()
            process.wait(10)
