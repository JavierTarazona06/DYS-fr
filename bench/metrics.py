"""Pure functions over (text, reference, output). No clock, no randomness, no engine."""
from __future__ import annotations

from collections import Counter
from typing import Any, Iterable, Mapping, Sequence

from dysfr.core.align import Change, changes
from dysfr.core.text import is_word, norm, tokenize


def tokens(text: str) -> list[str]:
    return [t.text for t in tokenize(text) if not t.text.isspace()]


def words(text: str) -> list[str]:
    return [t for t in tokens(text) if is_word(t)]


def wrong_words(text: str, reference: str) -> int:
    """Words and signs to touch to reach the reference: 103 in the 24 sentences of `realista24`."""
    a, b = tokens(text), tokens(reference)
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(previous[j] + 1, row[-1] + 1, previous[j - 1] + (x != y)))
        previous = row
    return previous[-1]


def added_and_removed(text: str, output: str) -> tuple[list[str], list[str]]:
    """Rule H3 of docs/business-rules.md, for any word and not only names and figures.

    Joining, splitting or replacing words counts as neither.

    «jai» → «j'ai» has the same letters. «est que» → «est-ce que» has not: it adds «ce».
    """
    added: list[str] = []
    removed: list[str] = []
    for start, end, new in changes(text, output):
        before, after = words(text[start:end]), words(new)
        if len(before) == len(after) or norm("".join(before)) == norm("".join(after)):
            continue
        if not before or not after:
            added += after
            removed += before
        elif abs(len(before) - len(after)) > 1 or not _same_letters("".join(before), "".join(after)):
            (added if len(after) > len(before) else removed).append(new if len(after) > len(before) else text[start:end])
    return added, removed


def _same_letters(a: str, b: str) -> bool:
    """A cut or a joint with a spelling mistake on top: «quon» → «qu'on», «rendé vous» → «rendez-vous»."""
    a, b = norm(a), norm(b)
    short, long = sorted((a, b), key=len)
    at = 0
    for char in long:
        if at < len(short) and short[at] == char:
            at += 1
    return len(long) - at <= max(1, len(long) // 4)


def score_text(text: str, reference: str, output: str, doubtful: Iterable[Change] = ()) -> dict[str, Any]:
    """Counts for one text. They add up: `total` turns them into rates."""
    gold, found = set(changes(text, reference)), set(changes(text, output))
    right = gold & found
    added, removed = added_and_removed(text, output)
    wanted_added, wanted_removed = added_and_removed(text, reference)
    valid = _valid(text, gold)
    asked = set(doubtful)
    return {
        "words": len(words(text)), "valid_words": len(valid), "gold": len(gold), "found": len(found), "right": len(right),
        "wrong_before": wrong_words(text, reference), "wrong_after": wrong_words(output, reference),
        "damaged": sum(any(s < b and a < e for s, e, _ in found - gold) for a, b in valid),
        "added": len(_minus(added, wanted_added)), "removed": len(_minus(removed, wanted_removed)),
        "doubts": len(asked), "doubts_right": len(asked & gold),
        "perfect": int(output == reference), "changed_clean": int(not gold and bool(found)),
        "with_errors": int(bool(gold)), "untouched_with_errors": int(bool(gold) and output == text),
    }


def _valid(text: str, gold: Iterable[Change]) -> list[tuple[int, int]]:
    touched = [(s, e) for s, e, _ in gold]
    return [(t.start, t.end) for t in tokenize(text) if is_word(t.text) and not any(s < t.end and t.start < e for s, e in touched)]


def _minus(found: Sequence[str], allowed: Sequence[str]) -> list[str]:
    return list((Counter(found) - Counter(allowed)).elements())


def total(rows: Sequence[Mapping[str, int]]) -> dict[str, Any]:
    counts: dict[str, Any] = {"texts": len(rows)}
    for row in rows:
        for name, value in row.items():
            counts[name] = counts.get(name, 0) + value
    found, gold, right = counts.get("found", 0), counts.get("gold", 0), counts.get("right", 0)
    counts["precision"] = _rate(right, found)
    counts["recall"] = _rate(right, gold)
    counts["f05"] = _rate(1.25 * right, 0.25 * gold + found)
    counts["damaged_per_1000"] = round(1000 * counts.get("damaged", 0) / max(1, counts.get("valid_words", 0)), 2)
    return counts


def _rate(part: float, whole: float) -> float | None:
    """None when there was nothing to measure: a clean corpus has no recall."""
    return round(part / whole, 4) if whole else None
