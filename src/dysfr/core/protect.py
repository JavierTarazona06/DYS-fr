"""Stretches of the text that no correction may touch."""

from __future__ import annotations

import re

_PROTECTED = re.compile(
    r"https?://\S*[^\s.,;:!?)»\"]|www\.\S*[^\s.,;:!?)»\"]"            # links
    r"|\w[\w.+-]*@[\w-]+(?:\.[\w-]+)+"                                # addresses
    r"|(?<!\w)[@#]\w+"                                                # mentions and labels
    r"|\.{2,}|…|_{2,}"                                                # blanks left on purpose
    r"|\w*\d\w*(?:[.,:/-]\w*\d\w*)*(?:[ \u00a0\u202f]?[€$£%°])?"      # figures, times, dates, codes, amounts
    r"|[€$£]"
)


def protected_spans(text: str) -> list[tuple[int, int]]:
    """Links, addresses, blanks and anything with a figure, as [start, end) in reading order."""
    return [m.span() for m in _PROTECTED.finditer(text)]


def is_protected(start: int, end: int, spans) -> bool:
    """An insertion counts only when it falls strictly inside a span."""
    if start == end:
        return any(s < start < e for s, e in spans)
    return any(s < end and start < e for s, e in spans)
