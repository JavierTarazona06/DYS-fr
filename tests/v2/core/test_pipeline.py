"""N3: overlaps, two rounds, levels, partial failures and the second stage."""

import random

import pytest

from dysfr.contracts import Edit, EngineError, Verdict, check_result
from dysfr.core import render
from dysfr.core.pipeline import CorePipeline
from dysfr.fakes import FAKE_ADVANCED_TABLE, FAKE_TABLE, FakeLexicon, FakeProposer, fake_judge_all


def pipeline(first=None, second=None, judge=fake_judge_all):
    return CorePipeline(first or FakeProposer(), FakeLexicon(), second, judge)


class Script:
    """Answers from a table text -> [(start, end, replacement, alternatives, confidence)], and notes what it was asked."""
    name = "lt:SCRIPT"

    def __init__(self, table, fail_on=None):
        self.table, self.asked, self.fail_on = table, [], fail_on

    def prepare(self): ...
    def close(self): ...

    def propose(self, passage, protected):
        self.asked.append(passage)
        if self.fail_on is not None and self.fail_on(passage):
            raise EngineError("down")
        return [Edit.make(passage, s, e, new, source=self.name, confidence=c, alternatives=alt)
                for s, e, new, alt, c in self.table.get(passage, ())]


def test_simple_text():
    result = pipeline().base("r", 1, "Je sui contant, le maire vient demin.")
    check_result(result)
    assert result.status == "corrected" and set(result.timings_ms) == {"engine", "core"}
    assert render(result.original, result.applied) == "Je suis content, le maire vient demain."
    assert [e.original for e in result.doubtful] == ["maire"]


def test_every_result_is_valid_on_random_texts():
    r, words = random.Random(5), [*FAKE_TABLE, "je", "Paul", "12", "..", ".", "\n\n", "👋", ",", "https://a.fr"]
    p = pipeline(second=FakeProposer("llm:FAKE", FAKE_ADVANCED_TABLE))
    for _ in range(150):
        text = " ".join(r.choice(words) for _ in range(r.randint(0, 40)))
        base = p.base("r", 1, text, r.choice(["fidele", "equilibre"]), frozenset({"tro"}))
        check_result(base)
        assert not any(e.original == "tro" for e in base.applied + base.doubtful)
        for span in p.sentences(base):
            better = p.advanced(base, span)
            if better is not None:
                check_result(better)
                assert better.replaced_span == span


def test_overlapping_offers_keep_the_surest():
    text = "les pome rouge"
    first = Script({text: [(4, 8, "pommes", (), 0.9), (0, 8, "la pomme", (), 0.7)]})
    result = pipeline(first).base("r", 1, text)
    check_result(result)
    assert [e.replacement for e in result.applied] == ["pommes"]


def test_the_next_suggestion_is_tried_when_the_first_is_refused():
    def judge(text, edits, protected, lexicon):
        return [Verdict("refuse", "invented") if "'" in e.replacement else Verdict("apply", "unknown_word") for e in edits]
    text = "Je viens depui hier"
    result = pipeline(Script({text: [(9, 14, "d'appui", ("d'étui", "depuis", "dépit"), 0.9)]}), judge=judge).base("r", 1, text)
    (edit,) = result.applied
    assert (edit.replacement, edit.reason) == ("depuis", "unknown_word") and "dépit" in edit.alternatives


def test_a_second_round_sees_what_the_first_uncovered():
    a, b = "les abre. Un chat dort.", "les arbre."
    first = Script({a: [(4, 8, "arbre", (), 0.9)], b: [(4, 9, "arbres", (), 0.9)]})
    result = pipeline(first).base("r", 1, a)
    check_result(result)
    assert first.asked == [a, b]                             # only the sentence that changed is asked again
    assert [(e.original, e.replacement) for e in result.applied] == [("abre", "arbres")]


def test_two_safe_steps_that_add_up_to_an_unsafe_one():
    def judge(text, edits, protected, lexicon):
        return [Verdict("doubt", "other_word") if e.original == "abre" and e.replacement == "arbres" else Verdict("apply", "unknown_word") for e in edits]
    first = Script({"les abre": [(4, 8, "arbre", (), 0.9)], "les arbre": [(4, 9, "arbres", (), 0.9)]})
    result = pipeline(first, judge=judge).base("r", 1, "les abre")
    assert [e.replacement for e in result.applied] == ["arbre"]


def test_a_failed_passage_does_not_drag_the_others():
    long = "Je sui là. " * 200
    text = long + "\n\nPANNE ici.\n\n" + long
    result = pipeline(Script({}, fail_on=lambda t: "PANNE" in t)).base("r", 1, text)
    assert result.status == "partial"
    result = pipeline(FakeProposer(fail_on="PANNE")).base("r", 1, text)
    check_result(result)
    assert result.status == "partial" and len(result.applied) > 100
    assert pipeline(FakeProposer(fail=True)).base("r", 1, "Je sui là").status == "failed"
    assert pipeline(FakeProposer(fail=True)).base("r", 1, "").status == "nothing_found"


def test_faithful_level_only_applies_unknown_words():
    text = "Je sui contant avec ma pome"
    table = {text: [(3, 6, "suis", (), 0.9), (20, 22, "la", (), 0.9), (23, 27, "pomme", (), 0.9)]}
    result = pipeline(Script(table)).base("r", 1, text, "fidele")
    check_result(result)
    assert [e.original for e in result.applied] == ["sui", "pome"] and [e.original for e in result.doubtful] == ["ma"]


def test_the_personal_dictionary_is_left_alone():
    result = pipeline().base("r", 1, "La Pome est bon", dictionary=frozenset({"pome"}))
    assert result.status == "nothing_found"


def test_sentences_for_the_ai():
    text = "Je mange une pomme. Il fait bau. Le zorglub dort. Je mange."
    p = pipeline(second=FakeProposer("llm:FAKE"))
    base = p.base("r", 1, text)
    spans = [text[a:b] for a, b in p.sentences(base)]
    assert spans[0] == "Il fait bau." and "Le zorglub dort." in spans and "Je mange." not in spans
    assert pipeline().sentences(base) == []


def test_the_ai_replaces_the_base_and_keeps_what_it_did_not_touch():
    text = "Il fait bau dans le jardin. Je sui content"
    p = pipeline(second=FakeProposer("llm:FAKE", {"bau": ("beaux", "ortografia", "apply", ())}))
    base = p.base("r", 1, text)
    better = p.advanced(base, (0, 27))
    check_result(better)
    assert [(e.replacement, e.source) for e in better.applied] == [("beaux", "llm:FAKE")]
    assert p.advanced(base, (28, 42)) is None                # nothing new: the base stays


@pytest.mark.parametrize("wrong, first, ai, stays", [
    ("sé", "sais", "ne", "sais"),                            # the model wrote «je ne suis pas» for «je sé pas»
    ("derniere", "dernière", "dernier", "dernière"),         # only the accent was missing
    ("sé", "sais", "sait", "sait"),                          # both sound right: the AI read the sentence
    ("semène", "se mène", "semence", "semence"),             # a word cut in two is a guess, and so is a name
    ("sète", "Sète", "cette", "cette"),
    ("contan", "contant", "content", "content"),             # and a rare word
])
def test_the_ai_does_not_undo_a_common_word_that_sounds_as_written(wrong, first, ai, stays):
    class Words(FakeLexicon):
        def frequency(self, form):
            return {"contant": 7, "content": 9}.get(form, 12)

    text = f"Je {wrong} pas"
    offer = lambda new: Script({text: [(3, 3 + len(wrong), new, (), 0.9)]})                    # noqa: E731
    p = CorePipeline(offer(first), Words(), offer(ai), lambda t, edits, *_: [Verdict("apply")] * len(edits))
    base = p.base("r", 1, text)
    better = p.advanced(base, (0, len(text))) or base
    check_result(better)
    assert [e.replacement for e in better.applied] == [stays]


def test_the_ai_does_not_undo_a_hyphen_by_mending_one_accent():
    text = "Mon grand pere dort"
    first, ai = Script({text: [(4, 14, "grand-père", (), 0.9)]}), Script({text: [(10, 14, "père", (), 0.9)]})
    p = CorePipeline(first, FakeLexicon(), ai, lambda t, edits, *_: [Verdict("apply")] * len(edits))
    base = p.base("r", 1, text)
    better = p.advanced(base, (0, len(text))) or base
    assert render(text, better.applied) == "Mon grand-père dort"


def test_a_failure_of_the_ai_keeps_the_base():
    p = pipeline(second=FakeProposer("llm:FAKE", fail=True))
    assert p.advanced(p.base("r", 1, "Il fait bau."), (0, 12)) is None


@pytest.mark.parametrize("text", ["", " \n", "👋", "...", "12/03 18h30"])
def test_nothing_to_correct(text):
    result = pipeline().base("r", 1, text)
    check_result(result)
    assert result.status == "nothing_found"


def test_the_suggestion_that_sounds_right_wins_over_the_first():
    """With the real judge and dictionary: LanguageTool offers «roi» first for «froi»."""
    from tests.v2.core.batteries import lexicon

    text = "Il fait froi ce soir."
    script = Script({text: [(8, 12, "roi", ("foi", "froid", "frai"), 0.8)]})
    result = CorePipeline(script, lexicon()).base("a", 1, text)
    assert render(text, result.applied) == "Il fait froid ce soir."


def test_the_reason_of_dan_is_that_it_sounds_like_dans():
    """A «dan» of judo has a plural too, but whoever writes «mon petit dan le ciel» did not forget an agreement."""
    from tests.v2.core.batteries import lexicon

    text = "Mon petit dan le ciel."
    result = CorePipeline(Script({text: [(10, 13, "dans", (), 0.9)]}), lexicon()).base("a", 1, text)
    assert [edit.reason for edit in (*result.applied, *result.doubtful)] == ["homophone"]


def test_a_doubt_that_both_engines_propose_is_applied_except_names_and_accents():
    text = "Le bu et en panne chez Malo hier ou"
    reasons = {"bus": "agreement", "est": "homophone", "Mal": "name", "ruse": "other_word", "où": "accent"}

    def judge(text, edits, protected, lexicon):
        return [Verdict("doubt", reasons[e.replacement]) for e in edits]
    first = Script({text: [(3, 5, "bus", (), 0.9), (6, 8, "ait", ("est",), 0.9), (23, 27, "Mal", (), 0.9), (33, 35, "où", (), 0.9)]})
    second = Script({text: [(3, 5, "bus", (), 0.9), (6, 8, "est", (), 0.9), (23, 27, "Mal", (), 0.9), (28, 32, "ruse", (), 0.9), (33, 35, "où", (), 0.9)]})
    reasons["ait"] = "homophone"
    p = pipeline(first, second, judge)
    base = p.base("r", 1, text)
    assert not base.applied                                     # each one alone only doubts
    better = p.advanced(base, (0, len(text)))
    check_result(better)
    assert [e.replacement for e in better.applied] == ["bus", "est"]
    assert [e.replacement for e in better.doubtful] == ["Mal", "ruse", "où"]


def test_the_ai_only_cuts_a_word_in_two_when_it_sounds_as_written():
    text = "sète année jai faim"

    def judge(text, edits, protected, lexicon):
        return [Verdict("apply", "") for _ in edits]
    second = Script({text: [(0, 4, "c'est", (), 0.9), (11, 14, "j'ai", (), 0.9)]})
    p = pipeline(Script({}), second, judge)
    better = p.advanced(p.base("r", 1, text), (0, len(text)))
    check_result(better)
    assert [e.replacement for e in better.applied] == ["j'ai"]
    assert [e.replacement for e in better.doubtful] == ["c'est"]
