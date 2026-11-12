"""Which of the suggestions of an engine to try first.

LanguageTool orders by spelling distance and by how common a word is. The reader wrote by ear: for «froi»
it offers «roi», «foi» and then «froid». The sentence also tells: «a prix le bus» has a problem that
«a pris le bus» has not.
"""

from __future__ import annotations

from math import log1p

from dysfr.contracts import Edit, Lexicon

from .grammar import problems
from .guards import sentence_of
from .sound import close_sound, same_sound, same_sound_loosely
from .text import distance, is_word, sentence_starts, tokenize
from .words import view_of

#: Beyond this the engine is only listing words of the same length.
LOOKED_AT = 12

#: Fitted on 103 real misspellings and 247 synthetic ones. In the 24 realistic sentences of the plan, kept
#: apart, the first choice is right 32 times out of 34; in the order of LanguageTool, 22.
_RANK = -0.88
_SAME_SOUND, _LOOSE_SOUND, _CLOSE_SOUND = 1.09, 1.01, 0.82
_LETTER = -0.33
_EXTRA_WORD, _ELISION = -1.71, -0.89
_PROBLEM = -1.20
_FREQUENCY = 0.183
_NAME, _CAPITAL = -0.47, -0.67


def by_ear(text: str, offer: Edit, lexicon: Lexicon) -> list[str]:
    """The suggestions, best first. If the written word exists, the engine had its reasons: its order stays."""
    options = [w for w in dict.fromkeys((offer.replacement, *offer.alternatives)) if w != offer.original][:LOOKED_AT]
    view = view_of(lexicon)
    old = [t.text for t in tokenize(offer.original) if is_word(t.text)]
    if len(options) < 2 or len(old) != 1 or view[old[0]].chosen:
        return options
    low, high = _sentence(text, offer)

    def score(rank: int, option: str) -> float:
        words = [t.text for t in tokenize(option) if is_word(t.text)]
        whole = [view[w] for w in words if w[-1:] not in "'’"]
        tokens = [t.text for t in tokenize(text[low:offer.start] + option + text[offer.end:high])]
        return (
            _RANK * log1p(rank)
            + _SAME_SOUND * same_sound(offer.original, option)
            + _LOOSE_SOUND * same_sound_loosely(offer.original, option)
            + _CLOSE_SOUND * close_sound(offer.original, option)
            + _LETTER * distance(offer.original.lower(), option.lower())
            + _EXTRA_WORD * sum(1 for w in words[:-1] if w[-1:] not in "'’")
            + _ELISION * (len(words) - len(whole))
            + _PROBLEM * sum(1 for _ in problems(sentence_of(tokens, view)))
            + _FREQUENCY * min((w.frequency for w in whole), default=0)       # «khi en» is as rare as «khi»
            + _NAME * (not whole or whole[-1].name and not whole[-1].common)
            + _CAPITAL * (option[:1].isupper() != offer.original[:1].isupper())
        )

    best = sorted(enumerate(options), key=lambda pair: (-score(*pair), pair[0]))
    return [option for _, option in best]


def _sentence(text: str, offer: Edit) -> tuple[int, int]:
    tokens = tokenize(text)
    opens = sentence_starts([t.text for t in tokens])
    low, high = 0, len(text)
    for token, starts in zip(tokens, opens):
        if starts and is_word(token.text):
            if token.start <= offer.start:
                low = token.start
            elif token.start >= offer.end:
                high = token.start
                break
    return low, high
