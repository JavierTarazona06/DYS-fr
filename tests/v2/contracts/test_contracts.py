"""The 6 fixtures, seen from Python. contracts.test.js checks the same files from JavaScript."""
import dataclasses
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from dysfr import contracts as c
from dysfr import fakes

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = sorted((ROOT / "contracts" / "fixtures").glob("*.json"))
load = lambda path: json.loads(path.read_text(encoding="utf-8"))


def test_there_are_six_fixtures():
    assert len(FIXTURES) == 6


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.stem)
def test_fixture(path):
    doc = load(path)
    text, shown = doc["request"]["text"], []
    results = [c.result_from_dict(r) for r in doc["results"]]
    wire = [e["result"] for e in doc["wire_events"] if e["type"] == "result"]
    assert len(results) == len(wire) == len(doc["rendered"])
    for result, sent, rendered in zip(results, wire, doc["rendered"]):
        c.check_result(result)
        assert result.original == text
        assert c.result_to_wire(result) == sent
        low, high = result.replaced_span or (0, len(text))
        shown = [e for e in shown if e.end <= low or e.start >= high] + list(result.applied)
        assert fakes.fake_render(text, shown) == rendered


@pytest.mark.parametrize("path", FIXTURES[:2], ids=lambda p: p.stem)
def test_fake_proposer_finds_the_fixture_edits(path):
    doc = load(path)
    found = fakes.FakeProposer().propose(doc["request"]["text"], [])
    assert [e.id for e in found] == [e["id"] for e in doc["results"][0]["applied"]]


def test_shift_puts_a_passage_edit_back_in_the_text():
    text = "Bonjour. Je sui là."
    edit = fakes.FakeProposer().propose(text[9:], [])[0].shift(9)
    assert edit == c.Edit.make(text, 12, 15, "suis", kind="ortografia", source="lt:FAKE",
                               confidence=0.95, reason="ortografia")


def test_check_result_rejects_broken_results():
    text = "Je sui contant."
    sui, contant = fakes.FakeProposer().propose(text, [])
    ok = c.Result("r", 1, "base", "corrected", text, (sui, contant))
    c.check_result(ok)
    for change in ({"applied": (contant, sui)}, {"applied": (sui,), "doubtful": (sui,)}, {"status": "failed"},
                   {"stage": "advanced"}, {"original": "Tu sui contant !"[1:]}, {"applied": ()},
                   {"applied": (dataclasses.replace(sui, id="x"),)}):
        with pytest.raises(ValueError):
            c.check_result(dataclasses.replace(ok, **change))


def test_fakes_follow_the_contract():
    lexicon, text = fakes.FakeLexicon(), "La maire mange 18 pome."
    assert ("pomme", "N f s") in lexicon.entries("pomme") and lexicon.entries("pome") == ()
    assert lexicon.frequency("de") > lexicon.frequency("poison") > lexicon.frequency("pome") == 0
    assert len(fakes._WORDS) >= 50
    edits = fakes.FakeProposer().propose(text, fakes.fake_protected_spans(text))
    verdicts = fakes.fake_judge_all(text, edits, [], lexicon)
    assert [(e.original, v.action) for e, v in zip(edits, verdicts)] == [("maire", "doubt"), ("pome", "apply")]
    with pytest.raises(c.EngineError):
        fakes.FakeProposer(fail=True).propose(text, [])


def test_fake_pipeline_reproduces_the_advanced_fixture():
    doc = load(FIXTURES[5])
    pipeline = fakes.FakePipeline(second=fakes.FakeProposer("llm:FAKE", fakes.FAKE_ADVANCED_TABLE))
    base = pipeline.base("r6", 1, doc["request"]["text"])
    steps = [base, *(pipeline.advanced(base, span) for span in pipeline.sentences(base))]
    for result in steps:
        c.check_result(result)
    assert steps[-1].replaced_span == tuple(doc["results"][1]["replaced_span"])
    assert [e.replacement for e in steps[-1].applied] == ["beau"]
    assert pipeline.base("r", 1, "Je sui", dictionary=frozenset({"sui"})).status == "nothing_found"
    assert fakes.FakePipeline(fakes.FakeProposer(fail=True)).base("r", 1, "Je sui").status == "failed"


def test_settings_and_fake_table_are_the_same_in_javascript():
    source = (ROOT / "ui" / "contracts.js").read_text(encoding="utf-8")
    block = source[source.index("DEFAULT_SETTINGS = Object.freeze({"):]
    pairs = re.findall(r"^  (\w+): ([^,\n]+),", block[:block.index("});")], re.M)
    assert {k: json.loads(v) for k, v in pairs} == dict(c.DEFAULT_SETTINGS)
    fake = (ROOT / "ui" / "bridge.fake.js").read_text(encoding="utf-8")
    rows = re.findall(r"^  (\w+): \[(.+)\],$", fake[:fake.index("const ADVANCED")], re.M)
    assert {k: tuple(json.loads(f"[{v}]")) for k, v in rows} == {
        k: (*v[:3], list(v[3])) for k, v in fakes.FAKE_TABLE.items()}


def test_contracts_import_only_the_standard_library():
    code = ("import sys; import dysfr.contracts; "
            "print([m for m in sys.modules if m.split('.')[0] not in sys.stdlib_module_names | {'dysfr', '__main__'}])")
    out = subprocess.run([sys.executable, "-S", "-E", "-c", code], capture_output=True, text=True, cwd=ROOT / "src")
    assert out.stdout.strip() == "[]", out.stderr
