"""Checks a built or installed DYS-fr 2. Standard library only.

    python packaging/v2/windows/smoke_test_v2.py <folder or DYS-fr.exe>

1. Without a window: correct a sentence, end with code 0.
2. With the window, twice with the same profile: correct a sentence with the real page and close it with WM_CLOSE;
   no process is left, nobody connected outside this computer and the sign-in of Edge was not loaded.
"""
from __future__ import annotations

import base64
import ctypes
import json
import os
import queue
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from ctypes import wintypes
from pathlib import Path

TEXT = "👋 Je sui contant de te voir."
user32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None


def processes() -> dict[int, tuple[int, str]]:
    """pid -> (parent pid, name)"""
    class Entry(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD),
                    ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                    ("parent", wintypes.DWORD), ("priority", wintypes.LONG), ("flags", wintypes.DWORD),
                    ("name", wintypes.WCHAR * 260)]

    kernel = ctypes.WinDLL("kernel32")
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snapshot = wintypes.HANDLE(kernel.CreateToolhelp32Snapshot(2, 0))
    entry, found = Entry(size=ctypes.sizeof(Entry)), {}
    more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
    while more:
        found[entry.pid] = (entry.parent, entry.name)
        more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    kernel.CloseHandle(snapshot)
    return found


def born(pid: int) -> int:
    """When a process started, in Windows time; 0 if it cannot be asked."""
    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype, kernel.OpenProcess.argtypes = wintypes.HANDLE, [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(ctypes.c_int64)] * 4
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x1000, False, pid)                 # PROCESS_QUERY_LIMITED_INFORMATION
    times = [ctypes.c_int64() for _ in range(4)]
    if handle:
        kernel.GetProcessTimes(handle, *map(ctypes.byref, times))
        kernel.CloseHandle(handle)
    return times[0].value


def tree(root: int) -> dict[int, str]:
    """The process and its descendants. Windows gives the numbers of dead processes to new ones, so a "child"
    older than its parent belongs to another program that had that number before."""
    everyone, inside = processes(), {root}
    child_of = lambda pid, parent: parent in inside and not 0 < born(pid) < born(parent)
    while True:
        more = {pid for pid, (parent, _) in everyone.items() if pid not in inside and child_of(pid, parent)}
        if not more:
            return {pid: everyone[pid][1] for pid in inside if pid in everyone}
        inside |= more


def libraries(pid: int) -> set[str]:
    """Names of the DLLs a process has loaded."""
    class Entry(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("module", wintypes.DWORD), ("pid", wintypes.DWORD), ("a", wintypes.DWORD),
                    ("b", wintypes.DWORD), ("base", ctypes.c_void_p), ("bytes", wintypes.DWORD), ("handle", wintypes.HMODULE),
                    ("name", wintypes.WCHAR * 256), ("path", wintypes.WCHAR * 260)]

    kernel = ctypes.WinDLL("kernel32")
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snapshot = wintypes.HANDLE(kernel.CreateToolhelp32Snapshot(8, pid))
    entry, found = Entry(size=ctypes.sizeof(Entry)), set()
    more = kernel.Module32FirstW(snapshot, ctypes.byref(entry))
    while more:
        found.add(entry.name.lower())
        more = kernel.Module32NextW(snapshot, ctypes.byref(entry))
    kernel.CloseHandle(snapshot)
    return found


def window_of(pid: int) -> int:
    """Handle of its visible top-level window, or 0."""
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(handle, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(handle, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(handle) and user32.GetWindowTextLengthW(handle):
            found.append(handle)
        return True

    user32.EnumWindows(visit, 0)
    return found[0] if found else 0


def wait_for(check, seconds: float, what: str):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        value = check()
        if value:
            return value
        time.sleep(0.05)
    raise AssertionError(f"timeout: {what}")


class Page:
    """The page inside the window, through the debugging port of WebView2."""

    def __init__(self, port: int) -> None:
        def target():
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=2) as answer:
                    return next((t for t in json.load(answer) if t["type"] == "page" and "index.html" in t["url"]), None)
            except OSError:
                return None

        path = wait_for(target, 30, "no page in the window")["webSocketDebuggerUrl"].split(str(port), 1)[1]
        self.socket, self.last = socket.create_connection(("127.0.0.1", port), 20), 0
        key = base64.b64encode(os.urandom(16)).decode()
        self.socket.sendall((f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade"
                             f"\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        self.stream = self.socket.makefile("rb")
        assert b"101" in self.stream.readline(), "the debugging port refused the connection"
        while self.stream.readline().strip():
            pass

    def _receive(self) -> dict:
        data, final = b"", False
        while not final:
            first, second = self.stream.read(2)
            size = second & 127
            if size > 125:
                size = int.from_bytes(self.stream.read(2 if size == 126 else 8), "big")
            final = bool(first & 128)
            data += self.stream.read(size)
        return json.loads(data)

    def js(self, expression: str):
        """Value of a JavaScript expression; promises are awaited."""
        self.last += 1
        body = json.dumps({"id": self.last, "method": "Runtime.evaluate", "params": {
            "expression": expression, "awaitPromise": True, "returnByValue": True, "userGesture": True}}).encode()
        size = len(body)
        head = bytes([0x81, 0x80 | size]) if size < 126 else bytes([0x81, 0xFE]) + size.to_bytes(2, "big")
        self.socket.sendall(head + b"\0\0\0\0" + body)          # an all-zero mask is a valid mask
        while True:
            answer = self._receive()
            if answer.get("id") == self.last:
                assert "exceptionDetails" not in answer["result"], answer["result"]["exceptionDetails"]
                return answer["result"]["result"].get("value")


def outside_connections(pids: set[int]) -> set[str]:
    """Remote TCP addresses of those processes that are not this computer."""
    out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, errors="replace").stdout
    out += subprocess.run(["netstat", "-ano", "-p", "TCPv6"], capture_output=True, text=True, errors="replace").stdout
    found = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[0] == "TCP" and parts[-1].isdigit() and int(parts[-1]) in pids:
            address = parts[2].rsplit(":", 1)[0].strip("[]")
            if address not in ("127.0.0.1", "::1", "0.0.0.0", "::", "*"):
                found.add(parts[2])
    return found


def clean_environment(folder: Path) -> dict[str, str]:
    """No Python, no Java and a throwaway profile: nothing of this machine may help or be touched."""
    windows = os.environ["SystemRoot"]
    keep = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "JAVA", "DYSFR"))}
    return {**keep, "PATH": f"{windows}\\System32;{windows}", "LOCALAPPDATA": str(folder), "APPDATA": str(folder),
            "DYSFR_INSTANCE": f"DYS-fr-smoke-{os.getpid()}"}       # not the window the user may have open


def headless(exe: Path, env: dict[str, str]) -> dict[str, object]:
    began = time.perf_counter()
    app = subprocess.Popen([str(exe), "--headless"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                           text=True, encoding="utf-8", env=env)
    lines: queue.Queue = queue.Queue()
    threading.Thread(target=lambda: [lines.put(json.loads(x)) for x in app.stdout], daemon=True).start()
    request = {"request_id": "smoke", "revision": 1, "text": TEXT, "level": "equilibre"}
    app.stdin.write(json.dumps({"id": 1, "call": "correct", "args": [request]}) + "\n")
    app.stdin.flush()
    while True:
        event = lines.get(timeout=60).get("event", {})
        if event.get("type") == "result":
            break
    first = time.perf_counter() - began
    fixed = [e["replacement"] for e in event["result"]["applied"]]
    assert "suis" in fixed, f"«sui» was not corrected: {event}"
    family = tree(app.pid)
    assert "java.exe" in family.values(), f"no engine of its own: {family}"
    app.stdin.close()
    assert app.wait(20) == 0, f"exit code {app.returncode}"
    wait_for(lambda: not family.keys() & processes().keys(), 10, f"processes left: {family}")
    return {"first_result_s": round(first, 2)}


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def window(exe: Path, env: dict[str, str]) -> dict[str, object]:
    port, began = free_port(), time.perf_counter()
    app = subprocess.Popen([str(exe)], env={**env, "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS": f"--remote-debugging-port={port}"})
    outside, watching = set(), threading.Event()

    def watch() -> None:
        while not watching.wait(0.3):
            outside.update(outside_connections(set(tree(app.pid))))

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    try:
        handle = wait_for(lambda: window_of(app.pid), 30, "no window")
        shown = time.perf_counter() - began
        page = Page(port)
        wait_for(lambda: page.js("document.documentElement?.dataset.ready"), 20, "the page did not start")
        ready = time.perf_counter() - began
        shot = json.dumps(TEXT)
        page.js(f"""{{ const editor = document.getElementById('editor');
            editor.value = {shot}; editor.dispatchEvent(new Event('input', {{bubbles: true}}));
            document.getElementById('correct').click(); }}""")
        text = "document.getElementById('result').textContent"
        try:
            wait_for(lambda: "suis" in page.js(text), 60, "the window did not correct «sui»")
        except AssertionError as error:
            raise AssertionError(f"{error}; it says: {page.js('document.getElementById(`status`).textContent')!r}; "
                                 f"processes: {sorted(tree(app.pid).values())}") from None
        first = time.perf_counter() - began
        time.sleep(1.5)                                             # catch late connections too
        watching.set()
        watcher.join(10)
        family = tree(app.pid)
        signing_in = [pid for pid, name in family.items() if "webview" in name.lower() and "oneauth.dll" in libraries(pid)]
        user32.PostMessageW(wintypes.HWND(handle), 0x0010, 0, 0)    # WM_CLOSE
        app.wait(20)
        wait_for(lambda: not family.keys() & processes().keys(), 10, f"processes left: {family}")
        assert not outside, f"connections outside this computer: {outside}"
        assert not signing_in, "Edge loaded its sign-in, which connects on its own: look at OFFLINE in window.py"
        return {"window_s": round(shown, 2), "ready_s": round(ready, 2), "window_first_result_s": round(first, 2),
                "processes": len(family)}
    finally:
        watching.set()
        if app.poll() is None:
            app.kill()


def run(exe: Path) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="DYS-fr é ", ignore_cleanup_errors=True) as folder:
        env = clean_environment(Path(folder))
        report = {**headless(exe, env), **window(exe, env)}
        window(exe, env)                    # Edge does more things when its profile already exists
        return report


def main() -> None:
    target = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else sys.exit(__doc__)
    print(json.dumps(run(target if target.suffix.lower() == ".exe" else target / "DYS-fr.exe")))


if __name__ == "__main__":
    main()
