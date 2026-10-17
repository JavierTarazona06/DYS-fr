"""French lexicon: LanguageTool's own dictionary, read in place.

`french.dict` is a 1.1 MB automaton (morfologik CFSA2) inside `french-pos-dict.jar`, which ships with
the engine anyway. Walking it here needs no exported copy, no load time and almost no memory, and
the answers cannot drift from the ones LanguageTool uses. Origin: Dicollecte, MPL 2.0.

File layout: magic, version 0xC6, flags, table of the 31 most common labels, arcs. An arc is a byte
(0x80 target is the next state, 0x40 last arc of the state, 0x20 end of an entry, 5 bits of label
number; 0 means the label follows) and, without 0x80, the target as a little-endian varint.
An entry is `form _ code _ tag + frequency letter`; `code` is how many final bytes to cut from the
form ("A" none) and what to append to obtain the lemma.
"""
from __future__ import annotations

import zipfile
from functools import lru_cache
from pathlib import Path
from typing import Iterator

from dysfr.engines.lt.server import default_paths

_ENTRY = "org/languagetool/resource/fr/french.dict"
_HEADER = b"\\fsa\xc6\x00\x07"
_NEXT, _LAST, _FINAL, _LABEL = 0x80, 0x40, 0x20, 0x1F
_SEPARATOR = ord("_")


def load(lt_dir: Path | None = None) -> "FrenchLexicon":
    """The lexicon of a LanguageTool folder; by default, the one the supervisor starts."""
    folder = Path(lt_dir) if lt_dir else default_paths()[1]
    with zipfile.ZipFile(folder / "libs" / "french-pos-dict.jar") as jar:
        return FrenchLexicon(jar.read(_ENTRY))


class FrenchLexicon:
    """`Lexicon` of the contract. Thread-safe: the automaton is read-only."""

    def __init__(self, dictionary: bytes) -> None:
        if not dictionary.startswith(_HEADER):
            raise ValueError("french.dict: unknown format")
        labels = dictionary[len(_HEADER)]
        start = len(_HEADER) + 1
        self._labels, self._arcs = dictionary[start:start + labels], dictionary[start + labels:]
        # Both caches are bounded: under 10 MB once full.
        self._children = lru_cache(maxsize=8192)(lambda state: {label: to for label, to, _ in self._state(state)})
        self._find = lru_cache(maxsize=8192)(self._lookup)
        self._root = next(target for _, target, _ in self._state(0))

    def entries(self, form: str) -> tuple[tuple[str, str], ...]:
        return self._find(form)[0]

    def frequency(self, form: str) -> int:
        return self._find(form)[1]

    def words(self) -> Iterator[str]:
        """Every form, sorted by bytes. For builds and tests: it walks the whole dictionary."""
        for form, _ in self._walk(self._root, b"", stop_at_separator=True):
            yield form.decode("utf-8")

    # --- automaton ---------------------------------------------------------------------------

    def _state(self, at: int) -> list[tuple[int, int, bool]]:
        """(label, target, ends an entry) for each arc of the state at `at`. Target 0: nowhere to go."""
        arcs, labels, found = self._arcs, self._labels, []
        while True:
            flags = arcs[at]
            at += 1
            if flags & _LABEL:
                label = labels[flags & _LABEL]
            else:
                label = arcs[at]
                at += 1
            target = -1
            if not flags & _NEXT:
                target = shift = 0
                while True:
                    byte = arcs[at]
                    at += 1
                    target |= (byte & 0x7F) << shift
                    if byte < 0x80:
                        break
                    shift += 7
            found.append((label, target, bool(flags & _FINAL)))
            if flags & _LAST:
                return [(l, at if t < 0 else t, f) for l, t, f in found]

    def _walk(self, state: int, prefix: bytes, stop_at_separator: bool = False) -> Iterator[tuple[bytes, int]]:
        for label, target, final in self._state(state):
            if stop_at_separator and label == _SEPARATOR:
                yield prefix, target
                continue
            path = prefix + bytes((label,))
            if final:
                yield path, 0
            if target:
                yield from self._walk(target, path, stop_at_separator)

    def _lookup(self, form: str) -> tuple[tuple[tuple[str, str], ...], int]:
        word = form.encode("utf-8", "surrogatepass")
        if not word or _SEPARATOR in word:
            return (), 0
        state = self._root
        for byte in (*word, _SEPARATOR):
            state = self._children(state).get(byte, 0)
            if not state:
                return (), 0
        entries, frequency = [], 0
        for tail, _ in self._walk(state, b""):
            code, _, tag = tail.partition(b"_")
            keep = len(word) - (code[0] - ord("A"))
            entries.append(((word[:keep] + code[1:]).decode("utf-8"), tag[:-1].decode("utf-8")))
            frequency = max(frequency, tag[-1] - ord("A") + 1)
        return tuple(entries), frequency
