"""LanguageTool's matches as `Edit`: positions, order of the suggestions and what is dropped."""
from __future__ import annotations

import unicodedata

import pytest

from dysfr.contracts import KINDS
from dysfr.engines.lt.matches import codepoints, composed, kind_of, ranked, to_edits, trim
from dysfr.engines.lt.proposer import LTProposer
from dysfr.engines.lt.server import LTServer
from tools import dev_lt


class Words:
    """A lexicon with the few words these tests need, and how common they are."""
    KNOWN = {"lieu": 16, "vieux": 13, "vie": 17, "train": 13, "triant": 4, "nous": 19, "nu": 1, "os": 11, "une": 19,
             "pomme": 11, "mes": 15, "habitude": 12, "habitudes": 12, "mon": 16, "jours": 14, "jour": 15, "premiers": 14,
             "premier": 15, "donné": 15, "né": 13, "do": 11, "frère": 13, "ferré": 7, "chien": 12, "khi": 4, "en": 20,
             "a": 20, "changé": 12, "change": 13, "appelle": 12, "suis": 13, "je": 18, "Dana": 9, "dans": 18,
             "Done": 3, "ale": 3, "allé": 12, "Seur": 1, "sieur": 7, "sœur": 13,
             "Marseille": 11, "merveille": 10}

    def entries(self, form):
        return ((form, "X"),) if form in self.KNOWN else ()

    def frequency(self, form):
        return self.KNOWN.get(form, 0)


LEXICON = Words()


def match(text: str, wrong: str, *options: str, rule="FR_SPELLING_RULE", category="TYPOS", issue="misspelling"):
    before = text[:text.index(wrong)]
    units = lambda s: len(s.encode("utf-16-le")) // 2                     # noqa: E731
    return {"offset": units(before), "length": units(wrong), "replacements": [{"value": o} for o in options],
            "rule": {"id": rule, "issueType": issue, "category": {"id": category}}}


def edits(text, *matches, order="sound"):
    found = to_edits(text, matches, LEXICON, order)
    for e in found:
        assert text[e.start:e.end] == e.original and e.kind in KINDS and 0 < e.confidence <= 1
        assert e.replacement not in e.alternatives and e.original != e.replacement
    return found


def test_positions_are_codepoints_even_after_an_emoji():
    text = "😀👍 un vieu chat"
    [edit] = edits(text, match(text, "vieu", "vieux"))
    assert (edit.start, edit.original, edit.replacement, edit.source) == (6, "vieu", "vieux", "lt:FR_SPELLING_RULE")
    assert codepoints("a😀b") == [0, 1, 1, 2, 3]


@pytest.mark.parametrize("wrong, options, first", [
    ("vieu", ["lieu", "vie", "vieux"], "vieux"),                 # by sound
    ("seur", ["Seur", "sieur", "sœur"], "sœur"),                 # a surname is not closer than the word
    ("marseille", ["Marseille", "merveille"], "Marseille"),      # but a name without rivals gets its capital
    ("trian", ["Brian", "triant", "train"], "train"),            # neighbours swapped, and a common word
    ("nuos", ["nu os", "nous"], "nous"),                         # not cut into odd pieces
    ("unepomme", ["une pomme"], "une pomme"),
    ("doné", ["Done", "do né", "donné"], "donné"),
    ("alé", ["ale", "allé"], "allé"),                            # an accent that was written was heard
    ("frere", ["ferré", "frère"], "frère"),                      # only accents
    ("khien", ["khi en", "chien"], "chien"),
    ("sapelle", ["sa pelle", "sape-le", "s'appelle"], "s'appelle"),
    ("daan", ["Dana", "dans"], "dans"),                          # a name nobody wrote
])
def test_an_unknown_word_is_ordered_by_likeness(wrong, options, first):
    assert ranked(wrong, options, LEXICON)[0] == first
    assert sorted(ranked(wrong, options, LEXICON)) == sorted(options)


def test_the_order_of_languagetool_is_still_available():
    options = ["Brian", "triant", "train"]
    assert ranked("trian", options, LEXICON, "lt") == options


@pytest.mark.parametrize("order", ["sound", "lt"])
def test_known_words_keep_the_order_except_for_silent_endings(order):
    assert ranked("mes habitude", ["mon habitude", "mes habitudes"], LEXICON, order)[0] == "mes habitudes"
    options = ["premier jour", "premiers jours"]                 # both are silent: the evidence is elsewhere
    assert ranked("premiers jour", options, LEXICON, order) == options


def test_only_what_changes_is_marked():
    text = "Je sui content"
    [edit] = edits(text, match(text, "Je sui", "Je suis", rule="JE_SUI", category="CAT_GRAMMAIRE", issue="uncategorized"))
    assert (edit.start, edit.end, edit.replacement) == (3, 6, "suis")
    assert trim("mes habitude", "mes habitudes") == (4, 12, "habitudes")
    assert trim("le le", "le") == (0, 5, "le")                   # a deletion keeps the word next to it


def test_a_suggestion_over_other_words_is_a_second_offer():
    text = "J'ai mes habitude"
    first, second = edits(text, match(text, "mes habitude", "mon habitude", "mes habitudes", rule="D_N", category="AGREEMENT"))
    assert (first.original, first.replacement, first.kind) == ("habitude", "habitudes", "concordancia")
    assert (second.original, second.replacement) == ("mes", "mon") and second.confidence < first.confidence


def test_a_is_not_turned_into_a_grave_before_its_own_participle():
    text = "Le magasin a change de nom"
    accent = match(text, "a change"[:1], "à", rule="A_ACCENT", category="CAT_HOMONYMES_PARONYMES")
    accent["offset"] = text.index(" a ") + 1
    participle = match(text, "change", "changé", rule="AUX_AVOIR", category="CAT_GRAMMAIRE")
    assert [e.replacement for e in edits(text, accent, participle)] == ["changé"]
    assert [e.replacement for e in edits(text, accent)] == ["à"]


@pytest.mark.parametrize("rule, category, issue", [
    ("DOUBLE_PUNCTUATION", "PUNCTUATION", "typographical"), ("MAIS_MES", "CAT_GRAMMAIRE", "uncategorized"),
    ("FR_DATE_WEEKDAY", "SEMANTICS", "uncategorized"), ("REP_DIRE", "REPETITIONS_STYLE", "style"),
])
def test_style_facts_and_two_harmful_rules_are_dropped(rule, category, issue):
    text = "un vieu chat"
    assert edits(text, match(text, "vieu", "vieux", rule=rule, category=category, issue=issue)) == []


def test_a_repeated_word_and_a_match_without_suggestions():
    text = "le le chat"
    [edit] = edits(text, match(text, "le le", "le", rule="FRENCH_WORD_REPEAT_RULE", category="CAT_REGLES_DE_BASE", issue="style"))
    assert (edit.original, edit.replacement) == ("le le", "le")
    assert edits(text, match(text, "chat")) == []


@pytest.mark.parametrize("old, new, category, kind", [
    ("ecole", "école", "TYPOS", "acento"), ("jai", "j'ai", "TYPOS", "segmentacion"),
    ("unepomme", "une pomme", "TYPOS", "segmentacion"), ("paris", "Paris", "CASING", "ortografia"),
    ("et", "est", "CAT_TOURS_CRITIQUES", "homofono"), ("mange", "mangent", "CAT_GRAMMAIRE", "concordancia"),
    ("vieu", "vieux", "TYPOS", "ortografia"), ("chat ,", "chat,", "TYPOGRAPHY", "puntuacion"),
])
def test_kinds(old, new, category, kind):
    assert kind_of(old, new, category) == kind


def test_a_name_is_not_cut_leaving_a_letter_alone():
    text = "Malo habite ici"
    [edit] = edits(text, match(text, "Malo", "Mal o", "Mali", "Mal à"))
    assert "Mal o" not in (edit.replacement, *edit.alternatives) and {edit.replacement, *edit.alternatives} == {"Mali", "Mal à"}


def test_accents_apart_from_their_letter_are_joined_before_asking():
    passage = unicodedata.normalize("NFD", "Le café fermé a un vieu chat")

    class Server:
        def check(self, text):
            assert text == "Le café fermé a un vieu chat"
            return [match(text, "vieu", "vieux")]

    [edit] = LTProposer(Server(), LEXICON).propose(passage, [])
    assert passage[edit.start:edit.end] == edit.original == "vieu" and edit.start == 21
    text, origin = composed("e\u0301a😀")
    assert text == "éa😀" and origin == [0, 2, 3, 4]


def test_the_proposer_skips_protected_spans_and_drives_its_server():
    class Server:
        calls = []

        def start(self):
            self.calls.append("start")

        def close(self):
            self.calls.append("close")

        def check(self, text):
            return [match(text, "vieu", "vieux")]

    proposer = LTProposer(Server(), LEXICON)
    proposer.prepare()
    assert [e.replacement for e in proposer.propose("un vieu chat", [])] == ["vieux"]
    assert proposer.propose("un vieu chat", [(3, 7)]) == []
    proposer.close()
    assert Server.calls == ["start", "close"] and proposer.name == "lt"


def test_with_the_real_languagetool():
    if not dev_lt.alive():
        pytest.skip("the shared LanguageTool is not running")
    proposer = LTProposer(LTServer(url=dev_lt.URL), LEXICON)
    passage = "😀 Je sui alé voir un vieu chateau. J'ai vu les mur."
    found = {e.original: e for e in proposer.propose(passage, [])}
    assert found["sui"].replacement == "suis" and found["vieu"].replacement == "vieux"
    assert found["mur"].replacement == "murs" and found["mur"].kind == "concordancia"
    assert all(passage[e.start:e.end] == e.original for e in found.values())
    proposer.close()
    assert dev_lt.alive()                                        # a borrowed server is not closed
