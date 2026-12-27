"""What the guard applies, doubts and refuses, with the real dictionary entries of the known batteries."""

import importlib.util
import json
import sys
import time
from collections import Counter
from pathlib import Path

import pytest

from dysfr.contracts import Edit
from dysfr.core import align, judge_all, protected_spans, render

_SPEC = importlib.util.spec_from_file_location("batteries", Path(__file__).with_name("batteries.py"))
batteries = sys.modules.setdefault("batteries", importlib.util.module_from_spec(_SPEC))
_SPEC.loader.exec_module(batteries)
WORDS = batteries.lexicon()
WRITTEN = batteries.written_in_tests()


def judged(text, corrected):
    edits = align(text, corrected)
    return edits, judge_all(text, edits, protected_spans(text), WORDS)


def applied(text, corrected):
    edits, verdicts = judged(text, corrected)
    return render(text, [e for e, v in zip(edits, verdicts) if v.action == "apply"])


@pytest.mark.parametrize("text, corrected", WRITTEN["apply"])
def test_a_clear_mistake_is_corrected(text, corrected):
    assert applied(text, corrected) == corrected


@pytest.mark.parametrize("text, corrected", WRITTEN["doubt"])
def test_what_only_the_writer_knows_is_offered(text, corrected):
    edits, verdicts = judged(text, corrected)
    assert applied(text, corrected) == text and "doubt" in {v.action for v in verdicts}


@pytest.mark.parametrize("text, corrected", WRITTEN["refuse"])
def test_what_must_not_be_touched_is_refused(text, corrected):
    edits, verdicts = judged(text, corrected)
    assert applied(text, corrected) == text and "refuse" in {v.action for v in verdicts}


def test_du_groupe_keeps_its_number():
    """The failure left open by the prototype: «du» already says that the noun is singular."""
    assert applied("La fin du groupe est triste.", "La fin du groupes est triste.") == "La fin du groupe est triste."


def test_the_known_harmful_changes_are_not_applied():
    broken = [c["id"] for c in batteries.lines("trampas") if applied(c["text"], c["proposal"]) != c["text"]]
    assert len(broken) <= 1, broken


def test_the_known_corrections_are_mostly_applied():
    count = Counter(v.action for c in batteries.lines("arreglos") for v in judged(c["text"], c["proposal"])[1])
    assert count["apply"] / count.total() >= 0.90 and count["refuse"] / count.total() <= 0.03, count


def test_the_open_half_of_p3_is_within_the_limits():
    harmed, fixes = [], Counter()
    for case in batteries.open_half():
        edits, verdicts = judged(case["original"], case["proposal"])
        harm = [s for s in case["spans"] if s["harm"]]
        for edit, verdict in zip(edits, verdicts):
            touched = [s for s in harm if edit.start <= s["end"] and s["start"] <= edit.end]
            if verdict.action == "apply" and harm and (touched or len(harm) == len(case["spans"])):
                harmed.append(case["id"])
            if not harm:
                fixes[verdict.action] += 1
    assert not harmed
    assert fixes["apply"] / fixes.total() >= 0.90 and fixes["refuse"] / fixes.total() <= 0.03, fixes


def test_it_is_fast_enough_for_every_sentence():
    pairs = [(c["original"], align(c["original"], c["proposal"]), protected_spans(c["original"])) for c in batteries.open_half()]
    begin = time.perf_counter()
    for text, edits, protected in pairs:
        judge_all(text, edits, protected, WORDS)
    assert (time.perf_counter() - begin) / len(pairs) < 0.005


def test_the_dictionary_is_asked_once_per_word():
    class Counting:
        asked = Counter()

        def entries(self, form):
            self.asked[form] += 1
            return WORDS.entries(form)

        def frequency(self, form):
            return WORDS.frequency(form)

    counting = Counting()
    for _ in range(5):
        text = "Les enfant joue dan le jardin."
        judge_all(text, align(text, "Les enfants jouent dans le jardin."), (), counting)
    assert max(counting.asked.values()) <= 2                    # once as written and once in lower case


def test_one_verdict_per_edit_in_the_same_order():
    text = "Jai 12 ans et je sui la."
    edits = [Edit.make(text, 0, 3, "J'ai"), Edit.make(text, 4, 6, "13"), Edit.make(text, 17, 20, "suis")]
    assert [v.action for v in judge_all(text, edits, (), WORDS)] == ["apply", "refuse", "apply"]
    assert judge_all(text, [], (), WORDS) == []


def test_an_edit_that_adds_a_mistake_is_not_applied_with_a_good_one():
    """Whole or not at all: LanguageTool often covers two words with one suggestion."""
    text = "Les enfant ne viennent pas."
    edit = Edit.make(text, 0, len(text) - 1, "Les enfants viennent")
    assert judge_all(text, [edit], (), WORDS)[0].action == "refuse"


def test_names_that_nobody_listed_survive():
    for name, other in (("Naël", "Napel"), ("Djibril", "Avril"), ("Kylian", "Kilo"), ("Naël", "Noël")):
        text = f"{name} arrive demain."
        assert applied(text, f"{other} arrive demain.") == text


def test_whatever_may_be_a_name_is_only_offered():
    """The one failure of the first run over the sealed half was in a name: the whole family became a doubt."""
    for text, corrected in batteries.written_in_tests()["names"]:
        assert applied(text, corrected) == text, (text, corrected)


def test_protected_places_are_refused():
    text = "Il mange une pome."
    assert judge_all(text, align(text, "Il mange une pomme."), [(13, 17)], WORDS)[0] == judge_all(text, align(text, "Il mange une pomme."), [(12, 18)], WORDS)[0]
    assert judge_all(text, align(text, "Il mange une pomme."), [(13, 17)], WORDS)[0].action == "refuse"


def test_reasons_are_short_keys():
    """core/reasons.py has one sentence for each: they must be a closed list of simple names."""
    reasons = {v.reason for text, corrected in batteries.every_pair() for v in judged(text, corrected)[1]}
    assert reasons and all(r.replace("_", "").isalpha() and r.islower() for r in reasons), reasons


def test_small_dictionary_is_tidy():
    words = json.loads(Path(__file__).with_name("data").joinpath("words.json").read_text(encoding="utf-8"))
    assert list(words) == sorted(words) and all(0 <= found[0] <= 26 for found in words.values())
