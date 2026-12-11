"""Voluntary download of the AI model: resumable, checked, and it never leaves a bad file in place.

One download at a time, on its own thread. The partial file `<name>.part` survives a cancel, a cut
connection and a restart of the program; the final name only appears after size and SHA-256 match.
Nothing about the user travels in the request.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import shutil
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable

CHUNK = 1024 * 1024
TIMEOUT_S = 60
#: Room to leave free on the disk after the download.
SPARE_DISK = 500 * 1024 * 1024
#: What the engine needs beside the weights, when it has not been measured: context, buffers, the process itself.
SPARE_RAM = 500 * 1024 * 1024


@dataclass(frozen=True)
class Model:
    """One entry of the catalogue (ADR-004 chooses which ones)."""
    id: str
    label: str
    filename: str
    url: str
    size_bytes: int
    sha256: str
    licence: str = ""
    ram_bytes: int = 0      # what has to be free, measured; some models leave a good part of the file on the disk

    @property
    def needs_ram(self) -> int:
        return self.ram_bytes or self.size_bytes + SPARE_RAM

    def __post_init__(self) -> None:
        if Path(self.filename).name != self.filename or not self.filename or len(self.sha256) != 64 or self.size_bytes <= 0:
            raise ValueError(f"model {self.id}: wrong file name, size or hash")
        if not self.url.startswith(("https://", "http://127.0.0.1:")):
            raise ValueError(f"model {self.id}: only https")


@dataclass(frozen=True)
class Progress:
    model_id: str = ""
    state: str = "idle"             # idle | downloading | verifying | done | cancelled | failed
    received: int = 0
    total: int = 0
    reason: str = ""                # of a failure: disk | network | size | hash | file. The window words it

    def event(self) -> dict[str, Any]:
        """`DownloadEvent` of `ui/contracts.js`."""
        return {"type": "download_progress", "model_id": self.model_id, "received": self.received,
                "total": self.total, "state": self.state}


def free_ram() -> int:
    """Bytes of physical memory Windows can give right now; 0 if it cannot be known."""
    if os.name != "nt":
        return 0

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32), ("total", ctypes.c_uint64), ("free", ctypes.c_uint64),
                    ("rest", ctypes.c_uint64 * 5)]

    status = Status(length=ctypes.sizeof(Status))
    return status.free if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else 0


def ram_ok(model: Model) -> bool:
    """Whether the model fits in the memory that is free *now*. Unknown counts as yes: `prepare()` asks again."""
    free = free_ram()
    return not free or free >= model.needs_ram


class Downloader:
    def __init__(self, folder: Path, notify: Callable[[Progress], None] = lambda progress: None) -> None:
        self.folder, self._notify = Path(folder), notify
        self._lock, self._cancel = threading.Lock(), threading.Event()
        self._thread: threading.Thread | None = None
        self._progress = Progress()

    def path(self, model: Model) -> Path:
        return self.folder / model.filename

    def installed(self, model: Model) -> bool:
        """The name only appears after the hash matched; the size catches a file cut short afterwards."""
        try:
            return self.path(model).stat().st_size == model.size_bytes
        except OSError:
            return False

    def info(self, model: Model) -> dict[str, Any]:
        """`ModelInfo` of `ui/contracts.js`."""
        now = self.progress()
        busy = now.model_id == model.id and now.state in ("downloading", "verifying")
        return {"id": model.id, "label": model.label, "size_bytes": model.size_bytes, "ram_ok": ram_ok(model),
                "state": "downloading" if busy else "ready" if self.installed(model) else "absent"}

    def progress(self) -> Progress:
        with self._lock:
            return self._progress

    def start(self, model: Model) -> bool:
        """False if a download is already running."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return False
            self._cancel.clear()
            self._progress = Progress(model.id, "downloading", 0, model.size_bytes)
            self._thread = threading.Thread(target=self._run, args=(model,), name="model-download", daemon=True)
            self._thread.start()
            return True

    def cancel(self) -> None:
        """Stop soon. What was received stays on the disk, and the next start goes on from there."""
        self._cancel.set()

    def join(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    # --- internals ---------------------------------------------------------------------------

    def _tell(self, **changes: Any) -> None:
        with self._lock:
            self._progress = now = replace(self._progress, **changes)
        self._notify(now)

    def _run(self, model: Model) -> None:
        try:
            state, reason = self._download(model)
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            state, reason = "failed", "network"
        except OSError:
            state, reason = "failed", "file"
        except Exception:                                   # http.client raises its own family for a cut answer
            state, reason = "failed", "network"
        self._tell(state=state, reason=reason)

    def _download(self, model: Model) -> tuple[str, str]:
        if self.installed(model):
            return "done", ""
        self.folder.mkdir(parents=True, exist_ok=True)
        part = self.folder / f"{model.filename}.part"
        have = part.stat().st_size if part.exists() else 0
        if have > model.size_bytes:
            part.unlink()
            have = 0
        if shutil.disk_usage(self.folder).free < model.size_bytes - have + SPARE_DISK:
            return "failed", "disk"
        self._tell(received=have)                           # reading back some gigabytes takes a while
        digest = hashlib.sha256()
        if have and not self._hash_what_there_is(part, digest):
            return "cancelled", ""
        if have < model.size_bytes:
            have, digest = self._receive(model, part, have, digest)
            if self._cancel.is_set():
                return "cancelled", ""
        self._tell(state="verifying", received=have)
        if have < model.size_bytes:                         # cut in the middle: keep it and go on later
            return "failed", "network"
        if have != model.size_bytes or digest.hexdigest() != model.sha256.lower():
            part.unlink(missing_ok=True)                    # corrupt or replaced: never keep it
            return "failed", "size" if have != model.size_bytes else "hash"
        os.replace(part, self.path(model))
        return "done", ""

    def _hash_what_there_is(self, part: Path, digest: Any) -> bool:
        with part.open("rb") as file:
            while chunk := file.read(CHUNK):
                digest.update(chunk)
                if self._cancel.is_set():
                    return False
        return True

    def _receive(self, model: Model, part: Path, have: int, digest: Any) -> tuple[int, Any]:
        headers = {"User-Agent": "dysfr", **({"Range": f"bytes={have}-"} if have else {})}
        with urllib.request.urlopen(urllib.request.Request(model.url, headers=headers), timeout=TIMEOUT_S) as answer:
            if have and answer.status != 206:               # the server starts over: so do we
                have, digest = 0, hashlib.sha256()
            self._tell(received=have)
            with part.open("ab" if have else "wb") as file:
                while not self._cancel.is_set() and have <= model.size_bytes and (chunk := answer.read(CHUNK)):
                    file.write(chunk)
                    digest.update(chunk)
                    have += len(chunk)
                    self._tell(received=have)
        return have, digest
