"""Words that sound like one that does not exist, for when LanguageTool does not offer them.

LanguageTool looks for words a letter or two away. Writing with dyslexia is phonetic: for «fesait» it
offers sixteen words and none is «faisait»; for «quil», thirty-nine and none is «qu'il». Here each sound
is respelled in the other ways French writes it, and what the dictionary knows is offered too.

It only proposes. The choice is made by ear and by sentence in the core, and the guard has the last word.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Iterator, Mapping, Sequence

from dysfr.contracts import Lexicon

#: Rare words sound like almost anything: a suggestion below this is noise.
COMMON = 8
MOST = 4

# (what was written, how else that sound is spelled). Only pairs a reader would pronounce the same, or nearly.
_SPELLINGS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("e(?=s[aeiouyéè])", ("ai",)),                                    # «fesait», «fesons»
    ("e", ("é", "è", "ê")), ("é", ("e", "è", "ê", "ai")), ("è", ("ê", "ai", "ei", "e", "é")), ("ê", ("è", "ai")),
    ("é$|è$", ("er", "ez", "ée", "és", "ait", "ais", "ai", "et", "aient")),
    ("eau", ("au", "o")), ("au", ("o", "eau")), ("(?<![aeo])o(?![uinm])", ("au", "eau", "ô")), ("a", ("â", "à")), ("u", ("û", "ù")),
    ("an", ("en", "am")), ("en", ("an", "em")), ("on(?=[bp])", ("om",)), ("in", ("ain", "ein", "im")), ("ain", ("in", "ein")),
    ("eu", ("œu",)), ("i", ("y", "î")), ("y", ("i",)),
    ("ss", ("s", "c", "ç", "sc")), ("(?<!s)s(?!s)", ("ss", "c", "ç", "sc")), ("c(?=[eiyéèê])", ("s", "ss", "sc")), ("sion", ("tion",)),
    ("k", ("c", "qu", "ch")), ("qu", ("c", "k")), ("c(?=[aou])", ("qu", "k")), ("z", ("s",)),
    ("f", ("ph",)), ("j", ("g", "ge")), ("g(?=[ei])", ("j",)),
    ("(?<=[aeiouyéèê])([lmnrtpcfdg])(?=[aeiouyéèêlr])", (r"\1\1",)), (r"([lmnrtpcfdgb])\1", (r"\1",)),
    ("^(?=[aeiouyéèê])", ("h",)), ("^h", ("",)),
    ("$", ("s", "t", "e", "d", "x", "p", "es", "ts", "ds", "ent")), ("(?<=..)[estxd]$", ("",)),
)
_RULES = tuple((re.compile(pattern), others) for pattern, others in _SPELLINGS)

#: «quil», «lopital», «sété»: the start as it was written, the article or pronoun, and what may follow it.
_ELISIONS = (
    ("qu", "qu'", "that"), ("k", "qu'", "that"), ("l", "l'", "noun"), ("d", "d'", "noun"), ("j", "j'", "I"),
    ("m", "m'", "verb"), ("t", "t'", "verb"), ("s", "s'", "verb"), ("n", "n'", "verb"), ("s", "c'", "be"), ("c", "c'", "be"),
)
_OPEN = "aeiouyhéèêâîôûœ"
_FOLLOWS = {"that": {"il", "ils", "elle", "elles", "on", "un", "une"}, "be": {"est", "était", "étaient"}}
#: With two sounds written shorter or longer. «cuisinié» cannot be «c'était», so nobody respells it to find out.
_LONGEST = {kind: max(map(len, words)) + 2 for kind, words in _FOLLOWS.items()}


def _may_follow(kind: str, word: str, lexicon: Lexicon) -> bool:
    """«j'ai», not «j'et»; «l'hôpital», not «l'au». `word` is known to the dictionary."""
    if kind in _FOLLOWS:
        return word in _FOLLOWS[kind]
    tags = [tag.split() for _, tag in lexicon.entries(word)]
    if kind == "noun":
        return any(tag[0] == "N" and "p" not in tag for tag in tags)
    person = {"1"} if kind == "I" else {"1", "2", "3"}
    return any(tag[0] == "V" and "imp" not in tag and person & set(tag) and (kind != "I" or "s" in tag) for tag in tags)


def respelled(word: str) -> Iterator[str]:
    """Every word with one sound written in another way."""
    for pattern, others in _RULES:
        for found in pattern.finditer(word):
            for other in others:
                yield word[:found.start()] + found.expand(other) + word[found.end():]


class Heard:
    """Remembers the last words, because the second round asks for many of the same."""

    def __init__(self, lexicon: Lexicon) -> None:
        self._lexicon = lexicon
        self.like = lru_cache(maxsize=512)(self._like)

    def _like(self, written: str) -> tuple[str, ...]:
        """At most MOST words, the most likely first. The capital of the first letter is kept."""
        word = written.lower()
        if not 2 <= len(word) <= 20 or not word.isalpha():
            return ()
        found: dict[str, tuple[int, int]] = {}
        for form, changes in self._known(word):
            found.setdefault(form, (changes, -self._lexicon.frequency(form)))
        for start, prefix, kind in _ELISIONS:
            rest = word[len(start):]
            if word.startswith(start) and rest and rest[0] in _OPEN and len(rest) <= _LONGEST.get(kind, 20):
                # «sétait» is «s'était», but «mété» is not «m'était»: that would be two guesses.
                for form, changes in self._known(rest, as_written=kind == "verb"):
                    if form[0] in _OPEN and _may_follow(kind, form, self._lexicon):
                        found.setdefault(prefix + form, (changes + 1, -self._lexicon.frequency(form)))
        best = sorted(found, key=lambda w: found[w])[:MOST]
        return tuple(w[0].upper() + w[1:] if written[0].isupper() else w for w in best)

    def _known(self, word: str, as_written: bool = False) -> Iterator[tuple[str, int]]:
        """Common words with up to two sounds respelled, and how many."""
        once = {} if as_written else dict.fromkeys(respelled(word))
        twice = dict.fromkeys(form for one in once for form in respelled(one))
        for changes, forms in enumerate(([word], once, twice)):
            for form in forms:
                if self._lexicon.frequency(form) >= COMMON:
                    yield form, changes
