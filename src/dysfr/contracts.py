"""Shared contract of DYS-fr 2. Standard library only.

Python and the window both depend on it: a new field is optional, with a default value, and the
fixtures in `contracts/fixtures/` must stay green. `ui/contracts.js` mirrors this file.

Positions are Unicode codepoints everywhere in Python. The wire format (`result_to_wire`)
uses UTF-16 units, which is how JavaScript indexes strings; only `dysfr.app.service` calls it,
when a result leaves for the window.

Where the implementations live (`fakes.py` has a stand-in for each one):
    dysfr.core         render, align, judge_all, protected_spans; pipeline.CorePipeline
    dysfr.engines.lt   Proposer over LanguageTool, and the production Lexicon
    dysfr.engines.llm  Proposer over llama-server
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Callable, Iterable, Mapping, Protocol, Sequence

KINDS = ("ortografia", "homofono", "concordancia", "acento", "puntuacion", "segmentacion")
STAGES = ("base", "advanced")
STATUSES = ("corrected", "nothing_found", "partial", "failed")
ACTIONS = ("apply", "doubt", "refuse")
LEVELS = ("fidele", "equilibre")

DEFAULT_SETTINGS: Mapping[str, Any] = {
    "level": "equilibre",           # one of LEVELS
    "advanced_enabled": False,      # local AI; needs a downloaded model
    "model_id": "",
    "font": "lexend",               # lexend | atkinson | opendyslexic | system
    "theme": "creme",               # creme | clair | sombre | contraste
    "font_size": 20,                # px
    "line_height": 1.8,
    "letter_spacing": 0.03,         # em
    "word_spacing": 0.12,           # em
    "calm": False,                  # Minou, the cat of the window, does not move
    "pet_glasses": "round",         # none | round | square
    "pet_hat": "none",              # none | beret | magic
    "pet_coat": "violet",           # violet | blue | green | ginger
}


@dataclass(frozen=True)
class Edit:
    id: str                         # stable: f"{start}:{end}:{replacement}"
    start: int                      # position in the ORIGINAL text, in codepoints
    end: int
    original: str                   # always equal to text[start:end]
    replacement: str
    kind: str                       # one of KINDS
    source: str                     # "lt:<RULE_ID>" | "llm:<model>"
    confidence: float               # 0..1
    alternatives: tuple[str, ...] = ()
    reason: str = ""                # key of its French sentence in dysfr.core.reasons

    @classmethod
    def make(cls, text: str, start: int, end: int, replacement: str, *, kind: str = "ortografia",
             source: str = "", confidence: float = 1.0, alternatives: Iterable[str] = (),
             reason: str = "") -> "Edit":
        """Build an edit whose `id` and `original` cannot disagree with the text."""
        return cls(f"{start}:{end}:{replacement}", start, end, text[start:end], replacement,
                   kind, source, confidence, tuple(alternatives), reason)

    def shift(self, offset: int) -> "Edit":
        """The same edit, once its passage is put back at `offset` in the whole text."""
        return replace(self, id=f"{self.start + offset}:{self.end + offset}:{self.replacement}",
                       start=self.start + offset, end=self.end + offset)


@dataclass(frozen=True)
class Result:
    """Outcome of one stage. `applied` and `doubtful` are sorted and never overlap each other."""
    request_id: str
    revision: int                   # monotonic counter of the editor: late answers are dropped
    stage: str                      # one of STAGES
    status: str                     # one of STATUSES
    original: str                   # the whole text, also in "advanced"
    applied: tuple[Edit, ...] = ()  # safe: active by default
    doubtful: tuple[Edit, ...] = () # offered apart; they do not change the text until chosen
    refused: tuple[tuple[Edit, str], ...] = ()    # (edit, reason): memory only, never on disk
    replaced_span: tuple[int, int] | None = None  # None in "base"; [start, end) of the sentence in "advanced"
    timings_ms: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class Verdict:
    action: str                     # one of ACTIONS
    reason: str = ""                # key of its French sentence in dysfr.core.reasons


class EngineError(RuntimeError):
    """A proposer could not answer (dead process, timeout). The text is returned untouched."""


class Proposer(Protocol):
    """LanguageTool and llama-server follow the same protocol."""
    name: str

    def prepare(self) -> None:
        """Start and warm up. Called from a background thread; safe to call twice."""

    def propose(self, passage: str, protected: Sequence[tuple[int, int]]) -> list[Edit]:
        """Edits relative to `passage`. Raises EngineError. Never returns a judged result."""

    def close(self) -> None:
        """Stop every child process. Safe to call twice, or before `prepare`."""


class Lexicon(Protocol):
    """Exact lookup, case included: the caller also tries the lower-case form."""

    def entries(self, form: str) -> tuple[tuple[str, str], ...]:
        """(lemma, tag) pairs with LanguageTool tags, e.g. ("pomme", "N f s"); empty if unknown."""

    def frequency(self, form: str) -> int:
        """0 if unknown, else 1 (very rare, "A" in the dictionary) to 26 (very common, "Z")."""


Render = Callable[[str, Iterable[Edit]], str]
Align = Callable[[str, str], "list[Edit]"]                       # only for the AI: LanguageTool gives positions
JudgeAll = Callable[[str, Sequence[Edit], Sequence["tuple[int, int]"], Lexicon], "list[Verdict]"]  # one per edit, same order
ProtectedSpans = Callable[[str], "list[tuple[int, int]]"]


class Pipeline(Protocol):
    """Proposers + judge + render, without threads or windows. The service in dysfr.app calls `base`
    from one thread and `advanced` from another, maybe at once, and checks for cancellation between calls."""

    def base(self, request_id: str, revision: int, text: str, level: str = "equilibre",
             dictionary: frozenset[str] = frozenset()) -> Result:
        """First stage over the whole text. Never raises EngineError: it returns "failed" or "partial"."""

    def sentences(self, base: Result) -> list[tuple[int, int]]:
        """Spans worth sending to the AI, in reading order; empty without a second proposer."""

    def advanced(self, base: Result, span: tuple[int, int], level: str = "equilibre",
                 dictionary: frozenset[str] = frozenset()) -> Result | None:
        """Second stage for one sentence; None if it brings nothing new or the AI failed."""


def check_result(result: Result) -> None:
    """Raise ValueError if a result breaks the contract."""
    text, where = result.original, f"{result.request_id}/{result.stage}"
    if result.stage not in STAGES or result.status not in STATUSES:
        raise ValueError(f"{where}: unknown stage or status")
    if (result.replaced_span is None) != (result.stage == "base"):
        raise ValueError(f"{where}: replaced_span is for the advanced stage, and only for it")
    if result.status == "corrected" and not (result.applied or result.doubtful):
        raise ValueError(f"{where}: corrected without edits")
    if result.status in ("failed", "nothing_found") and (result.applied or result.doubtful):
        raise ValueError(f"{where}: {result.status} with edits")
    low, high = result.replaced_span or (0, len(text))
    for group in (result.applied, result.doubtful):
        if list(group) != sorted(group, key=lambda e: (e.start, e.end)):
            raise ValueError(f"{where}: edits out of order")
    shown = sorted((*result.applied, *result.doubtful), key=lambda e: (e.start, e.end))
    for edit in (*shown, *(e for e, _ in result.refused)):
        if not low <= edit.start <= edit.end <= high:
            raise ValueError(f"{where}: {edit.id} outside [{low}, {high})")
        if text[edit.start:edit.end] != edit.original or edit.original == edit.replacement:
            raise ValueError(f"{where}: {edit.id} does not match the text")
        if edit.id != f"{edit.start}:{edit.end}:{edit.replacement}" or edit.kind not in KINDS:
            raise ValueError(f"{where}: {edit.id} has a wrong id or kind")
    for a, b in zip(shown, shown[1:]):
        if b.start < a.end or (a.start, a.end) == (b.start, b.end):
            raise ValueError(f"{where}: {a.id} and {b.id} overlap")


# --- Wire format: plain JSON with UTF-16 positions -------------------------------------------

def utf16_offsets(text: str) -> list[int]:
    """`offsets[i]` is the UTF-16 position of codepoint `i`; it also covers `len(text)`."""
    offsets, at = [0], 0
    for char in text:
        at += 2 if ord(char) > 0xFFFF else 1
        offsets.append(at)
    return offsets


def edit_to_wire(edit: Edit, offsets: Sequence[int], explanation: str = "") -> dict[str, Any]:
    start, end = offsets[edit.start], offsets[edit.end]
    return {"id": f"{start}:{end}:{edit.replacement}", "start": start, "end": end,
            "original": edit.original, "replacement": edit.replacement, "kind": edit.kind,
            "source": edit.source, "confidence": edit.confidence,
            "alternatives": list(edit.alternatives), "reason": edit.reason, "explanation": explanation}


def result_to_wire(result: Result, explain: Callable[[str], str] = lambda key: "") -> dict[str, Any]:
    """`explain` turns a reason key into its French sentence. Refused edits only travel as a count."""
    at = utf16_offsets(result.original)
    span = result.replaced_span
    return {"request_id": result.request_id, "revision": result.revision, "stage": result.stage,
            "status": result.status, "original": result.original,
            "applied": [edit_to_wire(e, at, explain(e.reason)) for e in result.applied],
            "doubtful": [edit_to_wire(e, at, explain(e.reason)) for e in result.doubtful],
            "refused_count": len(result.refused),
            "replaced_span": None if span is None else [at[span[0]], at[span[1]]],
            "timings_ms": dict(result.timings_ms)}


def edit_from_dict(data: Mapping[str, Any]) -> Edit:
    return Edit(**{**data, "alternatives": tuple(data.get("alternatives", ()))})


def result_from_dict(data: Mapping[str, Any]) -> Result:
    """Read a codepoint result, as stored in the fixtures. Not for wire objects."""
    span = data.get("replaced_span")
    return Result(**{**data,
                     "applied": tuple(edit_from_dict(e) for e in data.get("applied", ())),
                     "doubtful": tuple(edit_from_dict(e) for e in data.get("doubtful", ())),
                     "refused": tuple((edit_from_dict(e), why) for e, why in data.get("refused", ())),
                     "replaced_span": None if span is None else (span[0], span[1])})
