"""Checks a built or installed DYS-fr 2. Standard library only.

    python packaging/v2/windows/smoke_test_v2.py <folder or DYS-fr.exe>

1. Without a window: correct a sentence, end with code 0.
2. With the window: it appears, WM_CLOSE closes it, and no process is left.
"""
from __future__ import annotations

import ctypes
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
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


def tree(root: int) -> dict[int, str]:
    """The process and its descendants."""
    everyone, inside = processes(), {root}
    while True:
        more = {pid for pid, (parent, _) in everyone.items() if parent in inside} - inside
        if not more:
            return {pid: everyone[pid][1] for pid in inside if pid in everyone}
        inside |= more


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


def clean_environment(folder: Path) -> dict[str, str]:
    """No Python, no Java and a throwaway profile: nothing of this machine may help or be touched."""
    windows = os.environ["SystemRoot"]
    keep = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "JAVA", "DYSFR"))}
    return {**keep, "PATH": f"{windows}\\System32;{windows}", "LOCALAPPDATA": str(folder), "APPDATA": str(folder)}


def headless(exe: Path, env: dict[str, str]) -> dict[str, float]:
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
    app.stdin.close()
    assert app.wait(20) == 0, f"exit code {app.returncode}"
    wait_for(lambda: not family.keys() & processes().keys(), 10, f"processes left: {family}")
    return {"first_result_s": round(first, 2)}


def window(exe: Path, env: dict[str, str]) -> dict[str, float]:
    began = time.perf_counter()
    app = subprocess.Popen([str(exe)], env=env)
    try:
        handle = wait_for(lambda: window_of(app.pid), 30, "no window")
        shown = time.perf_counter() - began
        wait_for(lambda: any("webview2" in n.lower() for n in tree(app.pid).values()), 20, "no WebView2")
        time.sleep(1.5)                                             # let the page load, as a person would
        family = tree(app.pid)
        user32.PostMessageW(wintypes.HWND(handle), 0x0010, 0, 0)    # WM_CLOSE
        app.wait(20)
        wait_for(lambda: not family.keys() & processes().keys(), 10, f"processes left: {family}")
        return {"window_s": round(shown, 2), "processes": len(family)}
    finally:
        if app.poll() is None:
            app.kill()


def main() -> None:
    target = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else sys.exit(__doc__)
    exe = target if target.suffix.lower() == ".exe" else target / "DYS-fr.exe"
    with tempfile.TemporaryDirectory(prefix="DYS-fr é ", ignore_cleanup_errors=True) as folder:
        env = clean_environment(Path(folder))
        report = {**headless(exe, env), **window(exe, env)}
    print(json.dumps(report))


if __name__ == "__main__":
    main()
