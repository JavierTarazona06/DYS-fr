"""Words that sound alike and that LanguageTool does not offer."""
from __future__ import annotations

import pytest

from dysfr.engines.lt.heard import MOST, Heard
from dysfr.engines.lt.matches import to_edits

KNOWN = {"faisait": (13, "V ind impa 3 s"), "content": (12, "J m s"), "hôpital": (11, "N m s"), "au": (18, "D m s"),
         "il": (20, "R pers suj 3 m s"), "et": (20, "C coor"), "ai": (17, "V avoir ind pres 1 s"), "ou": (18, "C coor"),
         "était": (18, "V etre ind impa 3 s"), "quille": (9, "N f s"), "phare": (3, "N m s"), "or": (14, "N m s"), "dort": (11, "V ind pres 3 s"), "froid": (12, "J m s")}


class Words:
    def entries(self, form):
        return ((form, KNOWN[form][1]),) if form in KNOWN else ()

    def frequency(self, form):
        return KNOWN.get(form, (0,))[0]


HEARD = Heard(Words())


@pytest.mark.parametrize("written, word", [
    ("fesait", "faisait"), ("contan", "content"), ("lopital", "l'hôpital"), ("quil", "qu'il"), ("Jé", "J'ai"), ("sété", "c'était"),
])
def test_what_was_heard_is_found(written, word):
    assert word in HEARD.like(written) and len(HEARD.like(written)) <= MOST


@pytest.mark.parametrize("written, noise", [("jé", "j'et"), ("tou", "t'ou"), ("lau", "l'au"), ("far", "phare")])
def test_an_elision_needs_a_word_that_takes_it_and_rare_words_are_noise(written, noise):
    assert noise not in HEARD.like(written)


def test_a_pronoun_is_only_split_from_a_verb_written_as_it_is():
    """«mété» was «mettez»: splitting the pronoun and respelling the verb are two guesses, and they added a word."""
    assert "s'était" in HEARD.like("sétait") and "m'était" in HEARD.like("métait")
    assert "m'était" not in HEARD.like("mété") and "s'était" not in HEARD.like("sété")


@pytest.mark.parametrize("written", ["", "a", "12", "a b", "x" * 30])
def test_what_is_not_a_word_has_no_suggestions(written):
    assert HEARD.like(written) == ()


def offers(word, *options):
    found = {"offset": 0, "length": len(word), "replacements": [{"value": o} for o in options],
             "rule": {"id": "FR_SPELLING_RULE", "issueType": "misspelling", "category": {"id": "TYPOS"}}}
    [edit] = to_edits(word, [found], Words(), heard=HEARD.like)
    return {edit.replacement, *edit.alternatives}


def test_it_fills_a_gap_and_adds_nothing_when_a_word_already_sounds_the_same():
    assert offers("fesait", "ferait") == {"ferait", "faisait"}
    assert offers("froi", "froid", "roi") == {"froid", "roi"}


def test_que_without_its_apostrophe_is_always_offered_and_other_elisions_are_not():
    assert offers("quil", "quille") == {"quille", "qu'il"}
    assert offers("dor", "dort") == {"dort"}
