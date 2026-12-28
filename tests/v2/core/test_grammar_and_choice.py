"""The grammar problems that count as evidence, and the order of the suggestions."""

import pytest

from dysfr.contracts import Edit
from dysfr.core import by_ear
from dysfr.core.grammar import problems
from dysfr.core.guards import sentence_of
from dysfr.core.sound import close_sound, same_sound
from dysfr.core.text import tokenize
from dysfr.core.words import view_of

from tests.v2.core.batteries import lexicon, lines, open_half, written_in_tests

WORDS = lexicon()


def found(text):
    return [name for _, name in problems(sentence_of([t.text for t in tokenize(text)], view_of(WORDS)))]


@pytest.mark.parametrize("text", [pair[0] for pair in written_in_tests()["silent"]])
def test_a_correct_sentence_has_no_problem(text):
    assert found(text) == []


def test_correct_sentences_of_the_batteries_are_silent():
    """Each false alarm is an open door for a harmful change, so they are counted."""
    good = [c["text"] for c in lines("trampas")] + [c["original"] for c in open_half() if all(s["harm"] for s in c["spans"])]
    loud = [t for t in good if found(t)]
    assert len(loud) <= len(good) * 0.02, loud


@pytest.mark.parametrize("text, name", [
    ("Il va mangé chez sa tante.", "infinitive_expected"),
    ("Je crois que il ment.", "elision"),
    ("Je vais à le marché.", "contraction"),
    ("Les enfant joue dan le jardin.", "agreement"),
    ("Mes parents mon grondé.", "verb_expected"),
    ("Il voie mal de loin.", "indicative_expected"),
])
def test_a_mistake_is_named(text, name):
    assert name in found(text)


def offer(text, word, *options):
    start = text.index(word)
    return Edit.make(text, start, start + len(word), options[0], source="lt:X", alternatives=options[1:])


def test_the_reader_wrote_by_ear():
    text = "Il fesait froi dehors."
    assert by_ear(text, offer(text, "froi", "roi", "foi", "froid", "frai"), WORDS)[0] == "froid"
    assert by_ear(text, offer(text, "fesait", "fessait", "ferait", "faisait"), WORDS)[0] == "faisait"


def test_a_brother_is_not_freight():
    text = "Mon frer est là."
    assert by_ear(text, offer(text, "frer", "fer", "frère", "RER", "fret", "Fred", "fier"), WORDS)[0] == "frère"


def test_a_cut_is_as_rare_as_its_rarest_piece():
    text = "Son khien dort."
    assert by_ear(text, offer(text, "khien", "khi en", "chien"), WORDS)[0] == "chien"


def test_the_order_of_the_engine_stays_when_the_word_exists():
    text = "Les enfant joue."
    assert by_ear(text, offer(text, "joue", "jouent", "joues", "jouer"), WORDS) == ["jouent", "joues", "jouer"]


def test_suggestions_are_neither_lost_nor_repeated():
    text = "Il fesait froi dehors."
    options = by_ear(text, offer(text, "froi", "roi", "foi", "roi", "froid"), WORDS)
    assert sorted(options) == ["foi", "froid", "roi"]


@pytest.mark.parametrize("a, b", [("sent", "s'en"), ("mets", "met"), ("quand", "kan"), ("eau", "au"), ("fesait", "faisait"), ("fesons", "faisons"),
                                  ("frer", "frère"), ("per", "père"), ("frers", "frères"), ("parler", "parlé")])
def test_same_sound(a, b):
    assert same_sound(a, b)


def test_different_sound():
    assert not same_sound("fessait", "faisait")
    assert not same_sound("poisson", "poison") and not close_sound("chat", "maison")
    assert not same_sound("frer", "fret") and not same_sound("mer", "mes")     # the «r» of a one-vowel «-er» is heard
