"""The corpus files keep their format, and `test` stays apart from `dev`."""
import json
import re
from pathlib import Path

import pytest

CASES = Path(__file__).resolve().parents[3] / "bench" / "cases"
TEXTS = {"dev": 30, "test": 30, "realista24": 24, "realista": 60, "limpio": 100, "raros": 20, "largos": 4}
PAIRS = {"trampas": 260, "arreglos": 150}


def load(name):
    return [json.loads(line) for line in (CASES / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("name", TEXTS)
def test_texts(name):
    rows = load(name)
    assert len(rows) >= TEXTS[name] and len({r["id"] for r in rows}) == len(rows)
    for r in rows:
        assert {"id", "text", "reference", "tags", "source"} <= r.keys() <= {"id", "text", "reference", "tags", "source", "errors"}
        assert r["source"] and all(isinstance(r[k], str) for k in ("id", "text", "reference"))
        assert all({"kind", "right", "wrong"} == e.keys() for e in r.get("errors", ()))


@pytest.mark.parametrize("name", PAIRS)
def test_pairs(name):
    rows = load(name)
    assert len(rows) >= PAIRS[name] and len({r["id"] for r in rows}) == len(rows)
    for r in rows:
        assert {"id", "family", "text", "proposal", "source"} == r.keys()
        assert r["source"] and r["text"] != r["proposal"]


def test_the_known_attacks_are_exactly_260():
    assert len(load("trampas")) == 260


def test_test_shares_no_sentence_with_the_texts_used_to_tune():
    def pieces(name):
        return {p.strip().casefold() for r in load(name) for p in re.split(r"(?<=[.!?])\s+", r["reference"]) if len(p) > 15}
    assert not pieces("test") & (pieces("dev") | pieces("realista24") | pieces("realista") | pieces("limpio"))


def test_clean_texts_have_nothing_to_correct():
    assert all(r["text"] == r["reference"] for r in load("limpio"))


def test_long_texts_have_300_to_600_words():
    assert all(300 <= len(r["reference"].split()) <= 600 for r in load("largos"))


def test_odd_texts_cover_what_breaks_positions():
    everything = "".join(r["text"] for r in load("raros"))
    assert "\r\n" in everything and "\u200d" in everything and "https://" in everything and "\u0301" in everything
    assert any(r["text"] == "" for r in load("raros"))
