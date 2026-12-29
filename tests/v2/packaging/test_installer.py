"""What installer.iss promises. The slow test installs a test build and removes it."""
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

WINDOWS = Path(__file__).resolve().parents[3] / "packaging" / "v2" / "windows"
spec = importlib.util.spec_from_file_location("dysfr_build", WINDOWS / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
SCRIPT = (WINDOWS / "installer.iss").read_text(encoding="utf-8")
LOOK, SCREENS = ((WINDOWS / name).read_text(encoding="utf-8") for name in ("look.iss", "screens.iss"))
CODE = re.sub(r"\{(?!#|app|tmp|localappdata)[^}]*\}|^;.*$", "", SCRIPT, flags=re.M)
SETUP = build.DIST / f"DYS-fr-prueba-{build.version()}-Setup.exe"


def test_no_administrator_is_needed():
    assert "PrivilegesRequired=lowest" in SCRIPT and "PrivilegesRequiredOverridesAllowed=commandline" in SCRIPT


def test_the_application_folder_is_never_removed_whole():
    assert not re.search(r"^\[(Un)?[Ii]nstallDelete\]", CODE, re.M)
    for target in re.findall(r"DelTree\(([^,]+),", CODE):
        assert target.startswith("Data + '"), target


def test_the_uninstaller_finds_its_pictures():
    """They are read by name while the program removes itself: a missing one leaves the plain windows."""
    art = {p.name for p in (WINDOWS / "art").iterdir()}
    everywhere = {"city.png", "icons.png", "logo.png", "Lexend-Regular.ttf", "Lexend-Bold.ttf"}
    removal = {f"{name}.png" for name in re.findall(r"(?:RemovalWindow\(\d, |BuildRemoval\(\w+, \d, )'(\w+)'", SCREENS)}
    assert len(removal) == 4 and removal | everywhere <= art
    line = next(l for l in SCRIPT.splitlines() if 'DestDir: "{app}\\uninstall"' in l)
    left_out = set(re.search(r'Excludes: "([^"]+)"', line).group(1).split(","))
    assert not left_out & (removal | everywhere)


def test_the_windows_never_delete_nor_touch_the_registry():
    for text in (LOOK, SCREENS):
        assert not re.search(r"\b(DelTree|DeleteFile|RemoveDir|RegDelete\w+|RegWrite\w+|SaveString\w+)\(", text)


def test_a_test_build_is_another_product():
    test, real = SCRIPT.split("#ifdef TestBuild", 1)[1].split("#endif", 1)[0].split("#else")
    for name in ("Product", "ProductId", "DataFolder", "MutexName"):
        values = [re.search(rf'#define {name} "(.+)"', part).group(1) for part in (test, real)]
        assert values[0] != values[1], name
    assert "8EFBD1E9" not in test + real        # the AppId of 0.1 is only looked up, never reused


def test_a_test_build_keeps_its_data_apart():
    name = (WINDOWS / "test-data-folder.txt").read_text(encoding="utf-8").strip()
    assert f'#define DataFolder "{name}"' in SCRIPT and name != "DYS-fr"
    only_test = SCRIPT.split('Source: "test-data-folder.txt"')[0].rsplit("#ifdef", 1)[1]
    assert only_test.strip().startswith("TestBuild") and "#endif" not in only_test


def test_the_file_list_is_relative_and_includes_itself(tmp_path):
    (tmp_path / "_internal").mkdir()
    (tmp_path / "_internal" / "a.dll").write_text("x")
    build.write_file_list(tmp_path)
    build.write_file_list(tmp_path)
    assert (tmp_path / build.FILE_LIST).read_text().split() == ["_internal\\a.dll", build.FILE_LIST]
    (tmp_path / "é.txt").write_text("x")
    with pytest.raises(SystemExit):
        build.write_file_list(tmp_path)


@pytest.mark.slow
@pytest.mark.skipif(not SETUP.is_file(), reason="run build.py installer --test first")
def test_install_upgrade_and_remove():
    done = subprocess.run([sys.executable, "-X", "utf8", str(WINDOWS / "install_test.py"), str(SETUP)],
                          capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert done.returncode == 0, done.stderr[-3000:]
