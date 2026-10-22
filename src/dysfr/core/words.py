"""What the French dictionary says about a word, reduced to the features the guard asks for.

Lookups are remembered per lexicon: the same words come back dozens of times while one sentence is
judged. The memory holds single words, never sentences, and is emptied when it grows.
"""

from __future__ import annotations

import re
import unicodedata
import weakref
from dataclasses import dataclass

from dysfr.contracts import Lexicon

from .text import bare, norm

_MEMORY = 20000
_RARE = 5                         # «khat», «tain»: known to the dictionary, more often a slip than a choice

ELIDED = {"aujourd", "j", "l", "d", "m", "t", "s", "n", "c", "qu", "jusqu", "lorsqu", "puisqu", "quelqu", "presqu", "quoiqu"}

SINGULAR, PLURAL = "s", "p"
ALL = frozenset((g, n) for g in "mf" for n in "sp")
_M_S, _F_S = frozenset({("m", "s")}), frozenset({("f", "s")})
_S, _P = frozenset({("m", "s"), ("f", "s")}), frozenset({("m", "p"), ("f", "p")})
_NONE: frozenset = frozenset()

#: Determiners by hand: the dictionary lists many of them as nouns or pronouns too.
DETERMINERS = {
    "le": _M_S, "la": _F_S, "l": _S, "les": _P, "un": _M_S, "une": _F_S, "des": _P, "du": _M_S, "au": _M_S, "aux": _P,
    "ce": _M_S, "cet": _M_S, "cette": _F_S, "ces": _P, "mon": _S, "ton": _S, "son": _S, "ma": _F_S, "ta": _F_S, "sa": _F_S,
    "mes": _P, "tes": _P, "ses": _P, "notre": _S, "votre": _S, "nos": _P, "vos": _P, "leur": _S, "leurs": _P,
    "quel": _M_S, "quelle": _F_S, "quels": frozenset({("m", "p")}), "quelles": frozenset({("f", "p")}),
    "chaque": _S, "quelque": _S, "quelques": _P, "plusieurs": _P, "aucun": _M_S, "aucune": _F_S,
}
#: Words whose stray noun reading («un a», «le son», «la note la») would only cause noise.
_NOT_NOUNS = set(
    "a as ai y en la le les un une tu il on son ton mon est et ou or car si ni pas plus point que qui ne me te se ce ca "
    "sa ma ta mes tes ses ces nos vos par pour sur sous dans avec sans vers chez donc mais ici bien mal tout tous sont ont "
    "etes sommes etait ete etre avoir faut soit moi toi soi lui eux nous vous elle elles ils je de du des au aux leur "
    "leurs quand comme puis tres trop peu aussi deja hier tot tard c d j l m n s t qu".split()
)


@dataclass(frozen=True, slots=True)
class Word:
    text: str
    n: str                                        # letters only, no accents
    form: str                                     # lower case, accents kept, no apostrophe
    entries: frozenset[tuple[str, str]]
    lemmas: frozenset[str]
    known: bool                                   # the dictionary has it
    chosen: bool                                  # known and not rare: believe it was written on purpose
    name: bool
    common: bool                                  # known as something other than a proper name
    finite: frozenset[str]                        # {"3s", "3p"...}, imperative excluded
    infinitive: bool
    participle: frozenset[tuple[str, str]]        # gender and number of the past participle
    noun: frozenset[tuple[str, str]]
    adjective: frozenset[tuple[str, str]]
    determiner: frozenset[tuple[str, str]]
    frequency: int                                # 0 unknown, 1 no data, then from 2 (rare) to 26
    adverb: bool
    verb_only: bool                               # nothing but a verb form

    @property
    def verb(self) -> bool:
        return bool(self.finite or self.participle or self.infinitive)

    @property
    def past(self) -> bool:
        """A participle in «-é», which the dictionary also lists as an adjective: «mangé», «terminées»."""
        return bool(self.participle) and not (self.finite or self.infinitive or self.noun or self.adverb) and self.form.rstrip("es")[-1:] == "é"

    @property
    def subjunctive(self) -> bool:
        """Conjugated, and only in the subjunctive: «voie», «aies»."""
        tags = [t.split() for _, t in self.entries if t.startswith("V ")]
        return bool(self.finite) and all("sub" in t for t in tags if not {"inf", "ppa", "ppr", "imp"} & set(t))


def _gender_number(parts: set[str]) -> set[tuple[str, str]]:
    genders = "mf" if "e" in parts or not parts & {"m", "f"} else [g for g in "mf" if g in parts]
    numbers = "sp" if "sp" in parts or not parts & {"s", "p"} else [n for n in "sp" if n in parts]
    return {(g, n) for g in genders for n in numbers}


class View:
    """A lexicon seen through `Word`."""

    def __init__(self, lexicon: Lexicon) -> None:
        self._lexicon = lexicon
        self._words: dict[str, Word] = {}

    def __getitem__(self, token: str) -> Word:
        word = self._words.get(token)
        if word is None:
            if len(self._words) >= _MEMORY:
                self._words.clear()
            word = self._words[token] = self._look_up(token)
        return word

    def _forms(self, w: str) -> list[str]:
        low = w.lower()
        forms = [low] if low == w else [low, w]
        for f in list(forms):
            for a, b in (("oe", "œ"), ("œ", "oe"), ("ae", "æ"), ("æ", "ae")):
                if a in f:
                    forms.append(f.replace(a, b))
        return forms

    def _look_up(self, token: str) -> Word:
        w = unicodedata.normalize("NFC", bare(token)).replace("’", "'")
        low, n = w.lower(), norm(w)
        forms = self._forms(w)
        entries = {e for f in forms for e in self._lexicon.entries(f)}
        frequency = max((self._lexicon.frequency(f) for f in forms), default=0)
        elided = token[-1:] in "'’"
        if elided:
            entries = set()
        known = low in ELIDED if elided else bool(entries) or low == "hui"
        if not known and not elided and "-" in w:
            known = all(self[p].known for p in w.split("-") if p)
        finite, participle, noun, adjective, infinitive, adverb, other = set(), set(), set(), set(), False, False, False
        for _, tag in entries:
            parts = tag.split()
            head = parts[0] if parts else ""
            if head == "V":
                if "inf" in parts:
                    infinitive = True
                elif "ppa" in parts:
                    participle |= _gender_number(set(parts[2:]))
                elif "ppr" not in parts and "imp" not in parts:
                    finite.add("".join(parts[-2:]))
            elif head == "N" and n not in _NOT_NOUNS:
                noun |= _gender_number(set(parts[1:]))
            elif head == "J" and n not in {"sur", "sauf"}:
                adjective |= _gender_number(set(parts[1:]))
            elif head == "A":
                adverb = True
            elif head != "Z" and not (head == "N"):
                other = True
        determiner = DETERMINERS.get(n if n != "ca" else "", _NONE) if low not in {"dû", "là"} else _NONE
        if not determiner and n != "de" and any(t.split()[0] == "D" for _, t in entries if t):
            determiner = frozenset(g for _, t in entries if t.startswith("D ") for g in _gender_number(set(t.split()[1:])))
        name = any(t.startswith("Z") for f in {w} for _, t in self._lexicon.entries(f))
        verb = bool(finite or participle or infinitive)
        common = elided or any(not t.startswith("Z") for _, t in entries)
        return Word(
            text=token, n=n, form=low, entries=frozenset(entries), lemmas=frozenset(l for l, _ in entries), known=known,
            chosen=known and (elided or "-" in w or frequency == 1 or frequency > _RARE or verb), name=name, common=common,
            finite=frozenset(finite), infinitive=infinitive, participle=frozenset(participle), noun=frozenset(noun),
            adjective=frozenset(adjective), determiner=determiner, frequency=26 if elided and known else frequency, adverb=adverb,
            verb_only=verb and not (noun or adjective or adverb or other or determiner),
        )


_VIEWS: "weakref.WeakKeyDictionary[object, View]" = weakref.WeakKeyDictionary()


def view_of(lexicon: Lexicon) -> View:
    """The remembered view of a lexicon, or a fresh one if the object cannot be remembered."""
    try:
        view = _VIEWS.get(lexicon)
        if view is None:
            view = _VIEWS[lexicon] = View(lexicon)
        return view
    except TypeError:
        return View(lexicon)


def same_inflection(a: Word, b: Word) -> bool:
    """The same word in the same tense: only gender, number or person change."""
    def core(tag: str) -> tuple[str, ...]:
        return tuple(p for p in tag.split() if p not in {"m", "f", "e", "s", "p", "sp", "1", "2", "3"})
    return any(l1 == l2 and core(t1) == core(t2) for l1, t1 in a.entries for l2, t2 in b.entries)


NUMBERS = set(
    "zero deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize vingt trente quarante "
    "cinquante soixante cent mille million milliard premier premiere second seconde demi demie double triple quart tiers "
    "dizaine douzaine quinzaine vingtaine trentaine centaine millier moitie".split()
)
CALENDAR = set(
    "lundi mardi mercredi jeudi vendredi samedi dimanche janvier fevrier mars avril mai juin juillet aout septembre "
    "octobre novembre decembre midi minuit hier demain aujourdhui matin soir".split()
)
_ORDINAL = re.compile(r"iemes?$")


def number_of(n: str) -> str | None:
    """The number a word stands for, whatever its plural."""
    if n != "trois" and n[:-1] in NUMBERS and n.endswith("s"):
        return n[:-1]
    if n in NUMBERS:
        return n
    return "ord" + n.rstrip("s") if _ORDINAL.search(n) else None


def calendar_of(n: str) -> str | None:
    if n in CALENDAR:
        return n
    return n[:-1] if n.endswith("s") and n != "mais" and n[:-1] in CALENDAR else None
