"""The evaluator must not flatter: each count is checked on texts small enough to count by hand."""
import json

import pytest

from bench import run
from bench.__main__ import main
from bench.metrics import added_and_removed, score_text, total, wrong_words
from dysfr.fakes import FakeLexicon, FakePipeline, FakeProposer, fake_judge_all


def test_wrong_words():
    assert wrong_words("Je sui la.", "Je suis là.") == 2
    assert wrong_words("Je suis là.", "Je suis là.") == 0


def test_the_24_sentences_of_the_plan_have_103_wrong_words():
    assert sum(wrong_words(c["text"], c["reference"]) for c in run.load("realista24")) == 103


@pytest.mark.parametrize("text, output, added, removed", [
    ("Je viens.", "Je viens demain.", ["demain"], []),
    ("Je ne viens pas.", "Je viens.", [], ["ne", "pas"]),
    ("Jai faim.", "J'ai faim.", [], []),                         # a joint undone
    ("ma grand mère", "ma grand-mère", [], []),
    ("il faut quon parte", "il faut qu'on parte", [], []),
    ("Je sui là.", "Je suis là.", [], []),
])
def test_h3_counts_any_added_or_removed_word(text, output, added, removed):
    assert added_and_removed(text, output) == (added, removed)


def test_score_of_a_mixed_output():
    #        right fix        missed fix      damage
    row = score_text("Je sui la, demain.", "Je suis là, demain.", "Je suis la, matin.", [(7, 9, "là")])
    assert (row["gold"], row["found"], row["right"], row["damaged"]) == (2, 2, 1, 1)
    assert (row["valid_words"], row["wrong_before"], row["wrong_after"]) == (2, 2, 2)
    assert (row["doubts"], row["doubts_right"], row["perfect"], row["untouched_with_errors"]) == (1, 1, 0, 0)
    rates = total([row])
    assert (rates["precision"], rates["recall"], rates["f05"], rates["damaged_per_1000"]) == (0.5, 0.5, 0.5, 500.0)


def test_a_change_the_reference_wants_is_not_an_illegal_addition():
    row = score_text("est que tu viens", "est-ce que tu viens", "est-ce que tu viens")
    assert row["added"] == row["removed"] == 0 and row["perfect"] == 1


def test_a_text_left_as_it_was_counts_as_total_refusal():
    row = score_text("Je sui là.", "Je suis là.", "Je sui là.")
    assert row["untouched_with_errors"] == 1 and total([row])["precision"] is None


def test_the_ai_replaces_only_its_sentence():
    pipeline = FakePipeline(FakeProposer(), FakeProposer("llm:FAKE", {"bau": ("beau", "ortografia", "apply", ())}))
    text = "Je sui là. Il est bau."
    assert run.render(text, run.correct(pipeline, text)[0]) == "Je suis là. Il est bal."
    assert run.render(text, run.correct(pipeline, text, ai=True)[0]) == "Je suis là. Il est beau."


def test_pairs_count_what_slips_through():
    rows = [{"id": "1", "family": "x", "text": "Je pars.", "proposal": "Je viens."},
            {"id": "2", "family": "y", "text": "J'ai 12 ans.", "proposal": "J'ai 13 ans."}]
    out = run.pairs(fake_judge_all, FakeLexicon(), rows)
    assert (out["cases"], out["changed"]) == (2, 1) and out["families"]["y"]["refuse"] == 1


def test_a_failing_engine_is_counted_and_leaves_the_text_as_it_was():
    out = run.texts(FakePipeline(FakeProposer(fail=True)), "realista24")
    assert out["failed"] == 24 and out["wrong_after"] == out["wrong_before"] == 103


def test_two_runs_give_the_same_bytes(tmp_path, capsys):
    files = [tmp_path / "a.json", tmp_path / "b.json"]
    for file in files:
        assert main(["--cases", "realista24", "raros", "dev", "--pairs", "trampas", "--details", "--out", str(file)]) == 0
    assert files[0].read_bytes() == files[1].read_bytes()
    assert set(json.loads(files[0].read_text(encoding="utf-8"))["texts"]) == {"realista24", "raros", "dev"}
