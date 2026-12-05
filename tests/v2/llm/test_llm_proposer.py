"""The AI as a proposer, with recorded answers. No model is loaded."""
from __future__ import annotations

import pytest

from dysfr.contracts import EngineError
from dysfr.core.protect import protected_spans
from dysfr.core.render import render
from dysfr.engines.llm.proposer import LLMProposer, clean, plausible


class Recorded:
    def __init__(self, answer):
        self.answer, self.asked, self.log = answer, [], []

    def start(self):
        self.log.append("start")

    def chat(self, messages, *, max_tokens, timeout_s):
        self.asked.append((messages, max_tokens, timeout_s))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    def close(self):
        self.log.append("close")


def propose(sentence, answer):
    return LLMProposer(Recorded(answer), "gemma").propose(sentence, protected_spans(sentence))


def test_one_edit_for_each_change():
    sentence = "Mon frère a pri le bus pour allé au collége."
    edits = propose(sentence, "Mon frère a pris le bus pour aller au collège.")
    assert [(e.original, e.replacement) for e in edits] == [("pri", "pris"), ("allé", "aller"), ("collége", "collège")]
    assert {e.source for e in edits} == {"llm:gemma"}
    assert render(sentence, edits) == "Mon frère a pris le bus pour aller au collège."


@pytest.mark.parametrize("sentence, answer, kept", [
    ("Je sé pas si il reste.", "Je ne suis pas si il reste.", []),                 # «Je ne pas si» without «suis»
    ("Mété les dans leau.", "Mettez-les dans le liquide.", []),                    # «dans le.»
    ("Je sé pas si il reste.", "Je ne sais pas si il reste.", ["sais"]),           # sounds alike: it stands alone
    ("Tu peu achté du pain.", "Tu peux avoir acheté du pain.", ["peux", "acheté"]),
    ("Il fé bau dehor.", "Il fait beau dehors.", ["fait", "beau", "dehors"]),
])
def test_half_of_a_rewrite_is_not_offered(sentence, answer, kept):
    edits = [e for e in propose(sentence, answer) if e.original.strip() and e.start > 0]
    assert [e.replacement for e in edits] == kept


def test_blanks_around_the_sentence_and_emoji_keep_their_place():
    passage = "  😀 Je sui la.\n"
    [first, second] = propose(passage, "😀 Je suis là.")
    assert (first.start, first.original, second.original) == (7, "sui", "la")
    assert render(passage, [first, second]) == "  😀 Je suis là.\n"


@pytest.mark.parametrize("answer", [
    "Je suis là.", "« Je suis là. »", '"Je suis là."', "Voici la phrase corrigée : Je suis là.",
    "Correction : Je suis là.", "Je suis là.\n\n(J'ai corrigé deux fautes.)", "\nJe suis là.\n",
])
def test_what_models_put_around_the_sentence(answer):
    assert clean(answer, "Je sui la.") == "Je suis là."


def test_the_writers_own_label_quotes_and_lines_stay():
    assert clean("Correction : je suis là.", "Correction : je sui la.") == "Correction : je suis là."
    assert clean("« Je suis là. »", "« Je sui la. »") == "« Je suis là. »"
    assert clean("Je suis\nlà.", "Je sui\nla.") == "Je suis\nlà."


@pytest.mark.parametrize("answer", [
    "", "...", "Je suis désolé, je ne peux pas répondre à cette demande.", "I went to school with my brother yesterday.",
    "La phrase est correcte, car le verbe s'accorde avec le sujet et le participe passé est bien écrit.",
])
def test_an_answer_that_is_not_the_sentence_is_dropped(answer):
    assert propose("Je sui allé a lécole hier.", answer) == []


def test_phonetic_writing_is_still_the_same_sentence():
    assert plausible("Jé pa u le tan de fer mé devoir", "J'ai pas eu le temps de faire mes devoirs")


def test_typography_is_not_a_correction_and_protected_spans_stay():
    assert propose("L’école est là, je l’aime.", "L'école est là, je l'aime.") == []
    assert propose("Il a 12 ans et un chat", "Il a douze ans et un chat") == []
    assert propose("Je suis\nlà.", "Je suis là.") == []
    assert propose("Le cafe\u0301 est ferme\u0301.", "Le café est fermé.") == []       # the same letters, stored otherwise


def test_the_start_of_the_prompt_never_changes():
    server = Recorded("Bonjour.")
    proposer = LLMProposer(server, "gemma", timeout_s=7, examples=[("Il é là.", "Il est là.")])
    proposer.prepare()
    proposer.propose("Une phrase.", [])
    proposer.propose("  ", [])
    proposer.close()
    first, second = (messages for messages, _, _ in server.asked)
    assert first[:-1] == second[:-1] and [m["role"] for m in first] == ["system", "user", "assistant", "user"]
    assert second[-1] == {"role": "user", "content": "Une phrase."} and server.asked[1][2] == 7
    assert server.log == ["start", "close"]


def test_a_failure_of_the_engine_is_passed_on():
    with pytest.raises(EngineError):
        propose("Je sui la.", EngineError("too slow"))
