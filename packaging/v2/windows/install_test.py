"""Installs, upgrades and removes a TEST build, and checks that nothing else is touched.

    python packaging/v2/windows/install_test.py [dist/v2/DYS-fr-prueba-…-Setup.exe [the AI model, a .gguf]]

It refuses any installer that is not a test build: those share their AppId with the user's DYS-fr.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import winreg
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
import smoke_test_v2 as smoke  # noqa: E402

PLACE = build.BUILD / "Installation d'Éléonore"      # accents, a space and an apostrophe
APP = PLACE / "DYS-fr"
TEST_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{B7C1D8E2-52B4-4B0B-9C0E-6B2F1D3A7E11}_is1"
OLD_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{8EFBD1E9-CC98-4D95-8C98-D0C7F0A0E6E8}_is1"
# The data folder of a test build. Never the user's: see DataFolder in installer.iss.
DATA = Path(os.environ["LOCALAPPDATA"]) / "DYS-fr prueba"
QUIET = ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART")


def key_exists(root, name: str) -> bool:
    try:
        winreg.CloseKey(winreg.OpenKey(root, name, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY))
        return True
    except OSError:
        return False


def snapshot(folder: Path) -> dict[str, tuple[int, int]]:
    """Every file with its size and date."""
    return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in folder.rglob("*") if p.is_file()}


def install(setup: Path) -> float:
    began, log = time.perf_counter(), PLACE / "setup.log"
    subprocess.run([str(setup), *QUIET, "/CURRENTUSER", f"/DIR={APP}", f"/LOG={log}"], check=True, timeout=300)
    text = log.read_text(encoding="utf-8", errors="replace")
    assert "User privileges: None" in text or "Administrative install mode: No" in text, "it was not a per-user install"
    assert "WebView2: present" in text
    assert ("Version 0.1 found" in text) == key_exists(winreg.HKEY_LOCAL_MACHINE, OLD_KEY), "0.1 was not detected"
    return round(time.perf_counter() - began, 1)


def uninstall(*options: str) -> float:
    began = time.perf_counter()
    subprocess.run([str(APP / "unins000.exe"), *QUIET, *options], check=True, timeout=300)
    # The uninstaller copies itself to %TEMP% and ends there, after removing the program.
    working = lambda: any(name.lower().startswith(("_unins", "_iu")) for _, name in smoke.processes().values())
    smoke.wait_for(lambda: not (APP / "unins000.exe").exists() and not key_exists(winreg.HKEY_CURRENT_USER, TEST_KEY)
                   and not working(), 60, "the uninstaller did not finish")
    return round(time.perf_counter() - began, 1)


def main() -> None:
    if DATA.exists():
        sys.exit(f"Somebody uses a test build: {DATA} has its settings, and maybe its AI model. Move it away first.")
    try:
        check()
    finally:
        # A failed check must not leave the test build installed, nor what it wrote.
        if (APP / "unins000.exe").is_file():
            uninstall()
        shutil.rmtree(DATA, ignore_errors=True)


def check() -> None:
    setup = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else build.DIST / f"DYS-fr-prueba-{build.version()}-Setup.exe"
    if "prueba" not in setup.name:
        sys.exit("Only test builds: `build.py installer --test`.")
    if key_exists(winreg.HKEY_CURRENT_USER, TEST_KEY):
        sys.exit("A test build is already installed somewhere else: remove it first.")
    old_folder = Path(os.environ["ProgramFiles"]) / "DYS-fr"
    old_data = Path(os.environ["LOCALAPPDATA"]) / "DYS-fr"
    others = lambda: (key_exists(winreg.HKEY_LOCAL_MACHINE, OLD_KEY), snapshot(old_folder), snapshot(old_data))
    before = others()

    shutil.rmtree(PLACE, ignore_errors=True)
    (APP / "_internal").mkdir(parents=True)
    # Somebody else's files, in the folder the user chose.
    witnesses = {APP / "mémoire de stage.docx": "à moi", APP / "_internal" / "notes.txt": "aussi"}
    for path, text in witnesses.items():
        path.write_text(text, encoding="utf-8")
    kept = lambda: all(p.is_file() and p.read_text(encoding="utf-8") == t for p, t in witnesses.items())
    report: dict = {"setup_MiB": round(setup.stat().st_size / 2**20, 1)}

    report["install_s"] = install(setup)
    assert kept(), "the installation touched somebody else's files"
    report["installed_MiB"] = round(sum(s for s, _ in snapshot(APP).values()) / 2**20, 1)
    report.update(smoke.run(APP / "DYS-fr.exe", Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None))

    # An upgrade: a file of the old version, on its list, that the new one no longer has.
    stale = APP / "_internal" / "retired" / "old.pyd"
    stale.parent.mkdir()
    stale.write_text("x")
    listing = APP / build.FILE_LIST
    listing.write_text(listing.read_text(encoding="ascii") + "_internal\\retired\\old.pyd\n..\\setup.log\n", encoding="ascii")
    report["upgrade_s"] = install(setup)
    assert not stale.parent.exists(), "the upgrade left a file of the previous version"
    assert (PLACE / "setup.log").is_file(), "the upgrade followed a path outside its folder"
    assert kept(), "the upgrade touched somebody else's files"

    for name in ("models/big.gguf", "settings.json", "logs/app.log", "webview/cache"):
        (DATA / name).parent.mkdir(parents=True, exist_ok=True)
        (DATA / name).write_text("x")
    report["uninstall_s"] = uninstall()
    data = {p.relative_to(DATA).as_posix() for p in DATA.rglob("*") if p.is_file()}
    assert data == {"models/big.gguf", "settings.json"}, f"wrong data kept: {data}"
    left = {p for p in APP.rglob("*") if p.is_file()}
    assert left == set(witnesses) and kept(), f"left after removing it: {left ^ set(witnesses)}"
    install(setup)
    uninstall("/PURGEDATA")
    assert not DATA.exists(), "/PURGEDATA left data behind"
    assert kept() and others() == before, "somebody else's files, the installed 0.1 or its data changed"
    shutil.rmtree(PLACE)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
