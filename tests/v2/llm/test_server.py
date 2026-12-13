"""The supervisor of llama-server, against a small program that talks like it. No model is loaded."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from dysfr.contracts import EngineError
from dysfr.engines.llm import server as module
from dysfr.engines.llm.server import LlamaServer, physical_cores

# Behaviour through DYSFR_FAKE: no-gpu (dies with a GPU), die, dead (never starts); and through the question: slow, garbage, cut.
FAKE = r'''
import json, os, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
args, how = sys.argv[1:], os.environ.get("DYSFR_FAKE", "")
gpu = args[args.index("-ngl") + 1] != "0"
if how == "dead" or how == "no-gpu" and gpu: sys.exit(1)
class H(BaseHTTPRequestHandler):
    def do_GET(self): self.reply({"status": "ok"})
    def do_POST(self):
        if self.headers.get("Authorization") != "Bearer " + os.environ["LLAMA_API_KEY"]: return self.reply({}, 401)
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        asked = body["messages"][0]["content"]
        if asked == "slow": time.sleep(30)
        if how == "die" and gpu: os._exit(3)
        if asked == "garbage": return self.reply({"nothing": 1})
        self.reply({"choices": [{"finish_reason": "length" if asked == "cut" else "stop", "message": {"content": json.dumps({"args": args, "body": body})}}]})
    def reply(self, data, code=200):
        raw = json.dumps(data).encode(); self.send_response(code); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def log_message(self, *a): pass
ThreadingHTTPServer(("127.0.0.1", int(args[args.index("--port") + 1])), H).serve_forever()
'''
ASK = [{"role": "user", "content": "Bonjour."}]
#: In a virtual environment `sys.executable` only launches the real one: twice the wait, and another PID.
PYTHON = getattr(sys, "_base_executable", None) or sys.executable


@pytest.fixture
def make(tmp_path, monkeypatch):
    (tmp_path / "fake.py").write_text(FAKE, encoding="utf-8")
    (tmp_path / "modèle.gguf").write_bytes(b"GGUF")
    made = []

    def factory(how="", **options) -> LlamaServer:
        monkeypatch.setenv("DYSFR_FAKE", how)
        options = {"command": [PYTHON, "-I", "-S", str(tmp_path / "fake.py")], "spare_ram": 0, "start_timeout_s": 15, **options}
        made.append(LlamaServer(options.pop("model", tmp_path / "modèle.gguf"), **options))
        return made[-1]

    yield factory
    for server in made:
        server.close()


def alive(pid: int) -> bool:
    return str(pid) in subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout


def ask(server, timeout_s=10, words="Bonjour."):
    return json.loads(server.chat([{"role": "user", "content": words}], max_tokens=5, timeout_s=timeout_s))


def test_one_request_and_how_the_program_is_started(make):
    server = make()
    assert not server.running
    server.start()
    pid = server.pid
    server.start()
    assert server.pid == pid and server.device == "gpu"
    said = ask(server)
    args, body = said["args"], said["body"]
    assert args[args.index("--host") + 1] == "127.0.0.1" and args[args.index("-c") + 1] == "1024"
    assert args[args.index("-t") + 1] == str(physical_cores()) and "--offline" in args and "--no-webui" in args
    assert args[args.index("--cache-ram") + 1] == "0"
    assert body["temperature"] == 0 and body["cache_prompt"] is True and body["messages"] == ASK
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    server.close()
    server.close()
    assert not server.running and not alive(pid)
    with pytest.raises(EngineError):
        server.chat(ASK, max_tokens=5, timeout_s=5)


def test_other_programs_cannot_use_it_and_the_key_is_not_in_the_command_line(make):
    server = make()
    server.start()
    request = urllib.request.Request(f"http://127.0.0.1:{server._port}/v1/chat/completions", b"{}")
    with pytest.raises(urllib.error.HTTPError) as refused:
        urllib.request.urlopen(request, timeout=5)
    assert refused.value.code == 401 and server._key not in " ".join(ask(server)["args"])


def test_without_a_usable_graphics_card_it_runs_on_the_processor(make):
    server = make("no-gpu")
    args = ask(server)["args"]
    assert server.device == "cpu" and args[args.index("--device") + 1] == "none"
    server.unload()
    assert not server.running
    ask(server)                                 # comes back, straight to the processor
    assert server.device == "cpu" and server._devices == ["cpu"]


def test_a_driver_that_kills_the_server_is_not_used_again(make):
    server = make("die")
    with pytest.raises(EngineError):
        ask(server)
    assert ask(server) and server.device == "cpu"


def test_it_leaves_the_memory_when_nobody_uses_it(make):
    server = make(idle_s=0.3)
    server.start()
    end = time.monotonic() + 5
    while server.running and time.monotonic() < end:
        time.sleep(0.05)
    assert not server.running
    assert ask(server)["body"]


def test_too_slow_and_nonsense(make):
    server = make()
    server.start()
    for words in ("garbage", "cut"):
        with pytest.raises(EngineError):
            ask(server, words=words)
        assert server.running and server.device == "gpu"          # a bad answer is no reason to change
    began = time.monotonic()
    with pytest.raises(EngineError, match="too slow"):
        ask(server, 0.3, "slow")
    assert time.monotonic() - began < 5 and not server.running


def test_closing_does_not_wait_for_an_answer(make):
    server = make()
    server.start()
    errors = []

    def work():
        try:
            ask(server, 30, "slow")
        except EngineError as exc:
            errors.append(exc)

    worker = threading.Thread(target=work)
    worker.start()
    time.sleep(0.3)
    began = time.monotonic()
    server.close()
    worker.join(10)
    assert time.monotonic() - began < 5 and errors and not server.running


@pytest.mark.parametrize("options, words", [
    ({"command": [], "binary": Path("nowhere/llama-server.exe")}, "program is missing"),
    ({"model": Path("nowhere/model.gguf")}, "model is missing"),
    ({"spare_ram": 10**15}, "free memory"),
])
def test_what_is_missing_is_said_at_once(make, options, words):
    with pytest.raises(EngineError, match=words):
        make(**options).start()


def test_a_program_that_never_starts(make):
    server = make("dead")
    with pytest.raises(EngineError, match="does not start"):
        server.start()
    assert not server.running


@pytest.mark.skipif(os.name != "nt", reason="Windows job")
def test_it_dies_with_its_parent_even_if_that_one_is_killed(make, tmp_path):
    make()                                      # writes the environment
    code = ("import sys,time; from dysfr.engines.llm.server import LlamaServer\n"
            f"s=LlamaServer(sys.argv[2],command=[sys.argv[3],'-I','-S',sys.argv[1]],spare_ram=0); s.start(); print(s.pid,flush=True); time.sleep(60)")
    source = str(Path(module.__file__).resolve().parents[3])
    parent = subprocess.Popen([sys.executable, "-c", code, str(tmp_path / "fake.py"), str(tmp_path / "modèle.gguf"), PYTHON],
                              stdout=subprocess.PIPE, text=True, env={**os.environ, "PYTHONPATH": source})
    child = int(parent.stdout.readline())
    assert alive(child)
    parent.kill()
    parent.wait(10)
    end = time.monotonic() + 5
    while alive(child) and time.monotonic() < end:
        time.sleep(0.1)
    assert not alive(child)


def test_physical_cores():
    assert 1 <= physical_cores() <= (os.cpu_count() or 1)
