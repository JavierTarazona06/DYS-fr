"""Time and memory of the whole application, measured from outside, next to the goals of the plan (2.4).

    python -m bench.perf                                the code of this folder, without a window
    python -m bench.perf --app <DYS-fr.exe> --window    a built or installed program
    python -m bench.perf --app <DYS-fr.exe> --openings 5    only the start, several times, as a person sees it
    python -m bench.perf --quick                        a few texts, to see that it works

The program is a real one, started with `--headless`: the time of a text goes from sending it to receiving
its result. Memory is that of the program and all its children (Java included). Other work on the machine
changes the numbers: take `board.py lock --name bench` first.
"""
from __future__ import annotations

import argparse
import ctypes
import importlib.util
import json
import math
import os
import platform
import queue
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes
from pathlib import Path
from typing import Any, Iterable, Sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

from bench.run import load                                # noqa: E402

_spec = importlib.util.spec_from_file_location("dysfr_smoke", ROOT / "packaging/v2/windows/smoke_test_v2.py")
smoke = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(smoke)

MB = 2 ** 20
#: name in the plan -> (where the value is, unit, limit to publish, objective)
GOALS = {
    "Ventana lista para escribir": (("window", "ready_s"), "s", 3, 1.5),
    "1–2 frases en caliente, p95": (("latency", "frase", "p95_ms"), "ms", 1000, 400),
    "Página de ~300 palabras, mediana": (("latency", "pagina", "p50_ms"), "ms", 2000, 1000),
    "De abrir a la primera corrección": (("start", "first_result_s"), "s", 12, 6),
    "Procesos vivos al cerrar": (("processes_left",), "", 0, 0),
}


# --- What to correct -----------------------------------------------------------------------------

def samples(quick: bool = False) -> dict[str, list[str]]:
    """One or two sentences, a paragraph of ~100 words and a page of 300 to 380."""
    short = [case["text"] for case in load("realista")]
    middle = [case["text"] for name in ("dev", "test") for case in load(name)]
    pages = [case["text"] for case in load("largos")]
    paragraphs = [" ".join(middle[i:i + 5]) for i in range(0, len(middle), 5)]
    return ({"frase": short[:5], "parrafo": paragraphs[:2], "pagina": pages[:1]} if quick else
            {"frase": short[:60], "parrafo": paragraphs[:12], "pagina": pages * 3})


# --- One running program -------------------------------------------------------------------------

class App:
    """The program without a window, one correction at a time."""

    def __init__(self, command: Sequence[str], env: dict[str, str]) -> None:
        self.began = time.perf_counter()
        self.process = subprocess.Popen([*command, "--headless"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        text=True, encoding="utf-8", env=env)
        self.sent, self.lines = 0, queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        for line in self.process.stdout:
            self.lines.put((time.perf_counter(), json.loads(line)))
        self.lines.put((time.perf_counter(), None))

    def correct(self, text: str, timeout_s: float = 90) -> tuple[float, str]:
        """(seconds until the first stage answers, its status)"""
        self.sent += 1
        request = {"request_id": f"p{self.sent}", "revision": self.sent, "text": text, "level": "equilibre"}
        began = time.perf_counter()
        self.process.stdin.write(json.dumps({"id": self.sent, "call": "correct", "args": [request]}) + "\n")
        self.process.stdin.flush()
        while True:
            at, message = self.lines.get(timeout=timeout_s)
            if message is None:
                raise RuntimeError(f"the program ended with code {self.process.wait(10)}")
            result = message.get("event", {}).get("result")
            if result and result["request_id"] == request["request_id"] and result["stage"] == "base":
                return at - began, result["status"]

    def close(self) -> int:
        """Processes still alive 10 s after closing."""
        family = smoke.tree(self.process.pid)
        self.process.stdin.close()
        self.process.wait(30)
        end = time.monotonic() + 10
        while (left := family.keys() & smoke.processes().keys()) and time.monotonic() < end:
            time.sleep(0.05)
        return len(left)


# --- Memory --------------------------------------------------------------------------------------

def memory(pid: int) -> tuple[int, int] | None:
    """(resident, private) bytes of a process, or None if it is gone."""
    class Counters(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD),
                    *((name, ctypes.c_size_t) for name in ("peak", "resident", "a", "b", "c", "d", "page", "peak_page", "private"))]

    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x1000, False, pid)                 # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    counters = Counters(size=ctypes.sizeof(Counters))
    known = kernel.K32GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.size)
    kernel.CloseHandle(handle)
    return (counters.resident, counters.private) if known else None


class Watch:
    """Follows the memory of a process and its descendants until `stop`."""

    def __init__(self, pid: int, every_s: float = 0.25) -> None:
        self.pid, self.every_s, self.rows, self._stop = pid, every_s, [], threading.Event()
        self._thread = threading.Thread(target=self._follow, daemon=True)
        self._thread.start()

    def now(self) -> dict[str, tuple[int, int]]:
        found = {f"{name} {pid}": memory(pid) for pid, name in smoke.tree(self.pid).items()}
        return {name: value for name, value in found.items() if value}

    def _follow(self) -> None:
        while not self._stop.wait(self.every_s):
            self.rows.append(self.now())

    def stop(self) -> dict[str, Any]:
        last = self.now()
        self._stop.set()
        self._thread.join(10)
        return summary([*self.rows, last], last)


def summary(rows: Iterable[dict[str, tuple[int, int]]], last: dict[str, tuple[int, int]]) -> dict[str, Any]:
    """Peaks of the sums, not sums of the peaks. Resident counts shared pages once per process."""
    totals = [tuple(sum(v[i] for v in row.values()) for i in (0, 1)) for row in rows]
    return {"peak_resident": round(max(t[0] for t in totals) / MB), "peak_private": round(max(t[1] for t in totals) / MB),
            "end_resident": round(sum(v[0] for v in last.values()) / MB),
            "end_private": round(sum(v[1] for v in last.values()) / MB),
            "end_by_process": sorted(([name.rsplit(" ", 1)[0], round(v[0] / MB), round(v[1] / MB)] for name, v in last.items()),
                                     key=lambda row: -row[1])}


# --- Opening the window ----------------------------------------------------------------------------

def opening(exe: Path, env: dict[str, str]) -> dict[str, float]:
    """One start seen from outside: the window, the page ready to type, the first correction.

    The text is sent as soon as the page takes it, so the last one includes the whole start of Java.
    Lighter than the smoke test, which looks at the connections of every process meanwhile.
    """
    port, began = smoke.free_port(), time.perf_counter()
    since = lambda: round(time.perf_counter() - began, 2)
    app = subprocess.Popen([str(exe)], env={**env, "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS": f"--remote-debugging-port={port}"})
    try:
        handle = smoke.wait_for(lambda: smoke.window_of(app.pid), 60, "no window")
        out, page = {"shown_s": since()}, smoke.Page(port)
        smoke.wait_for(lambda: page.js("document.documentElement?.dataset.ready"), 30, "the page did not start")
        out["ready_s"] = since()
        page.js(f"""{{ const editor = document.getElementById('editor'); editor.value = {json.dumps(smoke.TEXT)};
            editor.dispatchEvent(new Event('input', {{bubbles: true}})); document.getElementById('correct').click(); }}""")
        smoke.wait_for(lambda: "suis" in page.js("document.getElementById('result').textContent"), 90, "no correction")
        out["first_result_s"] = since()
        family = smoke.tree(app.pid)
        smoke.user32.PostMessageW(wintypes.HWND(handle), 0x0010, 0, 0)          # WM_CLOSE
        app.wait(20)
        smoke.wait_for(lambda: not family.keys() & smoke.processes().keys(), 15, f"processes left: {family}")
        return out
    finally:
        if app.poll() is None:
            app.kill()


def openings(exe: Path, env: dict[str, str], times: int) -> dict[str, Any]:
    """Medians. They share one profile, like the starts of a real day; the first one creates it."""
    rows = [opening(exe, env) for _ in range(times)]
    return {**{name: round(statistics.median(row[name] for row in rows), 2) for name in rows[0]}, "each": rows}


# --- The report ----------------------------------------------------------------------------------

def percentile(values: Sequence[float], share: float) -> float:
    """Nearest rank: always a value that was really measured."""
    return sorted(values)[max(0, math.ceil(share * len(values)) - 1)]


def latency(app: App, texts: dict[str, list[str]]) -> dict[str, Any]:
    out = {}
    for size, group in texts.items():
        seconds, statuses = zip(*(app.correct(text) for text in group))
        ms = [1000 * s for s in seconds]
        out[size] = {"n": len(ms), "words": round(statistics.median(len(t.split()) for t in group)),
                     "p50_ms": round(statistics.median(ms)), "p95_ms": round(percentile(ms, 0.95)), "max_ms": round(max(ms)),
                     "failed": sum(s in ("failed", "partial") for s in statuses)}
    return out


def against_goals(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Every goal of 2.4 that this program can measure; `ok` is None when it was not measured."""
    rows = []
    for name, (path, unit, limit, target) in GOALS.items():
        value: Any = data
        for step in path:
            value = value.get(step) if isinstance(value, dict) else None
        rows.append({"goal": name, "value": value, "unit": unit, "limit": limit, "target": target,
                     "ok": None if value is None else value <= limit, "target_met": None if value is None else value <= target})
    return rows


def machine() -> dict[str, Any]:
    class Status(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("load", wintypes.DWORD),
                    *((name, ctypes.c_uint64) for name in ("total", "free", "a", "b", "c", "d", "e"))]

    status = Status(size=ctypes.sizeof(Status))
    ctypes.WinDLL("kernel32").GlobalMemoryStatusEx(ctypes.byref(status))
    return {"system": platform.platform(), "processor": platform.processor(), "threads": os.cpu_count(),
            "ram_gb": round(status.total / 2 ** 30, 1), "free_ram_gb": round(status.free / 2 ** 30, 1)}


def measure(command: Sequence[str], env: dict[str, str], *, quick: bool = False, window: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {"machine": machine()}
    texts = samples(quick)
    app = App(command, env)
    try:
        watch = Watch(app.process.pid)
        _, status = app.correct("Je sui contant de te voir.")
        data["start"] = {"first_result_s": round(time.perf_counter() - app.began, 2), "status": status}
        data["latency"] = latency(app, texts)
        data["memory_mb"] = watch.stop()
        data["processes_left"] = app.close()
    finally:
        if app.process.poll() is None:
            app.process.kill()
    if window:
        data["window"] = smoke.window(Path(command[0]), env)
    data["goals"] = against_goals(data)
    return data


def show_openings(data: dict[str, Any]) -> None:
    for row in data["each"]:
        print("  ventana {shown_s} s · lista {ready_s} s · primera corrección {first_result_s} s".format(**row))
    for name, key, limit in (("lista para escribir", "ready_s", 3), ("primera corrección", "first_result_s", 12)):
        print(f"  {'cumple' if data[key] <= limit else 'NO CUMPLE'}: {name}, mediana = {data[key]} s (límite {limit})")


def show(data: dict[str, Any]) -> None:
    print(f"primera corrección {data['start']['first_result_s']} s ({data['start']['status']})")
    for size, row in data["latency"].items():
        print(f"{size}: {row['n']} textos de {row['words']} palabras · p50 {row['p50_ms']} ms · p95 {row['p95_ms']} ms · "
              f"máx {row['max_ms']} ms · fallos {row['failed']}")
    ram = data["memory_mb"]
    print(f"RAM de todo el árbol: máximo {ram['peak_resident']} MB (privada {ram['peak_private']}) · al final {ram['end_resident']} MB")
    for row in data["goals"]:
        mark = {None: "sin medir", True: "cumple", False: "NO CUMPLE"}[row["ok"]]
        print(f"  {mark}: {row['goal']} = {row['value']} {row['unit']} (límite {row['limit']}, objetivo {row['target']})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m bench.perf", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--app", type=Path, help="DYS-fr.exe; by default, the code of this folder")
    parser.add_argument("--window", action="store_true", help="also open the window (needs --app)")
    parser.add_argument("--openings", type=int, metavar="N", help="only open the window N times (needs --app)")
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if (args.window or args.openings) and not args.app:
        parser.error("--window and --openings need --app")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="DYS-fr perf ", ignore_cleanup_errors=True) as folder:
        env = smoke.clean_environment(Path(folder))
        command = [str(args.app)] if args.app else [sys.executable, "-m", "dysfr"]
        if not args.app:                                # the code needs its Java and LanguageTool from outside
            env |= {k: v for k, v in os.environ.items() if k.startswith("DYSFR_")} | {"PYTHONPATH": str(ROOT / "src")}
        data = {"app": "installed" if args.app else "source"}
        if args.openings:
            data |= {"machine": machine(), "openings": openings(args.app, env, args.openings)}
        else:
            data |= measure(command, env, quick=args.quick, window=args.window)
    show_openings(data["openings"]) if args.openings else show(data)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    if args.openings:
        return 0
    broken = data["start"]["status"] == "failed" or any(row["failed"] for row in data["latency"].values())
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
