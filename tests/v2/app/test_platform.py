"""Single instance and no orphans, with a small program that behaves like DYS-fr: it owns two children."""
import ctypes
import os
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from dysfr.platform.instance import MUTEX, SingleInstance

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")
PROGRAM = """
import subprocess, sys, threading, time
from dysfr.platform.instance import SingleInstance
from dysfr.platform.job import tie_children
instance = SingleInstance()
if not instance.first:
    instance.ask_first_to_focus()
    sys.exit(3)
tie_children()
children = [subprocess.Popen([sys.executable, "-S", "-c", "import time; time.sleep(120)"]) for _ in range(2)]
print(*(c.pid for c in children), flush=True)
time.sleep(float(sys.argv[1]))                      # still starting: nobody listens yet
instance.on_focus_request(lambda: print("focus", flush=True))
print("ready", flush=True)
sys.stdin.readline()                                # the user closes the window
instance.release()
print("released", flush=True)
sys.stdin.readline()
"""


def alive(pid: int) -> bool:
    kernel = ctypes.WinDLL("kernel32")
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return False
    code = ctypes.c_ulong()
    kernel.GetExitCodeProcess(handle, ctypes.byref(code))
    kernel.CloseHandle(handle)
    return code.value == 259


class Program:
    def __init__(self, name: str, startup_s: float = 0) -> None:
        self.process = subprocess.Popen([sys.executable, "-S", "-c", PROGRAM, str(startup_s)], text=True,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "DYSFR_INSTANCE": name})
        line = self.read()
        self.children = [int(pid) for pid in line.split()]

    def read(self) -> str:
        return self.process.stdout.readline().strip()

    def press(self) -> None:
        self.process.stdin.write("\n")
        self.process.stdin.flush()

    def gone(self) -> bool:
        """The program and its children end by themselves in a few seconds."""
        self.process.wait(10)
        end = time.time() + 10
        while time.time() < end and any(map(alive, self.children)):
            time.sleep(0.05)
        return not any(map(alive, self.children))


def fresh() -> str:
    return f"DYS-fr-test-{uuid.uuid4().hex}"


def cycle(number: int) -> bool:
    """One in six ends killed, the rest closes normally."""
    program = Program(fresh())
    assert program.read() == "ready"
    if number % 6 == 0:
        program.process.kill()
    else:
        program.press()
        program.press()
    return program.gone()


def test_thirty_cycles_leave_no_orphans():
    with ThreadPoolExecutor(6) as pool:
        assert all(pool.map(cycle, range(30)))


def test_the_second_program_wakes_the_first_even_while_it_starts():
    name = fresh()
    first = Program(name, startup_s=1.5)
    second = Program(name)                          # a double click during start-up
    assert second.process.wait(10) == 3 and second.children == []
    assert {first.read(), first.read()} == {"ready", "focus"}
    assert Program(name).process.wait(10) == 3
    assert first.read() == "focus"
    # It is closing: whoever opens DYS-fr now gets a window of their own.
    first.press()
    assert first.read() == "released"
    third = Program(name)
    assert third.children
    for program in (first, third):
        program.process.kill()
        assert program.gone()


def test_the_installer_waits_for_the_same_mutex():
    script = (ROOT / "packaging/v2/windows/installer.iss").read_text(encoding="utf-8")
    assert f'#define MutexName "{MUTEX}"' in script


def test_two_objects_with_the_same_name_in_one_process():
    name = fresh()
    one, two = SingleInstance(name), SingleInstance(name)
    assert one.first and not two.first
    two.release()
    one.release()
    one.release()
    assert SingleInstance(name).first
