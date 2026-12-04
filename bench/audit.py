"""Audit of the installer: size, times, processes, connections and what stays on the disk (E2).

    python -m bench.audit <DYS-fr-prueba-…-Setup.exe> [--out bench/results/e2/installed.json]
    python -m bench.audit --app <DYS-fr.exe>          only privacy, over a program already unpacked

It installs a TEST build (another product than the user's DYS-fr), measures it and removes it. For privacy it
writes a sentence with a word that exists nowhere else, corrects it, and then looks for that word in every
file the program could have written. Take `board.py lock --name bench` first.

What it cannot see: the page file of Windows, compressed files, and UDP.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import random
import subprocess
import sys
import tempfile
import time
import winreg
from ctypes import byref, sizeof, windll, wintypes
from pathlib import Path
from typing import Any, Callable, Iterator

from bench import perf, sockets
from bench.perf import ROOT, smoke

LONG_S = 190            # with a profile already used, Edge called Microsoft in 3 s; once, with a new one, in 74 s (ADR-001)


def new_word() -> str:
    """Letters only, so that it is one word for the program too."""
    return "zq" + "".join(random.choices("bcdfghjklmnpqrstvwxz", k=14))


def forms_of(word: str) -> list[bytes]:
    """The ways the word may be in a file. In base64, the letters that do not depend on what comes before."""
    raw = word.encode()
    forms = [raw, word.encode("utf-16-le"), word.encode("utf-16-be")]
    for shift in range(3):
        coded = base64.b64encode(b"\0" * shift + raw)
        forms.append(coded[4 if shift else 0:-4])
    return forms


def files_with(word: str, folders: list[Path], since: float = 0) -> tuple[list[str], int, list[str]]:
    """(files that hold the word, files read, files that could not be read). `since`: only what was written after."""
    forms, found, read, closed = forms_of(word), [], 0, []
    for folder in folders:
        for path in _files(folder):
            try:
                if path.stat().st_mtime < since:
                    continue
                data = path.read_bytes()
            except FileNotFoundError:
                continue
            except OSError:                             # another program has it open
                closed.append(str(path))
                continue
            read += 1
            # Only the plain forms may change their case: base64 is another text in small letters.
            low = data.lower()
            if any(f in low for f in forms[:3]) or any(f in data for f in forms[3:]):
                found.append(str(path))
    return found, read, closed


def _files(folder: Path) -> Iterator[Path]:
    for base, _, names in os.walk(folder):              # os.walk skips what it may not open
        yield from (Path(base, name) for name in names)


def webview2() -> str:
    """Its version: it updates itself, and what keeps it offline depends on names inside it (ADR-001)."""
    product = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for root, where in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node"), (winreg.HKEY_CURRENT_USER, "Software")):
        try:
            with winreg.OpenKey(root, f"{where}\\{product}") as key:
                return winreg.QueryValueEx(key, "pv")[0]
        except OSError:
            continue
    return "?"


def elevated() -> bool:
    token, value, size = wintypes.HANDLE(), wintypes.DWORD(), wintypes.DWORD()
    windll.kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    windll.advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID]
    windll.advapi32.GetTokenInformation.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.LPVOID]
    windll.advapi32.OpenProcessToken(windll.kernel32.GetCurrentProcess(), 8, byref(token))
    windll.advapi32.GetTokenInformation(token, 20, byref(value), sizeof(value), byref(size))        # TokenElevation
    windll.kernel32.CloseHandle(token)
    return bool(value.value)


def in_the_window(exe: Path, env: dict[str, str], text: str, sign: str, end: Callable[[subprocess.Popen], None],
                  watched_s: float) -> dict[str, Any]:
    """Correct `text` with the real page, wait, and `end` it. Counts connections and what is left alive."""
    port = smoke.free_port()
    app = subprocess.Popen([str(exe)], env={**env, "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS": f"--remote-debugging-port={port}"})
    watch = sockets.Watch(app.pid)
    try:
        began = time.perf_counter()
        smoke.wait_for(lambda: smoke.window_of(app.pid), 30, "no window")
        page = smoke.Page(port)
        smoke.wait_for(lambda: page.js("document.documentElement?.dataset.ready"), 30, "the page did not start")
        page.js(f"""{{ const editor = document.getElementById('editor');
            editor.value = {json.dumps(text)}; editor.dispatchEvent(new Event('input', {{bubbles: true}}));
            document.getElementById('correct').click(); }}""")
        shown = "document.getElementById('result').textContent"
        smoke.wait_for(lambda: sign in page.js(shown), 60, f"the window did not write «{sign}»")
        time.sleep(max(0.0, watched_s - (time.perf_counter() - began)))
        family = smoke.tree(app.pid)
        signed = any("oneauth.dll" in smoke.libraries(pid) for pid, name in family.items() if "webview" in name.lower())
        end(app)
        app.wait(30)
        gone = time.perf_counter()
        while (left := family.keys() & smoke.processes().keys()) and time.perf_counter() - gone < 15:
            time.sleep(0.05)
        return {"processes": len(family), "oneauth": signed, "left": len(left), "gone_s": round(time.perf_counter() - gone, 1),
                **watch.stop()}
    finally:
        watch.stop()
        if app.poll() is None:
            app.kill()


def close(app: subprocess.Popen) -> None:
    smoke.user32.PostMessageW(wintypes.HWND(smoke.window_of(app.pid)), 0x0010, 0, 0)        # WM_CLOSE


def privacy(exe: Path, long_s: float = LONG_S) -> dict[str, Any]:
    word, started = new_word(), time.time() - 2
    text = f"👋 Je sui contant de voir {word} demin. Il fesait froi hier et {word} est venu."
    real = Path(os.environ["LOCALAPPDATA"])
    with tempfile.TemporaryDirectory(prefix="DYS-fr audit é ", ignore_cleanup_errors=True) as folder:
        own = Path(folder)
        (own / "temp").mkdir()
        env = {**smoke.clean_environment(own), "TEMP": str(own / "temp"), "TMP": str(own / "temp")}
        # One set of data for all of them: with a new profile Edge keeps quiet, and calls from the second start on.
        kill = subprocess.Popen.kill
        windows = {"first": (close, 12), "again": (close, 12), "killed": (kill, 12), "after": (close, 12), "long": (close, long_s)}
        out: dict[str, Any] = {"webview2": webview2(), "windows": {name: in_the_window(exe, env, text, "suis", *how) for name, how in windows.items()}}
        app = perf.App([str(exe)], env)
        out["headless"] = {"status": app.correct(text)[1], "left": app.close()}
        new = [own, Path(tempfile.gettempdir()), real / "CrashDumps", *real.glob("DYS-fr*")]
        # The control: a scan that finds nothing proves something only if it finds what is there.
        for name, data in {"a": word.upper().encode("utf-16-le"), "b": base64.b64encode(f"x {text}".encode())}.items():
            (own / name).write_bytes(data)
        control, *_ = files_with(word, [own], started)
        (own / "a").unlink(), (own / "b").unlink()
        found, read, closed = files_with(word, new, started)
        inside, program, shut = files_with(word, [exe.parent])
        ours = [path for path in closed + shut if path.startswith((folder, str(exe.parent), str(real / "DYS-fr")))]
        out["disk"] = {"found": found + inside, "read": read + program, "control": len(control),
                       "not_read": {"of_dysfr": ours, "of_other_programs": len(closed + shut) - len(ours)}}
        out["written"] = sorted({str(p.relative_to(own)).split(os.sep)[0] + "/" + p.suffix for p in _files(own)})
    parts = out["windows"].values()
    out["ok"] = (not out["disk"]["found"] and not out["disk"]["not_read"]["of_dysfr"] and out["disk"]["control"] == 2 and not any(p["outside"] or p["left"] or p["oneauth"] for p in parts)
                 and not out["headless"]["left"])
    return out


def audit(setup: Path, long_s: float, times: bool = True) -> dict[str, Any]:
    sys.path.insert(0, str(ROOT / "packaging/v2/windows"))
    import install_test as place
    if "prueba" not in setup.name or place.key_exists(place.winreg.HKEY_CURRENT_USER, place.TEST_KEY):
        sys.exit("Only a test build, and only if none is installed.")
    place.shutil.rmtree(place.PLACE, ignore_errors=True)
    place.APP.mkdir(parents=True)
    data: dict[str, Any] = {"setup": setup.name, "setup_mb": round(setup.stat().st_size / 1e6, 1), "elevated": elevated()}
    try:
        data["install_s"] = place.install(setup)
        exe = place.APP / "DYS-fr.exe"
        data["installed_mb"] = round(sum(p.stat().st_size for p in _files(place.APP)) / 1e6, 1)
        if times:
            with tempfile.TemporaryDirectory(prefix="DYS-fr perf ", ignore_cleanup_errors=True) as folder:
                env = smoke.clean_environment(Path(folder))
                data["openings"] = perf.openings(exe, env, 6)
                # Without its window: that one stops at the first connection, and an audit has to tell everything.
                data["perf"] = perf.measure([str(exe)], env) | {"window": data["openings"]}
                data["perf"]["goals"] = perf.against_goals(data["perf"])
        data["privacy"] = privacy(exe, long_s)
    finally:
        if (place.APP / "unins000.exe").is_file():
            data["uninstall_s"] = place.uninstall("/PURGEDATA")
    place.shutil.rmtree(place.PLACE, ignore_errors=True)
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m bench.audit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("setup", type=Path, nargs="?")
    parser.add_argument("--app", type=Path)
    parser.add_argument("--only-privacy", action="store_true", help="with an installer: no times")
    parser.add_argument("--long", type=float, default=LONG_S, metavar="S", help="seconds the last window stays open")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if bool(args.setup) == bool(args.app):
        parser.error("give an installer, or --app")
    sys.stdout.reconfigure(encoding="utf-8")
    data = audit(args.setup.resolve(), args.long, not args.only_privacy) if args.setup else {"privacy": privacy(args.app.resolve(), args.long)}
    if "perf" in data:
        perf.show_openings(data["openings"])
        perf.show(data["perf"])
    print(json.dumps({k: v for k, v in data.items() if k != "perf"}, ensure_ascii=False, indent=1))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0 if data["privacy"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
