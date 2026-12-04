"""TCP connections of a program and its children, with the moment each one was made.

`netstat` is not enough for an audit. It takes a third of a second, and it keeps listing the closed
connections of programs that no longer exist under a process number that Windows gives to the next one.
Here a connection only counts if it was made after its process was born.
"""
from __future__ import annotations

import ctypes
import socket
import threading
import time
from ctypes import wintypes
from typing import Any, Iterator

from bench.perf import smoke

_STATES = {1: "CLOSED", 2: "LISTEN", 3: "SYN_SENT", 4: "SYN_RCVD", 5: "ESTABLISHED", 6: "FIN_WAIT1", 7: "FIN_WAIT2",
           8: "CLOSE_WAIT", 9: "CLOSING", 10: "LAST_ACK", 11: "TIME_WAIT", 12: "DELETE_TCB"}


class _Row4(ctypes.Structure):
    _fields_ = [("state", wintypes.DWORD), ("local", ctypes.c_ubyte * 4), ("local_port", wintypes.DWORD),
                ("remote", ctypes.c_ubyte * 4), ("remote_port", wintypes.DWORD), ("pid", wintypes.DWORD),
                ("made", ctypes.c_int64), ("module", ctypes.c_uint64 * 16)]


class _Row6(ctypes.Structure):
    _fields_ = [("local", ctypes.c_ubyte * 16), ("local_scope", wintypes.DWORD), ("local_port", wintypes.DWORD),
                ("remote", ctypes.c_ubyte * 16), ("remote_scope", wintypes.DWORD), ("remote_port", wintypes.DWORD),
                ("state", wintypes.DWORD), ("pid", wintypes.DWORD), ("made", ctypes.c_int64), ("module", ctypes.c_uint64 * 16)]


def connections() -> Iterator[tuple[int, str, int, str, int]]:
    """(pid, remote address, remote port, state, moment in Windows time) of what does not stay in this computer."""
    for family, row in ((socket.AF_INET, _Row4), (23, _Row6)):              # 23: AF_INET6 for Windows
        size = wintypes.DWORD(0)
        ask = ctypes.WinDLL("iphlpapi").GetExtendedTcpTable
        data = None
        while ask(data, ctypes.byref(size), False, family, 8, 0) == 122:    # TCP_TABLE_OWNER_MODULE_ALL; 122: too small
            size.value += 4096
            data = (ctypes.c_uint64 * (size.value // 8 + 1))()
        count = ctypes.cast(data, ctypes.POINTER(wintypes.DWORD))[0]
        for r in (row * count).from_buffer(data, 8):                        # the rows start at a multiple of 8
            address = socket.inet_ntop(socket.AF_INET if family == socket.AF_INET else socket.AF_INET6, bytes(r.remote))
            if r.state != 2 and address not in ("127.0.0.1", "::1", "0.0.0.0", "::", "::ffff:127.0.0.1"):
                yield r.pid, address, socket.ntohs(r.remote_port & 0xFFFF), _STATES.get(r.state, "?"), r.made


class Watch:
    """Follows the connections of `root` and its children until `stop`."""

    def __init__(self, root: int, every_s: float = 0.02) -> None:
        self.root, self.every_s, self.looks, self.slowest = root, every_s, 0, 0.0
        self.names: dict[int, tuple[str, int]] = {}                         # pid -> (program, when it was born)
        self.outside: dict[tuple, dict[str, Any]] = {}
        self.inherited: set[tuple] = set()                                  # made by a dead program with the same number
        self.names[root] = ("", smoke.born(root))
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._follow, daemon=True)
        self._thread.start()

    def _follow(self) -> None:
        last = time.perf_counter()
        while not self._stop.is_set():
            self.look()
            now = time.perf_counter()
            self.slowest, last = max(self.slowest, now - last), now
            self._stop.wait(self.every_s)
        self.look()                                                         # what happened since the last look still shows

    def look(self) -> None:
        for pid, name in smoke.tree(self.root).items():
            if pid not in self.names:
                self.names[pid] = (name, smoke.born(pid))
        for pid, address, port, state, made in connections():
            if pid not in self.names:
                continue
            name, start = self.names[pid]
            key = (pid, address, port, made)
            if start and made and made < start:
                self.inherited.add(key)
            else:                                                           # when in doubt, it counts
                row = self.outside.setdefault(key, {"program": name or "DYS-fr.exe", "pid": pid, "to": f"{address}:{port}", "states": [],
                                                    "s_after_start": round((made - start) / 1e7, 2) if start and made else None})
                if state not in row["states"]:
                    row["states"].append(state)
        self.looks += 1

    def stop(self) -> dict[str, Any]:
        self._stop.set()
        self._thread.join(10)
        return {"outside": list(self.outside.values()), "of_dead_programs": sorted({f"{a}:{p}" for _, a, p, _ in self.inherited}),
                "looks": self.looks, "slowest_s": round(self.slowest, 2)}
