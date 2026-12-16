"""Settings and dictionary on disk: nothing is lost in a cut, and nothing else is ever written."""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from dysfr.app import settings
from dysfr.app.api import Api
from dysfr.app.settings import Store
from dysfr.contracts import DEFAULT_SETTINGS


def on_disk(folder: Path) -> dict:
    return json.loads((folder / "settings.json").read_text(encoding="utf-8"))


def test_opening_writes_nothing(tmp_path):
    store = Store(tmp_path / "nueva é")
    assert store.settings == DEFAULT_SETTINGS and store.words == []
    assert list(tmp_path.iterdir()) == []


def test_what_is_chosen_survives_a_restart(tmp_path):
    folder = tmp_path / "Éléonore" / "datos"
    api = Api(None, Store(folder))
    assert api.settings_set({"theme": "sombre", "font_size": 26})["theme"] == "sombre"
    assert api.dictionary_add(" Naël ") == ["Naël"]
    again = Api(None, Store(folder))
    assert again.settings_get() == {**DEFAULT_SETTINGS, "theme": "sombre", "font_size": 26}
    assert again.dictionary_list() == ["Naël"]
    assert again.dictionary_remove("naël") == [] and Store(folder).words == []


@pytest.mark.parametrize("damaged", [b"", b"{", b'{"theme": "som', b"[1, 2]", b"null", b"\x00\xff\xfe\x00", b'"creme"'])
def test_a_damaged_file_goes_back_to_the_defaults_and_can_be_saved_again(tmp_path, damaged):
    (tmp_path / "settings.json").write_bytes(damaged)
    store = Store(tmp_path)
    assert store.settings == DEFAULT_SETTINGS
    store.update({"theme": "clair"})
    assert on_disk(tmp_path)["theme"] == "clair"


def test_values_that_make_no_sense_are_ignored_one_by_one(tmp_path):
    (tmp_path / "settings.json").write_text(json.dumps({
        "theme": "rose", "level": ["fidele"], "font_size": "20", "line_height": True, "letter_spacing": 99,
        "word_spacing": 0.3, "advanced_enabled": 1, "model_id": "une phrase entière", "autre": "x"}), encoding="utf-8")
    assert Store(tmp_path).settings == {**DEFAULT_SETTINGS, "letter_spacing": 0.3, "word_spacing": 0.3}
    assert settings.valid({"font_size": float("nan")}) == settings.valid({"font_size": float("inf")}) == {}


def test_minou_is_kept_as_the_person_dressed_it(tmp_path):
    chosen = {"pet_glasses": "square", "pet_hat": "beret", "pet_coat": "ginger", "calm": True}
    assert Api(None, Store(tmp_path)).settings_set(chosen).items() >= chosen.items()
    assert Store(tmp_path).settings == {**DEFAULT_SETTINGS, **chosen}
    # Edited by hand, or left by a later version with more clothes: only that piece goes back to the first one.
    (tmp_path / "settings.json").write_text(json.dumps({**chosen, "pet_hat": "couronne", "calm": "oui"}), encoding="utf-8")
    assert Store(tmp_path).settings == {**DEFAULT_SETTINGS, "pet_glasses": "square", "pet_coat": "ginger"}


def test_a_damaged_line_of_the_dictionary_costs_only_that_line(tmp_path):
    (tmp_path / "dictionary.txt").write_bytes("\ufeffZoé\r\n\r\nNaël\nnaël\nune phrase\n".encode() + b"cass\xe9\n" + b"Bibi")
    assert Store(tmp_path).words == ["Bibi", "Naël", "Zoé"]


@pytest.mark.parametrize("text", ["", "  ", "deux mots", "a\nb", "123", "?!", "x" * 61])
def test_only_single_words_enter_the_dictionary(tmp_path, text):
    assert Store(tmp_path).add(text) == []
    assert list(tmp_path.iterdir()) == []


def test_a_cut_before_the_swap_keeps_the_previous_file(tmp_path, monkeypatch, caplog):
    store = Store(tmp_path)
    store.update({"theme": "sombre"})
    store.add("Naël")
    monkeypatch.setattr(settings.os, "replace", lambda *_: (_ for _ in ()).throw(OSError("cut")))
    assert store.update({"theme": "clair"})["theme"] == "clair"     # it still counts for this session
    assert store.add("Zoé") == ["Naël", "Zoé"]
    monkeypatch.undo()
    assert Store(tmp_path).settings["theme"] == "sombre" and Store(tmp_path).words == ["Naël"]
    assert "Zoé" not in caplog.text


def test_killed_while_saving_the_file_is_always_whole(tmp_path):
    code = ("import sys; from pathlib import Path; from dysfr.app.settings import Store\n"
            "store, i = Store(Path(sys.argv[1])), 0\n"
            "while True:\n"
            "    i += 1; store.update({'font_size': 14 + i % 27}); store.add('mot' + 'abcdefghij'[i % 10])\n"
            "    print(i, flush=True)\n")
    env = {**os.environ, "PYTHONPATH": str(Path(settings.__file__).parents[2])}
    for cut in range(4):
        child = subprocess.Popen([sys.executable, "-c", code, str(tmp_path)], env=env, stdout=subprocess.PIPE)
        try:
            child.stdout.readline()
            time.sleep(0.01 + cut * 0.013)
        finally:
            child.kill()
            child.communicate()
        assert set(on_disk(tmp_path)) == set(DEFAULT_SETTINGS)
        assert Store(tmp_path).words and all(w.startswith("mot") for w in Store(tmp_path).words)


def test_a_file_held_for_an_instant_is_saved_anyway(tmp_path):
    store = Store(tmp_path)
    store.update({"theme": "sombre"})
    held = open(tmp_path / "settings.json", "rb")       # Windows does not replace an open file
    threading.Timer(0.15, held.close).start()
    store.update({"theme": "clair"})
    assert on_disk(tmp_path)["theme"] == "clair"


def test_calls_from_many_threads_lose_nothing(tmp_path):
    store = Store(tmp_path)
    threads = [threading.Thread(target=store.add, args=(f"mot{letter}",)) for letter in "abcdefghijklmnop"]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(Store(tmp_path).words) == 16


OLD = "ui:\n  appearance:\n    font_size_px: {size}\n    line_height: {height}\n    focus_mode: true\nllm:\n  model: mistral-7b-q4\n"


def test_what_was_chosen_in_01_comes_along_once_and_its_file_stays(tmp_path):
    old = tmp_path / "config.yaml"
    old.write_text(OLD.format(size=24, height=2.0), encoding="utf-8")
    before = old.read_bytes()
    assert Store(tmp_path).settings == {**DEFAULT_SETTINGS, "font_size": 24, "line_height": 2}
    assert on_disk(tmp_path)["font_size"] == 24 and old.read_bytes() == before
    Store(tmp_path).update({"font_size": 18})
    assert Store(tmp_path).settings["font_size"] == 18


@pytest.mark.parametrize("text", [OLD.format(size=16, height=1.6), "llm:\n  model: x\n", "ui: [", "", OLD.format(size="1.2.3", height=1.6)])
def test_01_without_a_choice_leaves_the_new_defaults(tmp_path, text):
    (tmp_path / "config.yaml").write_text(text, encoding="utf-8")
    assert Store(tmp_path).settings == DEFAULT_SETTINGS
    assert not (tmp_path / "settings.json").exists()


def test_the_real_file_that_01_writes(tmp_path):
    yaml = pytest.importorskip("yaml")
    written = yaml.safe_dump({"ui": {"appearance": {"font_size_px": 22, "line_height": 1.7000000000000002, "focus_mode": False}}},
                             allow_unicode=True, sort_keys=False)
    (tmp_path / "config.yaml").write_text(written, encoding="utf-8")
    assert Store(tmp_path).settings["font_size"] == 22
    assert Store(tmp_path).settings["line_height"] == pytest.approx(1.7)
