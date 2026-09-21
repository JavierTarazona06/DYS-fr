"""Texts built from edits, and positions carried between the original and the corrected text."""

from __future__ import annotations

from typing import Iterable, Sequence

from dysfr.contracts import Edit


def in_order(edits: Iterable[Edit]) -> list[Edit]:
    return sorted(edits, key=lambda e: (e.start, e.end))


def overlaps(a: Edit, b: Edit) -> bool:
    """True when both cannot be applied. Two insertions at the same place clash as well."""
    if (a.start, a.end) == (b.start, b.end):
        return True
    return a.start < b.end and b.start < a.end


def render(text: str, edits: Iterable[Edit]) -> str:
    """The corrected text. It is always derived this way: nothing outside an edit can change."""
    out, at = [], 0
    for edit in in_order(edits):
        if edit.start < at or edit.end > len(text) or text[edit.start:edit.end] != edit.original:
            raise ValueError(f"edit {edit.start}:{edit.end} overlaps another one or does not match the text")
        out += (text[at:edit.start], edit.replacement)
        at = edit.end
    out.append(text[at:])
    return "".join(out)


def to_corrected(edits: Iterable[Edit], position: int) -> int:
    """Where a position of the original falls once `edits` are applied. Inside an edit: at its start."""
    shift = 0
    for edit in in_order(edits):
        if edit.end <= position and (edit.start < position or edit.start == edit.end):
            shift += len(edit.replacement) - (edit.end - edit.start)
        elif edit.start < position:
            return edit.start + shift
    return position + shift


def compose(text: str, first: Sequence[Edit], second: Sequence[Edit]) -> list[Edit]:
    """`second` was proposed on `render(text, first)`: give one list, in positions of `text`.

    An edit of the second round that touches the result of a first one is merged with it, so no two
    edits cover the same words and render(text, compose(text, a, b)) == render(render(text, a), b).
    """
    middle = render(text, first)
    spans: list[tuple[int, int, bool, Edit]] = []     # (start, end) in `middle`, second round or not, edit
    shift = 0
    for edit in in_order(first):
        spans.append((edit.start + shift, edit.start + shift + len(edit.replacement), False, edit))
        shift += len(edit.replacement) - (edit.end - edit.start)
    spans += [(edit.start, edit.end, True, edit) for edit in second]

    groups: list[list] = []                           # [start, end, members]
    for start, end, late, edit in sorted(spans, key=lambda s: s[:3]):
        last = groups[-1] if groups else None
        if last and (start < last[1] or (start == last[1] and (start == end or last[0] == last[1]))):
            last[1] = max(last[1], end)
            last[2].append((late, edit))
        else:
            groups.append([start, end, [(late, edit)]])

    out, back = [], 0                                 # `back`: from a position of `middle` to one of `text`
    for low, high, members in groups:
        start = low + back
        back += sum(edit.end - edit.start - len(edit.replacement) for late, edit in members if not late)
        news = in_order(edit for late, edit in members if late)
        if not news:
            out += [edit for _, edit in members]
            continue
        inside = [Edit.make(middle[low:high], e.start - low, e.end - low, e.replacement) for e in news]
        replacement, model = render(middle[low:high], inside), news[-1]
        if replacement == text[start:high + back]:
            continue                                  # the second round undid the first
        whole = len(news) == 1 and (model.start, model.end) == (low, high)
        out.append(Edit.make(text, start, high + back, replacement, kind=model.kind, source=model.source,
                             reason=model.reason, confidence=min(e.confidence for _, e in members),
                             alternatives=model.alternatives if whole else ()))
    return out
