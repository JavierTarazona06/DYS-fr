"""Checks a built or installed DYS-fr 2. Standard library only.

    python packaging/v2/windows/smoke_test_v2.py <folder or DYS-fr.exe> [the AI model, a .gguf]

1. Without a window: correct a sentence, end with code 0.
2. With the window, twice with the same profile: correct a sentence with the real page and close it with WM_CLOSE;
   no process is left, nobody connected outside this computer and the sign-in of Edge was not loaded.
3. With the model, once more: the AI is off at first, turns on from the settings, improves the correction, and
   off gives the memory back; the text is in no file.
"""
from __future__ import annotations

import base64
import ctypes
import json
import os
import queue
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from contextlib import contextmanager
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


def memory(pids) -> float:
    """GB in use by those processes together."""
    class Counters(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD), ("peak", ctypes.c_size_t), ("now", ctypes.c_size_t),
                    ("rest", ctypes.c_size_t * 6)]

    kernel, total = ctypes.WinDLL("kernel32"), 0
    kernel.OpenProcess.restype, kernel.OpenProcess.argtypes = wintypes.HANDLE, [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    for pid in pids:
        handle, counters = kernel.OpenProcess(0x1000, False, pid), Counters(size=ctypes.sizeof(Counters))
        if handle:
            if kernel.K32GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.size):
                total += counters.now
            kernel.CloseHandle(handle)
    return total / 1e9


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


STATUS = "document.getElementById('status').textContent"
RESULT = "document.getElementById('result').textContent"
REVIEW = "document.getElementById('review').textContent"


def correct(page: Page, text: str) -> None:
    page.js(f"""{{ const editor = document.getElementById('editor');
        editor.value = {json.dumps(text)}; editor.dispatchEvent(new Event('input', {{bubbles: true}}));
        document.getElementById('correct').click(); }}""")


@contextmanager
def opened(exe: Path, env: dict[str, str]):
    """The window, ready to write. On the way out it is closed, and nothing may stay or have connected outside."""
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
        report = {"window_s": round(time.perf_counter() - began, 2)}
        page = Page(port)
        wait_for(lambda: page.js("document.documentElement?.dataset.ready"), 20, "the page did not start")
        report["ready_s"] = round(time.perf_counter() - began, 2)
        try:
            yield app, page, began, report
        except AssertionError as error:
            raise AssertionError(f"{error}; it says: {page.js(STATUS)!r}; processes: {sorted(tree(app.pid).values())}") from None
        time.sleep(1.5)                                             # catch late connections too
        watching.set()
        watcher.join(10)
        family = tree(app.pid)
        report["processes"] = len(family)
        signing_in = [pid for pid, name in family.items() if "webview" in name.lower() and "oneauth.dll" in libraries(pid)]
        user32.PostMessageW(wintypes.HWND(handle), 0x0010, 0, 0)    # WM_CLOSE
        app.wait(20)
        wait_for(lambda: not family.keys() & processes().keys(), 10, f"processes left: {family}")
        assert not outside, f"connections outside this computer: {outside}"
        assert not signing_in, "Edge loaded its sign-in, which connects on its own: look at OFFLINE in window.py"
    finally:
        watching.set()
        if app.poll() is None:
            app.kill()


def window(exe: Path, env: dict[str, str]) -> dict[str, object]:
    with opened(exe, env) as (_, page, began, report):
        correct(page, TEXT)
        wait_for(lambda: "suis" in page.js(RESULT), 60, "the window did not correct «sui»")
        report["window_first_result_s"] = round(time.perf_counter() - began, 2)
    return report


def with_ai(exe: Path, env: dict[str, str], model: Path) -> dict[str, object]:
    """The model is put where the download would leave it: the download itself has its own tests."""
    mark = exe.with_name("data-folder.txt")
    data = Path(env["LOCALAPPDATA"]) / (mark.read_text(encoding="utf-8").strip() if mark.is_file() else "DYS-fr")
    (data / "models").mkdir(parents=True, exist_ok=True)
    try:
        os.link(model, data / "models" / model.name)
    except OSError:                                                 # another disk
        shutil.copyfile(model, data / "models" / model.name)
    secret = "zy" + secrets.token_hex(5)
    box, note = "document.querySelector('#ai-on input')", "document.getElementById('ai-note').textContent"
    with opened(exe, env) as (app, page, _, report):
        page.js("document.getElementById('settings').click()")
        wait_for(lambda: page.js("document.getElementById('ai-on').checkVisibility()"), 10, "the AI is not offered")
        assert page.js(box + ".checked") is False, "the AI was on without asking"
        off, began = memory(tree(app.pid)), time.perf_counter()
        page.js(box + ".click()")
        wait_for(lambda: "llama-server.exe" in tree(app.pid).values() and page.js(note).startswith("L’IA est prête"), 60, "the AI did not start")
        report["ai_ready_s"] = round(time.perf_counter() - began, 2)
        page.js("document.getElementById('close').click()")
        began = time.perf_counter()
        correct(page, f"On ira a pié. Ma voisine et tré gentil avec nous. Mon code est {secret}.")
        wait_for(lambda: "très" in page.js(RESULT), 30, "no first correction")
        report["ai_first_result_s"] = round(time.perf_counter() - began, 2)
        wait_for(lambda: page.js(REVIEW).startswith("L’IA a fini"), 60, "the AI did not finish")
        report["ai_done_s"] = round(time.perf_counter() - began, 2)
        said = page.js(RESULT)
        assert "à pied" in said and "gentille" in said and secret in said, f"the AI improved nothing: {said}"
        on = memory(tree(app.pid))
        page.js("document.getElementById('settings').click()")
        page.js(box + ".click()")
        wait_for(lambda: "llama-server.exe" not in tree(app.pid).values(), 10, "off did not stop the AI")
        report.update(memory_off_GB=round(off, 2), memory_on_GB=round(on, 2), memory_off_again_GB=round(memory(tree(app.pid)), 2))
    for path in Path(env["LOCALAPPDATA"]).rglob("*"):
        if path.is_file() and path.suffix != ".gguf":
            content = path.read_bytes()
            assert secret.encode() not in content and secret.encode("utf-16-le") not in content, f"the text is in {path}"
    return report


def run(exe: Path, model: Path | None = None) -> dict[str, object]:
    # Beside the model, so that a link is enough and 3 GB are not copied.
    with tempfile.TemporaryDirectory(prefix="DYS-fr é ", ignore_cleanup_errors=True, dir=model and model.parent) as folder:
        env = clean_environment(Path(folder))
        report = {**headless(exe, env), **window(exe, env)}
        window(exe, env)                    # Edge does more things when its profile already exists
        return {**report, "ai": with_ai(exe, env, model)} if model else report


def main() -> None:
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    target, model = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve() if len(sys.argv) == 3 else None
    print(json.dumps(run(target if target.suffix.lower() == ".exe" else target / "DYS-fr.exe", model)))


if __name__ == "__main__":
    main()
