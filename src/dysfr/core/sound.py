"""How a French spelling sounds, roughly.

Writing with dyslexia is largely phonetic: «kan» for «quand», «vréman» for «vraiment». Those are far
apart in letters and equal in sound. A few ordered rules are enough to tell that; this is not a
phonetiser and it never decides what a word *is*.

Double consonants are reduced **before** looking for nasal vowels. The first version of the product did
it afterwards, so «koman» and «comment» got different keys.
"""

from __future__ import annotations

import re
from functools import lru_cache

from .text import near, norm, strip_accents

#: "#" stands for a mute ending: it is not heard, but «bonne» has no nasal vowel and «glace» a soft c because of it.
_VOWEL = "aeiouyEAOI#"
_RULES = [
    (re.compile(pattern), result)
    for pattern, result in (
        (r"ss", "ß"),
        (r"([bcdfgklmnprtvz])\1+", r"\1"),
        (r"eau|au", "o"),
        (r"ph", "f"),
        (r"cqu|qu|ck|q", "k"),
        (r"c(?=[eiyE#])", "ß"),
        (r"ch", "C"),
        (r"c", "k"),
        (r"gu(?=[eiyE#])", "G"),
        (r"ge(?=[aou])", "j"),
        (r"g(?=[eiyE#])", "j"),
        (r"h", ""),
        (r"œu|oeu", "eu"),
        (r"oi", "wa"),
        (r"ou", "u"),
        (rf"(?:ain|ein|aim|in|im|un)(?![{_VOWEL}])", "I"),
        (rf"(?:en|an|em|am)(?![{_VOWEL}])", "A"),
        (rf"(?:on|om)(?![{_VOWEL}])", "O"),
        (r"ai|ei", "E"),
        (r"y", "i"),
        (r"(?<=[aeiouwEAOI])s(?=[aeiouwEAOI#])", "z"),
        (r"ß", "s"),
        (r"G", "g"),
    )
]
_E_ENDINGS = re.compile(r"(?<=.)(?:er|ez|ets|Ees|Ee|Es|et|est|es|ait|ais|aient|ai)$")
#: «mer», «cher», «fers»: when the only vowel is the «e» of «-er», the «r» is heard.
_HEARD_ER = re.compile(r"([^aeiouyE]+)er(s?)")
_MUTE_AFTER_CONSONANT = re.compile(r"(?<=[^aeiouyE])(?:es|e|ent)$")
_STRICT_TAIL = re.compile(r"(?<=.)(?:e|es|[stdxzp]+)$")
_LOOSE_TAIL = re.compile(r"(?<=.)(?:ct|es|e|ent|[stdxzp]+)$")

#: Small grammatical words that sound the same whatever the rules above say.
_GRAMMATICAL = [
    frozenset(group.split())
    for group in (
        "et est es ai ait aies", "c s", "ces ses cest sest sait sais", "ce se", "sa ca", "son sont", "on ont",
        "mes mais met mets", "peu peut peux", "tes tait test", "a as", "ni ny", "tant temps t'en",
        "dans den", "sans sen cent", "quand quant quen", "si sy", "leur leurs", "tout tous", "ma mas", "la las",
        "mon mont", "ton tont", "quel quelle quels quelles quelle",
    )
]


@lru_cache(maxsize=16384)
def key(word: str, strict: bool = True) -> str:
    """`strict` tells «port» from «porte» and «poisson» from «poison»; loose forgives wrong mute endings."""
    w = word.lower().replace("ç", "ß").replace("-", "").replace("'", "").replace("’", "")
    w = strip_accents(re.sub("[éèêë]", "E", w).replace("ã", "A"))
    w = "".join(c for c in w if c.isalpha())
    if heard := _HEARD_ER.fullmatch(w):                       # «frer» is «frère», not «fret»
        w = heard[1] + "Er" + heard[2]
    elif len(w) > 2 or w in {"ai", "es"}:
        w = _E_ENDINGS.sub("E", w)
    elif w == "et":
        w = "E"
    mute = _MUTE_AFTER_CONSONANT.search(w)
    if strict and mute and len(w) > 3:
        w = w[: mute.start()] + "#"
    else:
        w = (_STRICT_TAIL if strict else _LOOSE_TAIL).sub("", re.sub(r"ngts?$", "n", w))
    for pattern, result in _RULES:
        w = pattern.sub(result, w)
    if strict:
        return w.replace("#", "")
    return re.sub(r"[stdxzp#]+$", "", w) or w


@lru_cache(maxsize=16384)
def _keys(word: str, strict: bool) -> frozenset[str]:
    """«-ment» is pronounced in «vraiment» and mute in «ils aiment»: both readings count."""
    found = {key(word, strict)}
    ending = re.search(r"m(?:ent|an|en|ant)$", word.lower())
    if ending:
        found.add(key(word[: ending.start()] + "mã", strict))
    if len(word) > 4 and word.lower().endswith("es"):        # «les» is heard, the end of «choses» is not
        found.add(key(word[:-1], strict))
    if "fais" in word.lower():                                # «faisait», «faisons»: the «ai» sounds like «fesait»
        found.add(key(re.sub(r"fais(?=[aeiou])", "fes", word.lower()), strict))
    if re.fullmatch(r"[^aeiouyéèê]+ent", word.lower()):       # «sent», «lent»: the only vowel is not a mute ending
        found.add(key(word[:-1], strict))
    return frozenset(found - {""})


def is_grammatical_pair(a: str, b: str) -> bool:
    x, y = norm(a), norm(b)
    return any(x in group and y in group for group in _GRAMMATICAL) or (x == y and a.lower() != b.lower() and len(x) <= 2)


def same_sound(a: str, b: str) -> bool:
    return bool(_keys(a, True) & _keys(b, True)) or is_grammatical_pair(a, b)


def same_sound_loosely(a: str, b: str) -> bool:
    return bool(_keys(a, False) & _keys(b, False))


@lru_cache(maxsize=16384)
def _plain_keys(word: str) -> frozenset[str]:
    """Without the differences a phonetic writer leaves out: «etait» for «était», «osi» for «aussi»."""
    return frozenset(k.replace("E", "e").replace("z", "s") for k in _keys(word, False))


def close_sound(a: str, b: str) -> bool:
    x, y = _plain_keys(a), _plain_keys(b)
    return bool(x & y) or any(min(len(p), len(q)) >= 4 and near(p, q, 1) for p in x for q in y)
