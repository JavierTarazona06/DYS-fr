"""What the audit says it did not find, it would have found."""
import base64
import os
import socket
import subprocess
import sys
import time

import pytest

if os.name != "nt":
    pytest.skip("Windows", allow_module_level=True)

from bench import audit, sockets                    # noqa: E402


@pytest.mark.parametrize("hide", [
    str.encode, lambda t: t.upper().encode(), lambda t: t.encode("utf-16-le"), lambda t: t.encode("utf-16-be"),
    *[lambda t, n=n: base64.b64encode(b"abc"[:n] + t.encode() + b" fin") for n in range(4)]])
def test_the_word_is_found_however_it_was_written(tmp_path, hide):
    word = audit.new_word()
    (tmp_path / "sous dossier é").mkdir()
    (tmp_path / "sous dossier é" / "x.log").write_bytes(b"\0\1" + hide(word) + b"\0")
    (tmp_path / "other").write_bytes(hide(audit.new_word()))
    found, read, closed = audit.files_with(word, [tmp_path])
    assert [os.path.basename(f) for f in found] == ["x.log"] and (read, closed) == (2, [])


def test_only_what_was_written_during_the_audit_counts(tmp_path):
    (tmp_path / "old").write_bytes(b"zqword")
    os.utime(tmp_path / "old", (1, 1))
    assert audit.files_with("zqword", [tmp_path], time.time() - 60) == ([], 0, [])


def test_a_connection_of_a_child_is_seen_even_if_it_closes_at_once():
    """To the network address of this same computer: nothing leaves it."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("10.255.255.255", 1))            # UDP: chooses the address, sends nothing
        except OSError:
            pytest.skip("this computer has no network")
        me = probe.getsockname()[0]
    with socket.socket() as server:
        server.bind((me, 0))
        server.listen()
        port, watch = server.getsockname()[1], sockets.Watch(os.getpid())
        code = f"import socket; socket.create_connection(('{me}', {port})).close()"
        child = subprocess.Popen([sys.executable, "-c", code])
        child.wait(20)
        seen = watch.stop()["outside"]
    assert f"{me}:{port}" in {row["to"] for row in seen}
