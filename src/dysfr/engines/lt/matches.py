"""From LanguageTool's matches to `Edit`: what each suggestion really changes, and in which order to try them.

Pure functions. Whether an edit is safe is not decided here: that is `dysfr.core.judge_all`. Only three
kinds of match are dropped, because no version of them is a correction: matters of style, facts, and
two rules known to do harm.
"""
from __future__ import annotations

import unicodedata
from typing import Any, Callable, Iterable, Mapping, Sequence

from dysfr.contracts import Edit, Lexicon
from dysfr.core.align import kind_of as likely_kind
from dysfr.core.sound import close_sound, same_sound
from dysfr.core.text import bare, distance, is_word, norm, strip_accents, tokenize

Match = Mapping[str, Any]

#: Suggestions kept per match, after ordering. Further down LanguageTool is guessing.
SUGGESTIONS = 12

#: A word cut in two needs both pieces to be common («une pomme»), or «nuos» becomes «nu os».
_COMMON = 11
#: Looking alike is only a reason when the suggestion is not a rare word («khange» is not «khâgne»).
_USUAL = 6

#: Collapses "..." into ".", and a sentence left open on purpose comes back closed (TODO-10 of 0.1).
#: Reads "mais" written "mes" as the verb "mets" (TODO-15 of 0.1). Both are in docs/archive/TODO-0.1.md.
_HARMFUL_RULES = {"DOUBLE_PUNCTUATION", "MAIS_MES"}
#: Its advice is about facts: it changes the day of the week to match the date.
_FACTS = {"SEMANTICS"}
#: Filed under style by LanguageTool, but «le le chat» is a slip.
_SLIPS = {"FRENCH_WORD_REPEAT_RULE"}

#: Rules that turn «a» into «à», and rules that need that «a» to be the verb *avoir*.
_A_ACCENT_RULES = {"A_ACCENT", "A_A_ACCENT", "A_A_ACCENT2"}
_AVOIR_PARTICIPLE_RULES = {"AUX_AVOIR", "AUX_AVOIR_VCONJ", "R_VAVOIR_VINF"}

#: Endings French does not pronounce.
_SILENT_ENDINGS = {"", "s", "x", "e", "es", "nt", "ent"}

_HOMOPHONES = {"CAT_HOMONYMES_PARONYMES", "CAT_TOURS_CRITIQUES"}
_SPELLING = {"TYPOS", "MULTITOKEN_SPELLING", "CASING", "CAT_MAJUSCULES", "CAT_MARQUES_DE_COMMERCE", "MISC"}


def to_edits(text: str, matches: Iterable[Match], lexicon: Lexicon, order: str = "sound",
             heard: Callable[[str], Sequence[str]] = lambda word: ()) -> list[Edit]:
    """Edits over `text`, in codepoints. `order` is "sound" or "lt" (LanguageTool's own ranking).

    `heard` gives, for a word that does not exist, words that sound like it (`heard.Heard.like`).
    """
    usable = [m for m in matches if _is_correction(m)]
    at = codepoints(text) if usable else []
    spans = [(at[m["offset"]], at[m["offset"] + m["length"]], m) for m in usable]
    out: list[Edit] = []
    for start, end, match in _without_contradictions(text, spans):
        out += _offers(text, start, end, match, lexicon, order, heard)
    return out


def composed(text: str) -> tuple[str, list[int]]:
    """The text with each accent joined to its letter, and where every character comes from in `text`.

    Text pasted from a PDF or a Mac often brings «e» and «´» apart. LanguageTool takes those words for
    mistakes, and its correction looks the same on the screen.
    """
    parts: list[str] = []
    origin: list[int] = []
    start = 0
    for end in range(1, len(text) + 1):
        if end == len(text) or not unicodedata.combining(text[end]):
            part = unicodedata.normalize("NFC", text[start:end])
            parts.append(part)
            origin += [start] * len(part)
            start = end
    return "".join(parts), [*origin, len(text)]


def codepoints(text: str) -> list[int]:
    """`at[i]` is the codepoint where the UTF-16 unit `i` falls; it also covers the end of the text."""
    at: list[int] = []
    for index, char in enumerate(text):
        at += [index] * (2 if ord(char) > 0xFFFF else 1)
    return [*at, len(text)]


def _is_correction(match: Match) -> bool:
    rule = match["rule"]
    if not match["replacements"] or rule["id"] in _HARMFUL_RULES or rule["category"]["id"] in _FACTS:
        return False
    return rule.get("issueType") != "style" or rule["id"] in _SLIPS


def _without_contradictions(text: str, spans: Sequence[tuple[int, int, Match]]) -> list[tuple[int, int, Match]]:
    """LanguageTool judges each match alone: on «a change» it proposes both «à» and «changé» (TODO-15 of 0.1)."""
    participles = {start for start, _, m in spans if m["rule"]["id"] in _AVOIR_PARTICIPLE_RULES}
    participles |= {end - len(text[start:end].split()[-1]) for start, end, m in spans
                    if m["rule"]["id"] in _AVOIR_PARTICIPLE_RULES and text[start:end].split()}

    def next_word(end: int) -> int:
        return end + len(text[end:]) - len(text[end:].lstrip())

    return [(start, end, m) for start, end, m in spans
            if m["rule"]["id"] not in _A_ACCENT_RULES or next_word(end) not in participles]


def _offers(text: str, start: int, end: int, match: Match, lexicon: Lexicon, order: str,
            heard: Callable[[str], Sequence[str]]) -> list[Edit]:
    """One edit per stretch that really changes: «Je sui» → «Je suis» only touches «sui».

    Suggestions that touch other words («mon habitude» / «mes habitudes») become a second offer with
    less confidence, so the card of the first one does not mark words that stay the same.
    """
    original, rule = text[start:end], match["rule"]
    offered = [r["value"] for r in match["replacements"]]
    if has_unknown_word(original, lexicon):
        # Only to fill a gap, except «quil», for which it offers «quille». Not every apostrophe: «dor» is «dort», not «d'or».
        gap = not any(same_sound(original, w) for w in offered)
        offered += [w for w in heard(original) if gap or w.lower().startswith("qu'") and w.replace("'", "") == original]
    options = [w for w in dict.fromkeys(offered) if w != original and not _stray_letter(original, w)]
    options = ranked(original, options, lexicon, order)[:SUGGESTIONS]
    windows: dict[tuple[int, int], list[str]] = {}
    for option in options:
        low, high, new = trim(original, option)
        windows.setdefault((low, high), []).append(new)
    out = []
    for place, ((low, high), words) in enumerate(windows.items()):
        old, best = original[low:high], words[0]
        confidence = _confidence(old, best, len(options) == 1, lexicon)
        out.append(Edit.make(text, start + low, start + high, best, source=f"lt:{rule['id']}",
                             kind=kind_of(old, best, rule["category"]["id"]),
                             confidence=round(max(confidence - 0.1 * place, 0.1), 2), alternatives=words[1:]))
    return out


def _stray_letter(original: str, option: str) -> bool:
    """«Malo» → «Mal o»: a cut that leaves a letter alone, unless it is a word («a», «à», «y»)."""
    pieces = option.split()
    return len(pieces) > len(original.split()) and any(len(p) == 1 and p.isalpha() and p.lower() not in "aày" for p in pieces)


def _confidence(original: str, best: str, only: bool, lexicon: Lexicon) -> float:
    """Which of two overlapping offers wins. It says nothing about safety."""
    if has_unknown_word(original, lexicon):
        return (0.95, 0.85, 0.6, 0.5)[_likeness(original, best, lexicon)[0]]
    return 0.9 if only or _only_silent_endings(original, best) else 0.75


# --- Order of the suggestions -------------------------------------------------------------------

def ranked(original: str, options: Sequence[str], lexicon: Lexicon, order: str = "sound") -> list[str]:
    """The most likely suggestion first.

    LanguageTool ranks by letters, and writing with dyslexia is phonetic: for «vieu» it puts «lieu»
    ahead of «vieux». A word that does not exist is ordered by likeness. For words that do exist
    LanguageTool's order stands, because its reasons are grammatical.
    """
    if order == "sound" and has_unknown_word(original, lexicon):
        return sorted(options, key=lambda w: _likeness(original, w, lexicon))       # stable: ties keep the order
    return _silent_first(original, list(options))


def has_unknown_word(text: str, lexicon: Lexicon) -> bool:
    words = [t.text for t in tokenize(text) if is_word(t.text) and not t.text[0].isdigit() and bare(t.text) == t.text]
    return any(not lexicon.entries(w) and not lexicon.entries(w.lower()) for w in words)


def _likeness(original: str, option: str, lexicon: Lexicon) -> tuple[int, int, int]:
    """(kind of likeness, letters that change, how rare it is): the smallest goes first.

    0: the same letters, the same sound, or two neighbours swapped («trian» → «train»).
    1: nearly the same sound. 2: anything else. 3: a name nobody wrote, or a word cut into odd pieces.
    """
    old, new = original.split(), option.split()
    known = _frequency(option, lexicon)
    if len(old) != len(new):
        kind = 2 if norm(original) != norm(option) else 0 if known >= _COMMON else 3
    elif any(b[:1].isupper() and not a[:1].isupper() and not _same_letters(a, b) for a, b in zip(old, new)):
        kind = 3
    else:
        kind = max((_alike(a, b, known) for a, b in zip(old, new)), default=2)
    # Cutting a word counts as two letters: for «doné», «donné» goes before «do né».
    letters = distance(norm(original), norm(option)) + 2 * (len(new) > len(old))
    # A capital nobody wrote is a change too: for «seur», «sœur» goes before the surname «Seur».
    letters += any(_drops_accent(a, b) or b[:1].isupper() and not a[:1].isupper() for a, b in zip(old, new))
    return kind, letters, -known


def _same_letters(a: str, b: str) -> bool:
    return norm(a) == norm(b) and not _drops_accent(a, b)


def _drops_accent(a: str, b: str) -> bool:
    """An accent that was written was heard: «alé» is not «ale»."""
    return norm(a) == norm(b) and len(a) == len(b) and any(
        x != strip_accents(x) and y == strip_accents(y) for x, y in zip(a, b))


def _alike(a: str, b: str, frequency: int) -> int:
    x, y = norm(a), norm(b)
    if _same_letters(a, b) or x != y and same_sound(a, b):
        return 0
    if frequency < _USUAL:
        return 2
    if distance(x, y) == 1 and sorted(x) == sorted(y):
        return 0
    return 1 if close_sound(a, b) else 2


def _frequency(words: str, lexicon: Lexicon) -> int:
    """Of the least frequent word, 0 to 26. Elided articles do not count."""
    pieces = [bare(t.text) for t in tokenize(words) if is_word(t.text) and bare(t.text) == t.text]
    return min((max(lexicon.frequency(p), lexicon.frequency(p.lower())) for p in pieces), default=0)


def _silent_first(original: str, options: list[str]) -> list[str]:
    """«mes habitude»: «mes habitudes» before «mon habitude», which changes a word that was pronounced.

    When none, or more than one, keeps the pronunciation, the evidence is outside the span and the
    order is left alone.
    """
    kept = [w for w in options if _only_silent_endings(original, w)]
    return kept + [w for w in options if w not in kept] if len(kept) == 1 else options


def _only_silent_endings(original: str, option: str) -> bool:
    old, new = original.split(), option.split()
    return len(old) == len(new) and all(_silent_difference(a, b) for a, b in zip(old, new))


def _silent_difference(a: str, b: str) -> bool:
    short, long = sorted((norm(a), norm(b)), key=len)
    return long.startswith(short) and long[len(short):] in _SILENT_ENDINGS


# --- What changes, and of what kind -------------------------------------------------------------

def trim(original: str, option: str) -> tuple[int, int, str]:
    """[low, high) of `original` without the whole words, signs and spaces both sides share."""
    old, new = tokenize(original), tokenize(option)
    low = 0
    while low < min(len(old), len(new)) and old[low].text == new[low].text:
        low += 1
    tail = 0
    while tail < min(len(old), len(new)) - low and old[-1 - tail].text == new[-1 - tail].text:
        tail += 1
    kept_old, kept_new = old[low:len(old) - tail], new[low:len(new) - tail]
    if not kept_old or not kept_new:            # a pure insertion or deletion keeps the word next to it
        return 0, len(original), option
    return kept_old[0].start, kept_old[-1].end, option[kept_new[0].start:kept_new[-1].end]


def kind_of(original: str, replacement: str, category: str) -> str:
    """One of `contracts.KINDS`: what the letters say, and where they say nothing, LanguageTool's category."""
    old, new = ([t.text for t in tokenize(s) if is_word(t.text)] for s in (original, replacement))
    if old == new:
        return "puntuacion"
    kind = likely_kind(original, replacement)
    if kind not in ("ortografia", "concordancia"):
        return kind
    if category in _HOMOPHONES:
        return "homofono"
    return "ortografia" if category in _SPELLING or norm(original) == norm(replacement) else "concordancia"
