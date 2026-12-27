"""Stand-ins for every contract piece, to work on one without the others. Development and tests only."""
from __future__ import annotations

import re
import time
from typing import Iterable, Mapping, Sequence

from dysfr.contracts import Edit, EngineError, Lexicon, Proposer, Result, Verdict

# Same table as ui/bridge.fake.js: misspelt word -> (replacement, kind, verdict, alternatives).
FAKE_TABLE: Mapping[str, tuple[str, str, str, tuple[str, ...]]] = {
    "sui": ("suis", "ortografia", "apply", ()),
    "contant": ("content", "homofono", "apply", ("comptant",)),
    "tro": ("trop", "ortografia", "apply", ()),
    "demin": ("demain", "ortografia", "apply", ()),
    "pome": ("pomme", "ortografia", "apply", ()),
    "bau": ("bal", "ortografia", "apply", ("beau",)),
    "jamai": ("jamais", "ortografia", "apply", ()),
    "maire": ("mère", "homofono", "doubt", ("mère",)),
    "poisson": ("poison", "homofono", "doubt", ("poison",)),
    "champ": ("chant", "homofono", "doubt", ("chant",)),
}
FAKE_ADVANCED_TABLE: Mapping[str, tuple[str, str, str, tuple[str, ...]]] = {
    **FAKE_TABLE, "bau": ("beau", "ortografia", "apply", ()),
}

# Real entries of LanguageTool's French dictionary: form -> (frequency, "lemma tag", ...).
_WORDS: Mapping[str, tuple[str, ...]] = {
    "je": ("N", "je|R pers suj 1 s"), "tu": ("K", "tu|R pers suj 2 s", "taire|V ppa m s"),
    "il": ("S", "il|R pers suj 3 m s"), "elle": ("Q", "elle|R pers suj 3 f s"),
    "ne": ("Q", "ne|A"), "pas": ("Q", "pas|A", "pas|N m sp"), "jamais": ("O", "jamais|A"),
    "le": ("T", "le|D m s", "le|R pers obj 3 m s"), "la": ("U", "le|D f s", "le|R pers obj 3 f s", "la|N m sp"),
    "les": ("T", "le|D e p", "les|R pers obj 3 e p"), "un": ("S", "un|D m s", "un|N m s", "un|R m s"),
    "une": ("S", "un|D f s", "un|N f s", "un|R f s"), "mon": ("L", "mon|D m s", "mon|D e s"),
    "ma": ("L", "mon|D f s"), "te": ("K", "te|R pers obj 2 s"), "de": ("V", "de|P", "de|D e sp"),
    "du": ("U", "de+le|P+D m s"), "au": ("S", "à+le|P+D m s"), "à": ("T", "à|P"), "dans": ("S", "dans|P"),
    "et": ("U", "et|C coor"), "ou": ("R", "ou|C coor"), "où": ("Q", "où|A inte", "où|R rel e sp"),
    "est": ("T", "être|V etre ind pres 3 s", "est|N m s"),
    "suis": ("L", "être|V etre ind pres 1 s", "suivre|V ind pres 1 s", "suivre|V ind pres 2 s"),
    "a": ("S", "avoir|V avoir ind pres 3 s", "a|N m sp"), "as": ("K", "avoir|V avoir ind pres 2 s", "as|N m sp"),
    "mange": ("J", "manger|V ind pres 1 s", "manger|V ind pres 3 s", "manger|V sub pres 3 s"),
    "manges": ("D", "manger|V ind pres 2 s"), "mangent": ("I", "manger|V ind pres 3 p"),
    "mangé": ("I", "manger|V ppa m s"), "manger": ("K", "manger|V inf", "manger|N m s"),
    "vais": ("I", "aller|V ind pres 1 s"), "voir": ("O", "voir|V inf"),
    "fait": ("Q", "faire|V ind pres 3 s", "faire|V ppa m s", "fait|N m s"), "dort": ("I", "dormir|V ind pres 3 s"),
    "venue": ("L", "venir|V ppa f s", "venue|N f s"), "marché": ("N", "marché|N m s", "marcher|V ppa m s"),
    "content": ("I", "content|J m s"), "contente": ("J", "content|J f s"), "beau": ("L", "beau|J m s"),
    "petit": ("O", "petit|J m s", "petit|N m s"), "petite": ("N", "petit|J f s", "petit|N f s"),
    "pomme": ("K", "pomme|N f s"), "pommes": ("K", "pomme|N f p"), "jardin": ("M", "jardin|N m s"),
    "chien": ("L", "chien|N m s"), "maire": ("N", "maire|N e s"), "mère": ("N", "mère|N f s"),
    "sœur": ("M", "sœur|N f s"), "bal": ("K", "bal|N m s"),
    "poisson": ("L", "poisson|N m s"), "poison": ("J", "poison|N m s"),
    "champ": ("N", "champ|N m s"), "chant": ("M", "chant|N m s"),
    "hier": ("H", "hier|A"), "demain": ("J", "demain|A", "demain|N m s"), "trop": ("N", "trop|A"),
    "Marie": ("A", "Marie|Z f sp"), "Paul": ("M", "Paul|Z m sp"), "Bordeaux": ("A", "Bordeaux|Z e sp"),
}


class FakeLexicon:
    def __init__(self, words: Mapping[str, tuple[str, ...]] | None = None) -> None:
        self._words = _WORDS if words is None else words

    def entries(self, form: str) -> tuple[tuple[str, str], ...]:
        return tuple((lemma, tag) for lemma, tag in (e.split("|") for e in self._words.get(form, ("A",))[1:]))

    def frequency(self, form: str) -> int:
        return ord(self._words[form][0]) - ord("A") + 1 if form in self._words else 0


class FakeProposer:
    """Table lookup, word by word. `fail` raises on every call, `fail_on` only on passages holding that text."""

    def __init__(self, name: str = "lt:FAKE", table: Mapping[str, tuple] = FAKE_TABLE, *,
                 delay_s: float = 0.0, fail: bool = False, fail_on: str = "") -> None:
        self.name, self.table, self.delay_s, self.fail, self.fail_on = name, table, delay_s, fail, fail_on
        self.prepared = self.closed = False

    def prepare(self) -> None:
        self.prepared = True

    def propose(self, passage: str, protected: Sequence[tuple[int, int]] = ()) -> list[Edit]:
        if self.delay_s:
            time.sleep(self.delay_s)
        if self.fail or (self.fail_on and self.fail_on in passage):
            raise EngineError(f"{self.name}: simulated failure")
        out = []
        for m in re.finditer(r"\w+", passage):
            hit = self.table.get(m.group().lower())
            if hit and not any(s < m.end() and m.start() < e for s, e in protected):
                word = hit[0].capitalize() if m.group()[0].isupper() else hit[0]
                out.append(Edit.make(passage, m.start(), m.end(), word, kind=hit[1], source=self.name,
                                     confidence=0.5 if hit[2] == "doubt" else 0.95,
                                     alternatives=hit[3], reason=hit[1]))
        return out

    def close(self) -> None:
        self.closed = True


def fake_render(text: str, edits: Iterable[Edit]) -> str:
    out, at = [], 0
    for e in sorted(edits, key=lambda e: (e.start, e.end)):
        out += [text[at:e.start], e.replacement]
        at = e.end
    return "".join(out) + text[at:]


def fake_judge_all(text: str, edits: Sequence[Edit], protected: Sequence[tuple[int, int]],
                   lexicon: Lexicon) -> list[Verdict]:
    """Doubt below 0.6 of confidence, refuse on protected text, apply the rest."""
    return [Verdict("refuse", "protected") if any(s < e.end and e.start < t for s, t in protected)
            else Verdict("doubt", "other_word") if e.confidence < 0.6 else Verdict("apply", e.reason)
            for e in edits]


def fake_protected_spans(text: str) -> list[tuple[int, int]]:
    return [m.span() for m in re.finditer(r"https?://\S+|www\.\S+|\S+@\S+|\d+|\.{2,}|…|_{2,}", text)]


class FakePipeline:
    """Same shape as dysfr.core.pipeline.CorePipeline, over any pair of proposers."""

    def __init__(self, first: Proposer | None = None, second: Proposer | None = None) -> None:
        self.first, self.second, self.lexicon = first or FakeProposer(), second, FakeLexicon()

    def _judge(self, text: str, edits: Sequence[Edit], dictionary: frozenset[str]) -> dict[str, tuple]:
        edits = [e for e in edits if e.original not in dictionary]
        groups: dict[str, list] = {"apply": [], "doubt": [], "refuse": []}
        for e, v in zip(edits, fake_judge_all(text, edits, fake_protected_spans(text), self.lexicon)):
            groups[v.action].append((e, v.reason) if v.action == "refuse" else e)
        return {"applied": tuple(groups["apply"]), "doubtful": tuple(groups["doubt"]),
                "refused": tuple(groups["refuse"])}

    def base(self, request_id: str, revision: int, text: str, level: str = "equilibre",
             dictionary: frozenset[str] = frozenset()) -> Result:
        try:
            found = self._judge(text, self.first.propose(text, fake_protected_spans(text)), dictionary)
        except EngineError:
            return Result(request_id, revision, "base", "failed", text)
        status = "corrected" if found["applied"] or found["doubtful"] else "nothing_found"
        return Result(request_id, revision, "base", status, text, **found)

    def sentences(self, base: Result) -> list[tuple[int, int]]:
        spans = [m.span() for m in re.finditer(r"[^.!?\s][^.!?\r\n]*[.!?]*", base.original)] if self.second else []
        return [(s, t) for s, t in spans if any(s <= e.start and e.end <= t for e in base.applied + base.doubtful)]

    def advanced(self, base: Result, span: tuple[int, int], level: str = "equilibre",
                 dictionary: frozenset[str] = frozenset()) -> Result | None:
        start, end = span
        try:
            edits = [e.shift(start) for e in self.second.propose(base.original[start:end], [])]
        except EngineError:
            return None
        found = self._judge(base.original, edits, dictionary)
        if not (found["applied"] or found["doubtful"]):
            return None
        return Result(base.request_id, base.revision, "advanced", "corrected", base.original,
                      replaced_span=span, **found)
