"""Unit tests for the LanguageTool replacement guards.

These are the filters that stand between a LanguageTool suggestion and the user's text, so
they are the enforcement point for the no-additions policy in light mode. Pure functions:
no server, no spaCy model.

TODO-9 and TODO-10 were both found by the QA corpus (`src/qa/`) rather than by review, and
the cases below are taken from that run.
"""

from __future__ import annotations

import pytest

from src.improvers.lt_improver import (
    _BLOCK_RULES,
    _choose_replacement,
    _debug_filter_enabled,
    _does_not_add_digits,
    _does_not_elide_into_another_word,
    _does_not_insert_words,
    _does_not_introduce_proper_noun,
    _drop_contradictory_edits,
    _keeps_what_was_pronounced,
    _rank_agreement_candidates,
    _stays_close_to_the_original,
    _safe_by_rule,
    _token_delta_ok,
)
from src.utils.text import normalise_for_comparison


class _Match:
    """Minimal stand-in for a language_tool_python match."""

    def __init__(self, rule_id: str | None):
        self.ruleId = rule_id


class TestBlockedRules:
    """TODO-10: a deliberate blank must survive correction."""

    def test_double_punctuation_is_blocked(self):
        # "l'indépendance des États-Unis est le .. de .." must come back incomplete (B1).
        assert _safe_by_rule(_Match("DOUBLE_PUNCTUATION")) is False

    def test_the_mais_mes_rule_is_blocked(self):
        # TODO-15: it offers "mets" for the user's "mes", swapping a determiner for a verb.
        assert _safe_by_rule(_Match("MAIS_MES")) is False

    def test_ordinary_rules_pass(self):
        assert _safe_by_rule(_Match("FR_SPELLING_RULE")) is True
        assert _safe_by_rule(_Match("UPPERCASE_SENTENCE_START")) is True
        # The other homophone rules earn their place: measured against the corpus's clean
        # texts, blocking any of these made the output worse.
        assert _safe_by_rule(_Match("A_INFINITIF")) is True
        assert _safe_by_rule(_Match("A_ACCENT")) is True
        assert _safe_by_rule(_Match("ON_ONT")) is True

    def test_a_match_without_a_rule_id_is_not_blocked(self):
        assert _safe_by_rule(_Match(None)) is True

    def test_the_block_list_is_not_empty(self):
        # _BLOCK_CATEGORIES is inert because it is empty (TODO-3); this one must not be.
        assert _BLOCK_RULES


class TestProperNounGuard:
    """TODO-9: LanguageTool must not substitute an invented proper noun."""

    def test_blocks_the_commune_substituted_for_a_garbled_word(self):
        # The defect exactly as the corpus found it, in text t17: LanguageTool's first
        # suggestion for "duoze" is the elided "d'Eauze", whose leading letter is lowercase.
        # A guard that only inspects a token's first character walks straight past it.
        assert _does_not_introduce_proper_noun("duoze", "d'Eauze") is False
        assert _does_not_introduce_proper_noun("duoze", "Eauze") is False

    def test_blocks_an_invented_name_after_a_hyphen(self):
        assert _does_not_introduce_proper_noun("saintmachin", "Saint-Étienne") is False

    def test_allows_the_correct_suggestion_for_the_same_word(self):
        # "douze" is the right fix for "duoze" and must not be caught in the crossfire.
        assert _does_not_introduce_proper_noun("duoze", "douze") is True

    def test_blocks_any_unrelated_capitalised_word(self):
        assert _does_not_introduce_proper_noun("marchet", "Marseille") is False

    def test_allows_capitalising_a_word_the_user_already_wrote(self):
        # "paris" -> "Paris" is a correction of an existing word, not an invention.
        assert _does_not_introduce_proper_noun("paris", "Paris") is True

    def test_allows_sentence_start_capitalisation(self):
        # UPPERCASE_SENTENCE_START produces exactly this and must keep working.
        assert _does_not_introduce_proper_noun("de", "De") is True

    def test_allows_a_restored_elision(self):
        # "jai" -> "J'ai" capitalises and adds an apostrophe; normalisation collapses both.
        assert _does_not_introduce_proper_noun("jai", "J'ai") is True

    def test_allows_a_restored_accent_on_a_capitalised_word(self):
        assert _does_not_introduce_proper_noun("Noel", "Noël") is True

    def test_allows_lowercase_corrections_untouched(self):
        assert _does_not_introduce_proper_noun("supermarchet", "supermarché") is True

    def test_allows_a_multiword_replacement_whose_capital_was_present(self):
        assert _does_not_introduce_proper_noun("Nous parton", "Nous partons") is True


class TestNormalisation:
    @pytest.mark.parametrize(
        "text, expected",
        [
            ("Noël", "noel"),
            ("J'ai", "jai"),
            ("Villeneuve-sur-Lot", "villeneuvesurlot"),
            ("De", "de"),
        ],
    )
    def test_normalisation_strips_case_accents_and_punctuation(self, text, expected):
        assert normalise_for_comparison(text) == expected


class TestWordInsertionGuard:
    """A5: the engine may re-segment what the user wrote, never add a word."""

    def test_blocks_the_verb_languagetool_wanted_to_insert(self):
        # Found in corpus text t27: SUJET_AUXILIAIRE offers "est fiat" for "fiat".
        assert _does_not_insert_words("fiat", "est fiat") is False

    def test_allows_splitting_a_run_on_word(self):
        # The error a dyslexic writer actually makes; blocking this would hurt them.
        assert _does_not_insert_words("unepomme", "une pomme") is True
        assert _does_not_insert_words("ilfait", "il fait") is True

    def test_allows_a_split_that_also_fixes_spelling(self):
        assert _does_not_insert_words("unepome", "une pomme") is True

    def test_allows_replacements_that_do_not_grow(self):
        assert _does_not_insert_words("supermarchet", "supermarché") is True
        assert _does_not_insert_words("est fiat", "fait") is True

    def test_blocks_an_inserted_connector(self):
        # A6 forbids new discourse connectors; the same guard catches them.
        assert _does_not_insert_words("il pleut", "en effet il pleut") is False


class TestRewriteGuard:
    """A replacement must be a fix of its own span, not a rewrite of it.

    The whole-text policy layer cannot make this call: "preske" -> "presque" and
    "depui" -> "d'appui" are both two edits apart. At the span level a rewrite is
    structurally far from what it replaces, and a spelling fix is not.
    """

    def test_blocks_the_rewrite_the_corpus_caught(self):
        # Corpus text t24: LanguageTool produced gibberish a reader would trust.
        assert _stays_close_to_the_original("montrré commen", "m'entre nommer-en") is False
        assert _stays_close_to_the_original("kompliqué", "complice") is False

    def test_allows_ordinary_spelling_fixes(self):
        assert _stays_close_to_the_original("preske", "presque") is True
        assert _stays_close_to_the_original("supermarchet", "supermarché") is True

    def test_allows_letter_inversions(self):
        # Damerau distance: a transposition is one edit, not two.
        assert _stays_close_to_the_original("trian", "train") is True
        assert _stays_close_to_the_original("juors", "jours") is True

    def test_allows_re_segmentation(self):
        assert _stays_close_to_the_original("unepomme", "une pomme") is True

    def test_distance_alone_cannot_catch_a_short_word_swap(self):
        """"depui" -> "d'appui" is two edits on a five-letter word, indistinguishable by
        distance from a legitimate fix of the same shape. _does_not_elide_into_another_word
        is what refuses it (TODO-13)."""
        assert _stays_close_to_the_original("depui", "d'appui") is True


class TestElisionGuard:
    """TODO-13: a new apostrophe must restore an elision, not cut the word into another one."""

    def test_refuses_the_rewrites_the_corpus_and_the_app_produced(self):
        assert _does_not_elide_into_another_word("depui", "d'appui") is False
        assert _does_not_elide_into_another_word("daans", "d'ans") is False
        assert _does_not_elide_into_another_word("montrré", "m'entre") is False
        assert _does_not_elide_into_another_word("lecole", "l'écope") is False

    @pytest.mark.parametrize(
        "orig, repl",
        [("jai", "j'ai"), ("cest", "c'est"), ("sil", "s'il"), ("larbre", "l'arbre"),
         ("daccord", "d'accord"), ("lecole", "l'école"), ("jai", "j’ai")],
    )
    def test_allows_restoring_a_missing_apostrophe(self, orig, repl):
        assert _does_not_elide_into_another_word(orig, repl) is True

    def test_ignores_replacements_that_add_no_apostrophe(self):
        assert _does_not_elide_into_another_word("preske", "presque") is True
        assert _does_not_elide_into_another_word("l'ecole", "l'école") is True

    def test_known_cost_an_elision_that_also_needs_a_spelling_fix(self):
        """Refused on purpose: letters change, so it has the same shape as "depui"."""
        assert _does_not_elide_into_another_word("lecol", "l'école") is False


class TestReplacementChoice:
    """TODO-13: walk past invented word shapes to LanguageTool's plain suggestion.

    The suggestion lists below are LanguageTool 6.7's real output for each word.
    """

    def test_walks_past_split_elisions_to_the_fix(self):
        chosen, refused = _choose_replacement("depui", ["d'appui", "d'étui", "d'époi", "depuis"])
        assert chosen == "depuis"
        assert [repl for repl, _ in refused] == ["d'appui", "d'étui", "d'époi"]

    def test_walks_past_invented_proper_nouns_to_the_fix(self):
        chosen, _ = _choose_replacement("duoze", ["d'Eauze", "d'Aouze", "d'Oze", "douze"])
        assert chosen == "douze"

    def test_stops_after_a_refused_rewrite(self):
        """LanguageTool's best guess was too far off; the next ones are guesses too."""
        chosen, refused = _choose_replacement("quil", ["kil", "cil", "qui", "ciel", "col", "quel"])
        assert chosen is None
        assert refused == [("kil", "rewrite_not_correction")]

    def test_stops_after_a_refused_insertion(self):
        chosen, _ = _choose_replacement("fiat", ["est fiat", "a fiat", "fiât"])
        assert chosen is None

    def test_keeps_languagetool_order_between_acceptable_suggestions(self):
        chosen, refused = _choose_replacement("supermarchet", ["supermarché", "supermarchés"])
        assert chosen == "supermarché"
        assert refused == []

    def test_returns_none_when_every_suggestion_is_refused(self):
        chosen, refused = _choose_replacement("duoze", ["d'Eauze"])
        assert chosen is None
        assert refused == [("d'Eauze", "introduces_proper_noun")]

    def test_no_candidates_means_no_replacement(self):
        assert _choose_replacement("mot", []) == (None, [])


class TestAgreementRanking:
    """TODO-15: an agreement fix must not change a word the writer pronounced.

    The suggestion lists are LanguageTool 6.7's real output.
    """

    def test_prefers_restoring_a_silent_plural_mark(self):
        assert _rank_agreement_candidates("mes habitude", ["mon habitude", "mes habitudes"]) == [
            "mes habitudes", "mon habitude",
        ]
        assert _rank_agreement_candidates("les chose", ["la chose", "les choses"])[0] == "les choses"
        assert _rank_agreement_candidates("Les enfant", ["L'enfant", "Les enfants"])[0] == "Les enfants"
        assert _rank_agreement_candidates("Ces maison", ["Cette maison", "Ces maisons"])[0] == "Ces maisons"

    def test_leaves_the_order_alone_when_every_candidate_sounds_the_same(self):
        """"premiers jour" can be either number; the evidence is outside the span."""
        candidates = ["premier jour", "premiers jours"]
        assert _rank_agreement_candidates("premiers jour", candidates) == candidates
        assert _rank_agreement_candidates("grandes maison", ["grande maison", "grandes maisons"]) == [
            "grande maison", "grandes maisons",
        ]

    def test_leaves_the_order_alone_when_none_sounds_the_same(self):
        candidates = ["Les chats", "Le chat", "La chatte"]
        assert _rank_agreement_candidates("La chats", candidates) == candidates

    def test_a_silent_ending_is_an_ending_not_a_different_word(self):
        assert _keeps_what_was_pronounced("habitude", "habitudes") is True
        assert _keeps_what_was_pronounced("arrivé", "arrivée") is True
        assert _keeps_what_was_pronounced("chante", "chantent") is True
        assert _keeps_what_was_pronounced("mes", "mon") is False
        assert _keeps_what_was_pronounced("chat", "chatte") is False
        assert _keeps_what_was_pronounced("les chose", "la chose") is False


class TestContradictoryEdits:
    """TODO-15: "a" cannot be the auxiliary and the preposition at once."""

    def test_drops_the_accent_when_the_next_word_becomes_a_participle(self):
        text = "Le magasin a change de propriétaire."
        edits = [(11, 1, "à", "A_ACCENT"), (13, 6, "changé", "AUX_AVOIR")]
        assert _drop_contradictory_edits(text, edits) == [(13, 6, "changé", "AUX_AVOIR")]

    def test_keeps_the_accent_when_nothing_contradicts_it(self):
        text = "Elle habite a Paris."
        edits = [(12, 1, "à", "A_ACCENT")]
        assert _drop_contradictory_edits(text, edits) == edits

    def test_keeps_an_accent_fix_further_from_the_participle(self):
        # The participle belongs to another verb; only the adjacent "a" is contradicted.
        text = "Il est a la maison et il a mange."
        edits = [(7, 1, "à", "A_A_ACCENT"), (26, 5, "mangé", "AUX_AVOIR_VCONJ")]
        assert _drop_contradictory_edits(text, edits) == edits


class TestExistingGuardsStillHold:
    """The guards that were already there must not regress."""

    def test_digits_cannot_be_introduced(self):
        assert _does_not_add_digits("deux", "2") is False
        assert _does_not_add_digits("2 photos", "2 photo") is True

    def test_token_delta_is_bounded(self):
        # Still permitted by the delta bound alone; _does_not_insert_words is what
        # actually rejects it, which is why both guards run.
        assert _token_delta_ok("fiat", "est fiat", 1) is True
        assert _token_delta_ok("fiat", "il est fiat", 1) is False


class TestFilterTraceIsOptIn:
    """TODO-12: the trace quotes the user's text, and the frozen build logs stdout to disk."""

    def test_off_when_unset(self):
        assert _debug_filter_enabled({}) is False

    @pytest.mark.parametrize("value", ["0", "false", "no", "off", ""])
    def test_off_when_disabled(self, value):
        assert _debug_filter_enabled({"LT_DEBUG_FILTER": value}) is False

    @pytest.mark.parametrize("value", ["1", "true", "YES", "on"])
    def test_developers_can_still_turn_it_on(self, value):
        assert _debug_filter_enabled({"LT_DEBUG_FILTER": value}) is True
