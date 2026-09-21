"""Tokens with positions, and the small comparisons every other module of `core` relies on.

Only the standard library is used here and in the whole package: `core` must run without
LanguageTool, Windows or a window.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

_LETTER = "A-Za-zÀ-ÖØ-öø-ÿŒœÆæ\u0300-\u036f"

#: Every character belongs to exactly one token, so joining the tokens gives the text back.
#: Links, addresses and blanks the writer left on purpose are single tokens: they are never split.
_TOKEN = re.compile(
    r"\s+"
    r"|https?://\S+|www\.\S+"
    r"|\w[\w.+-]*@[\w.-]+\.[A-Za-z]{2,}"
    r"|_{2,}|\.{2,}|…"
    rf"|[{_LETTER}]+['’]"
    r"|[\w\u0300-\u036f]+(?:-[\w\u0300-\u036f]+)*"
    r"|[^\w\s]"
)
_ATOMIC = re.compile(r"\.\.|…|__|https?://|www\.|@")
_ABBREVIATIONS = {"m", "mm", "mme", "mmes", "mlle", "dr", "pr", "me", "st", "ste", "av", "bd", "etc", "p", "n", "tel"}
_OPENERS = " \t\u00a0\u202f«\"“‘(-–—•*"


@dataclass(frozen=True)
class Token:
    text: str
    start: int
    end: int


def tokenize(text: str) -> list[Token]:
    return [Token(m.group(), m.start(), m.end()) for m in _TOKEN.finditer(text)]


def is_word(token: str) -> bool:
    return token[:1].isalnum() or (token[:1] == "_" and token.strip("_") != "")


def is_atomic(token: str) -> bool:
    """A link, an address or a blank left on purpose."""
    return bool(_ATOMIC.search(token))


@lru_cache(maxsize=16384)
def strip_accents(text: str) -> str:
    if text.isascii():
        return text
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


@lru_cache(maxsize=16384)
def norm(text: str) -> str:
    """Lowercase letters and digits only: «J'ai», «jai» and «j ai» compare equal, and so do «œ» and «oe»."""
    flat = strip_accents(text.lower()).replace("œ", "oe").replace("æ", "ae")
    return "".join(c for c in flat if c.isalnum())


def bare(token: str) -> str:
    """The token without its final apostrophe."""
    return token.rstrip("'’")


def edit_budget(word: str) -> int:
    """How many typing slips still count as the same word."""
    return 1 if len(word) <= 4 else 2 if len(word) <= 10 else 3


def distance(a: str, b: str) -> int:
    """Edit distance where swapping two neighbouring letters costs one: «trian» → «train»."""
    if a == b:
        return 0
    while a and b and a[-1] == b[-1]:
        a, b = a[:-1], b[:-1]
    skip = 0
    while skip < min(len(a), len(b)) and a[skip] == b[skip]:
        skip += 1
    a, b = a[skip:], b[skip:]
    if not a or not b:
        return len(a) + len(b)
    older: list[int] = []
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1):
            best = min(row[j] + 1, new[-1] + 1, row[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                best = min(best, older[j - 2] + 1)
            new.append(best)
        older, row = row, new
    return row[-1]


def near(a: str, b: str, limit: int) -> bool:
    return abs(len(a) - len(b)) <= limit and distance(a, b) <= limit


def sentence_starts(tokens: list[str]) -> list[bool]:
    """For each token, whether a word placed there would open a sentence."""
    out, before, last_word, newline = [], "", "", False
    for token in tokens:
        out.append(_opens(before, last_word, newline))
        if token.isspace():
            newline = newline or "\n" in token or "\r" in token
            continue
        if is_word(token):
            last_word = token
        if token.strip(_OPENERS):
            before, newline = token, False
    return out


def _opens(before: str, last_word: str, newline: bool) -> bool:
    if not before:
        return True
    if before.startswith("..") or before == "…":
        return newline
    if before == "." and norm(last_word) in _ABBREVIATIONS and not newline:
        return False
    return newline or before in {".", "!", "?"}
