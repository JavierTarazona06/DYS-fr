"""The application with its real engine: LanguageTool, the French lexicon and the core."""
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from bench.perf import smoke
from dysfr.app import build

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import dev_lt  # noqa: E402

tree = smoke.tree

needs_engine = pytest.mark.skipif(not (dev_lt.ASSETS / "languagetool").is_dir() or not dev_lt.JAVA.is_file(),
                                  reason="no Java or LanguageTool")


class App:
    """`python -m dysfr --headless`, without the stand-ins."""

    def __init__(self, folder: Path, **env: str) -> None:
        clean = {k: v for k, v in os.environ.items() if not k.startswith("DYSFR_")}
        self.process = subprocess.Popen(
            [sys.executable, "-m", "dysfr", "--headless"], cwd=ROOT, text=True, encoding="utf-8", stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={**clean, "PYTHONPATH": str(ROOT / "src"), "DYSFR_ASSETS": str(dev_lt.ASSETS), "DYSFR_JAVA": str(dev_lt.JAVA),
                 "DYSFR_DATA": str(folder), **env})
        self.lines, self.sent = queue.Queue(), 0
        threading.Thread(target=lambda: [self.lines.put(json.loads(x)) for x in self.process.stdout], daemon=True).start()

    def correct(self, text: str) -> tuple[str, dict]:
        """(the text with what was applied, the wire result)"""
        self.sent += 1
        request = {"request_id": f"r{self.sent}", "revision": self.sent, "text": text, "level": "equilibre"}
        self.process.stdin.write(json.dumps({"id": self.sent, "call": "correct", "args": [request]}) + "\n")
        self.process.stdin.flush()
        while True:
            result = self.lines.get(timeout=60).get("event", {}).get("result")
            if result and result["request_id"] == request["request_id"]:
                return apply(result), result

    def call(self, name: str, *args):
        self.sent += 1
        self.process.stdin.write(json.dumps({"id": self.sent, "call": name, "args": args}) + "\n")
        self.process.stdin.flush()
        while True:
            message = self.lines.get(timeout=60)
            if message.get("id") == self.sent:
                return message["value"]

    def close(self) -> int:
        self.process.stdin.close()
        return self.process.wait(20)


def apply(result: dict) -> str:
    """As the window does: positions in UTF-16."""
    wide, out, at = result["original"].encode("utf-16-le"), b"", 0
    for edit in result["applied"]:
        out += wide[at:2 * edit["start"]] + edit["replacement"].encode("utf-16-le")
        at = 2 * edit["end"]
    return (out + wide[at:]).decode("utf-16-le")


def java_children(pid: int) -> list[int]:
    """At any depth: the python.exe of a virtual environment starts the real one."""
    return [child for child, name in tree(pid).items() if name == "java.exe"]


@needs_engine
@pytest.mark.lt
def test_corrects_with_the_shared_engine(tmp_path):
    dev_lt.start()
    app = App(tmp_path, DYSFR_LT_URL=dev_lt.URL)
    try:
        assert app.correct("👋 Je sui là.\r\n\r\nLes enfants joue.")[0] == "👋 Je suis là.\r\n\r\nLes enfants jouent."
        assert app.correct("Le chat dort sur le canapé.")[1]["status"] == "nothing_found"
        assert app.correct("Il ne vient jamai.")[1]["applied"][0]["explanation"] == "Ce mot ne s’écrit pas comme ça."
        assert java_children(app.process.pid) == []
    finally:
        assert app.close() == 0
    assert dev_lt.alive()                               # borrowed: closing leaves it running


@needs_engine
@pytest.mark.lt
def test_a_word_of_the_dictionary_is_respected_also_after_closing(tmp_path):
    dev_lt.start()
    app = App(tmp_path, DYSFR_LT_URL=dev_lt.URL)
    try:
        assert app.correct("Il mange une pome.")[0] == "Il mange une pomme."
        app.call("dictionary_add", "pome")
        assert app.correct("Il mange une pome.")[0] == "Il mange une pome."
        app.call("settings_set", {"level": "fidele"})
    finally:
        assert app.close() == 0
    again = App(tmp_path, DYSFR_LT_URL=dev_lt.URL)
    try:
        assert again.call("dictionary_list") == ["pome"] and again.call("settings_get")["level"] == "fidele"
        assert again.correct("Il mange une Pome, jamai deux.")[0] == "Il mange une Pome, jamais deux."
    finally:
        assert again.close() == 0
    assert {p.name for p in tmp_path.iterdir()} == {"settings.json", "dictionary.txt"}


def test_without_its_engine_the_text_comes_back_untouched(tmp_path):
    app = App(tmp_path, DYSFR_ASSETS=str(tmp_path))
    try:
        text, result = app.correct("Je sui là.")
        assert text == "Je sui là." and result["status"] == "failed"
    finally:
        assert app.close() == 0


def test_the_stand_in_engine_is_only_used_when_asked(monkeypatch, tmp_path):
    monkeypatch.delenv("DYSFR_FAKE", raising=False)
    monkeypatch.setenv("DYSFR_ASSETS", str(tmp_path))
    _, service = build.build(lambda event: None)
    assert "Fake" not in type(service._pipeline).__name__ and service._second is None


@needs_engine
@pytest.mark.slow
@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_its_own_engine_comes_back_after_dying_and_ends_with_the_program(tmp_path):
    app = App(tmp_path)
    try:
        assert app.correct("Je sui là.")[0] == "Je suis là."            # sent before Java exists: it waits
        [first] = java_children(app.process.pid)
        subprocess.run(["taskkill", "/F", "/PID", str(first)], capture_output=True)
        assert app.correct("Il ne vient jamai.")[0] == "Il ne vient jamais."
        [second] = java_children(app.process.pid)
        assert second != first
        began = time.perf_counter()
    finally:
        assert app.close() == 0
    assert time.perf_counter() - began < 5
    left = subprocess.run(["tasklist", "/FI", f"PID eq {second}", "/NH"], capture_output=True, text=True).stdout
    assert "java.exe" not in left


def test_with_no_model_approved_the_ai_neither_starts_nor_is_looked_for(tmp_path):
    """ADR-004. Not even with settings that ask for it."""
    (tmp_path / "settings.json").write_text(json.dumps({"advanced_enabled": True, "model_id": "qwen-3b"}), encoding="utf-8")
    code = ("import json, sys; from dysfr.app.build import build; api, service = build(print); "
            "print(json.dumps([api.settings_get()['advanced_enabled'], service.status()['advanced'], "
            "[m for m in sys.modules if m.startswith('dysfr.engines.llm')]]))")
    clean = {k: v for k, v in os.environ.items() if not k.startswith("DYSFR_")}
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=True,
                          env={**clean, "PYTHONPATH": str(ROOT / "src"), "DYSFR_DATA": str(tmp_path)})
    assert json.loads(done.stdout) == [True, "off", []]
