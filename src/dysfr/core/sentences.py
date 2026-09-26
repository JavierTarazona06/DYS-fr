"""Cutting a text into passages for the first engine and into sentences for the AI."""

from __future__ import annotations

import re
from typing import Iterable

from .text import Token, is_word, sentence_starts, tokenize

Span = tuple[int, int]

#: A passage is one request to the first engine. If it fails, only its words stay uncorrected.
PASSAGE_CHARS = 1500
#: Writing without full stops is common here: a longer «sentence» would not fit the model, nor finish soon.
SENTENCE_WORDS = 45
_MARKS = {"«", "“", "‘", '"', "(", "[", "—", "–", "-", "¿", "¡"}


def sentences(text: str) -> list[Span]:
    """Sentences as [start, end), without the blanks around them. Every word belongs to exactly one."""
    tokens = tokenize(text)
    starts = sentence_starts([t.text for t in tokens])
    cuts: list[int] = []
    seen = False
    for i, token in enumerate(tokens):
        if not is_word(token.text):
            continue
        if starts[i] and seen and (tokens[i - 1].text.isspace() or token.text[0].isalpha()):    # not inside «3.5»
            cuts.append(tokens[_opening(tokens, i)].start)
        seen = True
    edges = [0, *cuts, len(text)]
    spans = [_trim(text, a, b) for a, b in zip(edges, edges[1:])]
    return [piece for span in spans if span[0] < span[1] for piece in _shorten(text, span)]


def _opening(tokens: list[Token], i: int) -> int:
    """Opening marks go with the sentence they open, also the ones written with a space after: « Viens ! »"""
    first = i
    while first:
        back = first - 1
        if back and tokens[back].text.isspace() and tokens[back].text in {" ", "\u00a0", "\u202f"}:
            back -= 1
        if tokens[back].text not in _MARKS or back == first - 2 and tokens[back].text not in "«":
            break
        first = back
    return first


def _trim(text: str, start: int, end: int) -> Span:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def _shorten(text: str, span: Span) -> list[Span]:
    """Cut an endless sentence after a comma if there is one near, or before a linking word."""
    words = [t for t in tokenize(text[span[0]:span[1]]) if is_word(t.text)]
    if len(words) <= SENTENCE_WORDS:
        return [span]
    window = text[span[0] + words[SENTENCE_WORDS // 2].start:span[0] + words[SENTENCE_WORDS - 1].end]
    places = list(re.finditer(r"[,;:]\s+", window)) or list(re.finditer(r"\s+(?=(?:et|mais|donc|alors|puis|car|parce)\b)", window))
    cut = span[0] + words[SENTENCE_WORDS // 2].start + (places[-1].end() if places else len(window))
    left, right = _trim(text, span[0], cut), _trim(text, cut, span[1])
    return [left, *_shorten(text, right)] if right[0] < right[1] else [left]


def passages(text: str, limit: int = PASSAGE_CHARS) -> list[Span]:
    """Whole paragraphs together while they fit; a longer paragraph is cut between sentences."""
    pieces: list[Span] = []
    for m in re.finditer(r"[^\r\n]+", text):
        start, end = _trim(text, *m.span())
        if start == end:
            continue
        if end - start <= limit:
            pieces.append((start, end))
        else:
            pieces += [(start + a, start + b) for a, b in sentences(text[start:end])]
    out: list[Span] = []
    for start, end in pieces:
        if out and end - out[-1][0] <= limit:
            out[-1] = (out[-1][0], end)
        else:
            out.append((start, end))
    return out


def holding(spans: Iterable[Span], places: Iterable[Span]) -> list[Span]:
    """The spans that contain, even in part, one of the places."""
    marks = list(places)
    return [(a, b) for a, b in spans if any(s < b and a < e or s == e and a <= s <= b for s, e in marks)]
