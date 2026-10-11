"""Supervisor of the LanguageTool child process.

One JVM, one French pipeline, one request at a time: LanguageTool keeps a pipeline (~150 MB) per
concurrent request and per check level, and two of them do not fit in the 256 MB heap.
The text only travels to 127.0.0.1 and the server's own log is discarded.
"""
from __future__ import annotations

import http.client
import json
import os
import socket
import subprocess
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any

from dysfr.contracts import EngineError
from dysfr.platform.job import tie_children

HOST = "127.0.0.1"
MAIN_CLASS = "org.languagetool.server.HTTPServer"
# cacheSize=0 keeps no sentence of the user in the server; pipelineCaching keeps the analyser, and the
# expiry is long because rebuilding it takes seconds after a pause.
CONFIG = "pipelineCaching=true\ncacheSize=0\nmaxPipelinePoolSize=1\npipelineExpireTimeInSeconds=604800\n"
WARM_UP = "Les enfant joue dans le jardin, il on mangé des pome."
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def default_paths() -> tuple[Path, Path]:
    """(java.exe, LanguageTool folder): the packaged `engine/`, or the development assets."""
    engine = os.environ.get("DYSFR_ENGINE")
    if engine:
        return Path(engine, "jre/bin/java.exe"), Path(engine, "lt")
    assets = Path(os.environ.get("DYSFR_ASSETS", "resources"))
    java = Path(os.environ.get("DYSFR_JAVA", "C:/Program Files/Java/jdk-25/bin/java.exe"))
    return java, assets / "languagetool"


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind((HOST, 0))
        return probe.getsockname()[1]


class LTServer:
    """Owns the JVM, or borrows a running one through `url` (development and tests)."""

    def __init__(self, java: Path | None = None, lt_dir: Path | None = None, *, url: str = "",
                 heap_mb: int = 256, start_timeout_s: float = 60, request_timeout_s: float = 30) -> None:
        default_java, default_dir = default_paths()
        self.java, self.lt_dir = Path(java or default_java), Path(lt_dir or default_dir)
        self.heap_mb, self.start_timeout_s, self.request_timeout_s = heap_mb, start_timeout_s, request_timeout_s
        self._borrowed = bool(url)
        self._port = urllib.parse.urlsplit(url).port if url else None
        self._process: subprocess.Popen | None = None
        self._connection: http.client.HTTPConnection | None = None
        self._start_lock, self._request_lock = threading.Lock(), threading.Lock()
        self._closed = False

    @property
    def pid(self) -> int | None:
        return self._process.pid if self._process else None

    @property
    def running(self) -> bool:
        return self._port is not None and (self._borrowed or (self._process is not None and self._process.poll() is None))

    def start(self) -> None:
        """Start the JVM and warm up the French pipeline. Safe to call twice; restarts a dead JVM."""
        with self._start_lock:
            if self._closed:
                raise EngineError("LanguageTool: already closed")
            if self.running:
                return
            self._check_paths()
            for attempt in range(3):            # another program may take the port in between
                self._port = _free_port()
                self._launch()
                if self._wait():
                    break
                self._kill()
                if self._closed:                # closed while it was starting: no other attempt
                    raise EngineError("LanguageTool: already closed")
            else:
                raise EngineError("LanguageTool: the server does not start")
            with self._request_lock:
                self._drop_connection()         # it still points to the JVM that died
        self.check(WARM_UP)

    def check(self, text: str) -> list[dict[str, Any]]:
        """LanguageTool's raw matches. Offsets are UTF-16 units. Raises EngineError."""
        if not text.strip():
            return []
        body = urllib.parse.urlencode({"language": "fr", "text": text})
        with self._request_lock:
            if not self.running:
                raise EngineError("LanguageTool: not running")
            for retry in (True, False):
                try:
                    return self._post(body)
                except ConnectionError as exc:  # reset, aborted, broken pipe or closed without an answer
                    self._drop_connection()     # an idle keep-alive connection was closed: once more
                    if not retry or not self.running:
                        raise EngineError(f"LanguageTool: {type(exc).__name__}") from None
                except (OSError, http.client.HTTPException, ValueError) as exc:
                    self._drop_connection()
                    raise EngineError(f"LanguageTool: {type(exc).__name__}") from None
        raise AssertionError("unreachable")

    def close(self) -> None:
        """Kill the JVM: it has no state to save. Safe to call twice, or while a request is running."""
        self._closed = True
        with self._start_lock:
            self._kill()
        with self._request_lock:
            self._drop_connection()

    # --- internals ---------------------------------------------------------------------------

    def _check_paths(self) -> None:
        if "javapath" in str(self.java).lower():
            raise EngineError("LanguageTool: the java of the PATH leaves orphan processes; use the real java.exe")
        for needed in (self.java, self.lt_dir / "languagetool-server.jar"):
            if not needed.is_file():
                raise EngineError(f"LanguageTool: missing {needed}")

    def _launch(self) -> None:
        config = Path(tempfile.gettempdir(), "dysfr-lt.properties")     # constant: nothing piles up after a crash
        # No --allow-origin: a web page must not be able to use the server. No --public: loopback only.
        command = [str(self.java), f"-Xmx{self.heap_mb}m", "-cp", "languagetool-server.jar", MAIN_CLASS,
                   "--config", str(config), "--port", str(self._port)]
        environment = {k: v for k, v in os.environ.items() if k not in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "CLASSPATH")}
        try:
            tie_children()                      # the JVM dies with this process, even if it is killed
            config.write_text(CONFIG, encoding="ascii")
            self._process = subprocess.Popen(command, cwd=self.lt_dir, env=environment, stdin=subprocess.DEVNULL,
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                             creationflags=_NO_WINDOW)
        except OSError as exc:
            raise EngineError(f"LanguageTool: {type(exc).__name__}") from None

    def _wait(self) -> bool:
        end = time.monotonic() + self.start_timeout_s
        while time.monotonic() < end and self._process.poll() is None and not self._closed:
            try:
                # Windows insists for two seconds on a port nobody listens to yet: a short knock first.
                socket.create_connection((HOST, self._port), timeout=0.2).close()
                connection = http.client.HTTPConnection(HOST, self._port, timeout=10)
                connection.request("GET", "/v2/languages")
                ready = connection.getresponse().status == 200
                connection.close()
                if ready and self._process.poll() is None:
                    return True
            except (OSError, http.client.HTTPException):
                pass
            time.sleep(0.05)
        return False

    def _post(self, body: str) -> list[dict[str, Any]]:
        if self._connection is None:
            self._connection = http.client.HTTPConnection(HOST, self._port, timeout=self.request_timeout_s)
        self._connection.request("POST", "/v2/check", body, {"Content-Type": "application/x-www-form-urlencoded"})
        answer = self._connection.getresponse()
        content = answer.read()
        if answer.status != 200:
            raise http.client.HTTPException(str(answer.status))
        return json.loads(content)["matches"]

    def _drop_connection(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def _kill(self) -> None:
        process, self._process = self._process, None
        if process is not None:
            process.kill()
            process.wait(10)
            self._port = None
