"""The parts of smoke_test_v2.py that decide whether it tells the truth."""
import importlib.util
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "packaging" / "v2" / "windows" / "smoke_test_v2.py"
spec = importlib.util.spec_from_file_location("dysfr_smoke", SCRIPT)
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)
pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")

NETSTAT = """
  Proto  Local Address          Foreign Address        State           PID
  TCP    127.0.0.1:5000         127.0.0.1:5001         ESTABLISHED     10
  TCP    192.168.1.5:5002       52.123.242.137:443     ESTABLISHED     10
  TCP    192.168.1.5:5003       8.8.8.8:443            ESTABLISHED     99
  TCP    0.0.0.0:6000           0.0.0.0:0              LISTENING       10
  TCP    [::1]:5004             [::1]:5005             ESTABLISHED     10
  TCP    [2a01::5]:5006         [2603:1026::1]:443     SYN_SENT        10
"""


def test_only_outside_connections_of_the_program_count(monkeypatch):
    monkeypatch.setattr(smoke.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, NETSTAT))
    assert smoke.outside_connections({10}) == {"52.123.242.137:443", "[2603:1026::1]:443"}


def test_real_netstat_is_understood():
    """Its headings are translated on a French or Spanish Windows; the rows are not."""
    with socket.create_server(("127.0.0.1", 0)) as server, socket.create_connection(server.getsockname()):
        assert smoke.outside_connections({os.getpid()}) == set()


def test_the_libraries_of_a_process_are_seen():
    assert {"kernel32.dll", f"python{sys.version_info[0]}{sys.version_info[1]}.dll"} <= smoke.libraries(os.getpid())
    assert "oneauth.dll" not in smoke.libraries(os.getpid())


def test_the_tree_includes_grandchildren():
    code = "import subprocess, sys; subprocess.run([sys.executable, '-S', '-c', 'input()'])"
    parent = subprocess.Popen([sys.executable, "-S", "-c", code], stdin=subprocess.PIPE)
    try:
        smoke.wait_for(lambda: len(smoke.tree(parent.pid)) >= 2, 10, "no child")
    finally:
        parent.stdin.close()
        parent.wait(10)
    smoke.wait_for(lambda: not smoke.tree(parent.pid), 5, "still there")


def test_nothing_of_this_machine_helps_the_program(monkeypatch, tmp_path):
    monkeypatch.setenv("PYTHONPATH", "x")
    monkeypatch.setenv("JAVA_HOME", "x")
    monkeypatch.setenv("DYSFR_ASSETS", "x")
    env = smoke.clean_environment(tmp_path)
    assert not {"PYTHONPATH", "JAVA_HOME", "DYSFR_ASSETS"} & env.keys()
    assert env["LOCALAPPDATA"] == str(tmp_path) and "java" not in env["PATH"].lower()
    assert env["DYSFR_INSTANCE"] != "DYS-fr-2"
