"""The local AI as a `Proposer`: the second stage, one sentence at a time.

The model writes the whole sentence again; `align` turns that into separate edits, and `judge_all`
decides on each one. So the model never has the last word on what changes.
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Mapping, Protocol, Sequence

from dysfr.contracts import Edit
from dysfr.core.align import align
from dysfr.core.protect import is_protected
from dysfr.core.sound import close_sound
from dysfr.core.text import norm

SYSTEM = ("Tu corriges l'orthographe et les accords d'un texte écrit par une personne dyslexique. "
          "Ne change aucun mot, n'ajoute rien, ne supprime rien, ne reformule pas. "
          "Réponds uniquement avec la phrase corrigée.")
# Measured in ADR-004. The last one teaches that a correct sentence comes back as it is.
EXAMPLES = (("Mé soulié son sale, je lé ai laissé dan lentré.", "Mes souliers sont sales, je les ai laissés dans l'entrée."),
            ("Jai pas entendu le révey se matin.", "J'ai pas entendu le réveil ce matin."),
            ("Lucas habite au 3 rue des Pins.", "Lucas habite au 3 rue des Pins."))
_LABEL = re.compile(r"^\s*(?:voici |la |phrase |texte |version |correction)[^:\n]{0,40}:\s*", re.I)
_QUOTES = (("«", "»"), ('"', '"'), ("“", "”"), ("`", "`"))
_SAME = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "\u00a0": " ", "\u202f": " ", "\n": " ", "\r": " ", "\t": " "})


class Server(Protocol):
    def start(self) -> None: ...
    def chat(self, messages: Sequence[Mapping[str, str]], *, max_tokens: int, timeout_s: float) -> str: ...
    def close(self) -> None: ...


class LLMProposer:
    name = "llm"

    def __init__(self, server: Server, model_id: str, *, timeout_s: float = 20,
                 examples: Sequence[tuple[str, str]] = ()) -> None:
        self.server, self.model_id, self.timeout_s = server, model_id, timeout_s
        # Always the same start, so the server computes it once (`cache_prompt`).
        self._start = [{"role": "system", "content": SYSTEM}]
        for wrong, right in examples:
            self._start += [{"role": "user", "content": wrong}, {"role": "assistant", "content": right}]

    def prepare(self) -> None:
        """Load the model and compute the fixed start of the prompt."""
        self.server.start()
        self._ask("Bonjour.")

    def propose(self, passage: str, protected: Sequence[tuple[int, int]]) -> list[Edit]:
        sentence = passage.strip()
        if not sentence:
            return []
        answer = clean(self._ask(sentence), sentence)
        if not plausible(sentence, answer):
            return []
        at = passage.index(sentence)
        corrected = passage[:at] + answer + passage[at + len(sentence):]
        return [edit for edit in without_halves(passage, align(passage, corrected, source=f"llm:{self.model_id}"))
                if not _only_typography(edit) and not is_protected(edit.start, edit.end, protected)]

    def close(self) -> None:
        self.server.close()

    def _ask(self, sentence: str) -> str:
        return self.server.chat([*self._start, {"role": "user", "content": sentence}],
                                max_tokens=40 + len(sentence) // 2, timeout_s=self.timeout_s)


def clean(answer: str, sentence: str) -> str:
    """The sentence without what models put around it: a label, quotation marks, a comment below."""
    answer = answer.strip()
    if not _LABEL.match(sentence):
        answer = _LABEL.sub("", answer, count=1).strip()
    if "\n" not in sentence:
        answer = answer.split("\n", 1)[0].strip()
    for left, right in _QUOTES:
        if len(answer) > 2 and answer[0] == left and answer[-1] == right and not (sentence[0] == left and sentence[-1] == right):
            answer = answer[1:-1].strip()
    return answer


def plausible(sentence: str, answer: str) -> bool:
    """Is this the same sentence, corrected? An excuse, a translation or an explanation is not."""
    a, b = norm(sentence), norm(answer)
    if not a or not b:
        return False
    return max(len(a), len(b)) <= 1.4 * min(len(a), len(b)) + 6 and difflib.SequenceMatcher(None, a, b, False).ratio() >= 0.6


def without_halves(passage: str, edits: Sequence[Edit]) -> list[Edit]:
    """Drops a word replaced by an unrelated one right next to a word that the model added or removed.

    For «je sé pas» a model wrote «je ne suis pas»: «sé» → «ne» plus a new «suis». The guard refuses the
    new word, and «je ne pas» is worse than the mistake. A replacement that sounds alike stands alone.
    """
    def moves_words(edit: Edit) -> bool:
        return not edit.original.strip() and _has_word(edit.replacement) or not edit.replacement.strip() and _has_word(edit.original)

    def touching(a: Edit, b: Edit) -> bool:
        first, last = sorted((a, b), key=lambda e: (e.start, e.end))
        return not passage[first.end:last.start].strip()

    moved = [e for e in edits if moves_words(e)]
    return [e for e in edits if e in moved or close_sound(e.original, e.replacement) or norm(e.original) == norm(e.replacement)
            or not _has_word(e.original) or not any(touching(e, m) for m in moved)]


def _has_word(text: str) -> bool:
    return any(c.isalnum() for c in text)


def _only_typography(edit: Edit) -> bool:
    """Models straighten apostrophes, join lines and store «é» as one character. That corrects nothing."""
    old, new = (" ".join(unicodedata.normalize("NFC", s).translate(_SAME).split()) for s in (edit.original, edit.replacement))
    return old == new
