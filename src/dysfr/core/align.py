"""Splits a corrected sentence into separate edits. Only the AI needs it: LanguageTool gives positions.

Tokens are paired by likeness, not by place. Pairing them one by one turned «parsque jétait» →
«parce que j'étais» into «parce jétait» when only one of the two halves was accepted.
"""

from __future__ import annotations

from functools import lru_cache

from dysfr.contracts import Edit

from .sound import is_grammatical_pair, key
from .text import distance, is_atomic, is_word, norm, strip_accents, tokenize

_GAP = 0.75                       # cost of adding or removing a token
_STEPS = ((1, 1), (1, 0), (0, 1), (1, 2), (2, 1), (1, 3), (3, 1))
_BAND = 8                         # how far apart two paired tokens may drift, beyond the difference in length

#: One group of the pairing: tokens [i, i2) of the original against tokens [j, j2) of the correction.
Group = tuple[int, int, int, int]


@lru_cache(maxsize=16384)
def _cost(x: str, y: str, pieces: int) -> float:
    """0 = equal, around 1 = nothing in common. Letters and sound both count."""
    if x == y:
        return 0.0
    a, b = norm(x), norm(y)
    if not a or not b:
        return 0.4 if a == b else 2.5
    letters = distance(a, b) / max(len(a), len(b))
    if letters > 0.1:
        ka, kb = key(x, False), key(y, False)
        letters = min(letters, 0.1 + distance(ka, kb) / max(len(ka), len(kb), 1))
    return 0.01 + letters + 0.1 * (pieces - 2)


def pair_tokens(a: list[str], b: list[str]) -> list[Group]:
    """Cheapest pairing of two lists of non-blank tokens, as groups that cover both from end to end."""
    n, m = len(a), len(b)
    head = 0
    while head < min(n, m) and a[head] == b[head] and a[head + 1:head + 2] == b[head + 1:head + 2]:
        head += 1
    groups: list[Group] = [(i, i + 1, i, i + 1) for i in range(head)]
    if head == n == m:
        return groups
    band = _BAND + abs(n - m)
    word_a, word_b = [is_word(t) and not is_atomic(t) for t in a], [is_word(t) and not is_atomic(t) for t in b]
    best: dict[tuple[int, int], tuple[float, tuple[int, int] | None]] = {(head, head): (0.0, None)}
    for i in range(head, n + 1):
        for j in range(max(head, i - band), min(m, i + band) + 1):
            here = best.get((i, j))
            if here is None:
                continue
            twins = i < n and j < m and a[i] == b[j]
            for di, dj in _STEPS[:3] if twins else _STEPS:
                i2, j2 = i + di, j + dj
                if i2 > n or j2 > m:
                    continue
                if not di or not dj:
                    cost = here[0] + _GAP
                elif di == dj:
                    cost = here[0] + _cost(a[i], b[j], 2)
                else:
                    if not (all(word_a[i:i2]) and all(word_b[j:j2])) or set(a[i:i2]) & set(b[j:j2]):
                        continue
                    x, y = "".join(a[i:i2]), "".join(b[j:j2])
                    if 2 * abs(len(x) - len(y)) > max(len(x), len(y)):
                        continue
                    cost = here[0] + _cost(x, y, di + dj)
                if cost < best.get((i2, j2), (1e9, None))[0]:
                    best[i2, j2] = (cost, (i, j))
    path, at = [], (n, m)
    while at != (head, head):
        before = best[at][1]
        path.append((before[0], at[0], before[1], at[1]))
        at = before
    return groups + path[::-1]


#: A change between two texts: [start, end) of the original and what goes there.
Change = tuple[int, int, str]


def changes(original: str, corrected: str) -> list[Change]:
    """Minimal separate changes. Applying them all to `original` gives `corrected` exactly."""
    if original == corrected:
        return []
    a = [t for t in tokenize(original) if not t.text.isspace()]
    b = [t for t in tokenize(corrected) if not t.text.isspace()]
    out: list[Change] = []
    a_at = b_at = 0                               # everything before these positions is settled
    pending = False                               # a token was added or removed: its blanks belong to that change
    for i, i2, j, j2 in pair_tokens([t.text for t in a], [t.text for t in b]):
        if i == i2 or j == j2:
            pending = True
            continue
        x0, x1, y0, y1 = a[i].start, a[i2 - 1].end, b[j].start, b[j2 - 1].end
        _gap(out, original[a_at:x0], corrected[b_at:y0], a_at, pending)
        if original[x0:x1] != corrected[y0:y1]:
            out.append((x0, x1, corrected[y0:y1]))
            if corrected[y1 - 1] in "'’" and original[x1:x1 + 1].isspace() and not corrected[y1:y1 + 1].isspace():
                out[-1] = (x0, x1 + 1, corrected[y0:y1])       # «le ami» → «l'ami»: the blank goes with the article
                x1 += 1
        a_at, b_at, pending = x1, y1, False
    _gap(out, original[a_at:], corrected[b_at:], a_at, pending)
    return _whole_question(original, out)


def _whole_question(original: str, found: list[Change]) -> list[Change]:
    """«eske» → «est-ce que»: half of it would be worse than nothing."""
    out: list[Change] = []
    for start, end, new in found:
        tail = new.strip().lower()
        asks = out and start == end and out[-1][2].lower().endswith("est-ce") and tail in {"que", "qu'", "qu’"}
        if asks and end == out[-1][1]:
            out[-1] = (out[-1][0], end, out[-1][2] + new)
        elif asks and original[out[-1][1]:end] == " ":
            low, high, first = out[-1]
            out[-1] = (low, high, f"{first} {new.strip()}") if tail == "que" else (low, end, f"{first} {new}")
        else:
            out.append((start, end, new))
    return out


def _gap(out: list[Change], x: str, y: str, at: int, pending: bool) -> None:
    if x == y:
        return
    if pending:                                   # keep the shared blanks out of an added or removed word
        while x and y and x[0] == y[0] and (x[0].isspace() or x[0] == y[0] and not (x[0].isalnum())):
            x, y, at = x[1:], y[1:], at + 1
        while x and y and x[-1] == y[-1] and x[-1].isspace():
            x, y = x[:-1], y[:-1]
    out.append((at, at + len(x), y))


def kind_of(original: str, replacement: str) -> str:
    """Family of the change, for the colour and the sentence shown to the reader."""
    a, b = original.strip(), replacement.strip()
    if not any(c.isalnum() for c in a + b):
        return "puntuacion" if a or b else "segmentacion"
    if a.split() != b.split() and norm(a) == norm(b) and strip_accents(a).lower() != strip_accents(b).lower():
        return "segmentacion"
    if norm(a) == norm(b):
        return "homofono" if len(norm(a)) <= 2 and a.lower() != b.lower() else "acento" if a.lower() != b.lower() else "ortografia"
    if len(a.split()) != len(b.split()):
        return "segmentacion"
    if is_grammatical_pair(a, b):
        return "homofono"
    x, y = sorted((norm(a), norm(b)), key=len)
    if len(x) >= 2 and y.startswith(x) and y[len(x):] in {"s", "x", "e", "es", "nt", "ent"}:
        return "concordancia"
    return "ortografia"


def align(original: str, corrected: str, *, source: str = "llm:", confidence: float = 0.8) -> list[Edit]:
    """The correction as separate edits, in positions of `original`."""
    return [
        Edit.make(original, start, end, new, kind=kind_of(original[start:end], new), source=source, confidence=confidence)
        for start, end, new in changes(original, corrected)
    ]
