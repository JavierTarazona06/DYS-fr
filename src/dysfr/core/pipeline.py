"""From a text to a `Result`: proposals, choice between suggestions, verdicts, overlaps and status.

It implements `dysfr.contracts.Pipeline` over any pair of proposers. No threads, no files, no window.
"""

from __future__ import annotations

import time
from dataclasses import replace
from typing import Iterable, Sequence

from dysfr.contracts import Edit, EngineError, JudgeAll, Lexicon, Proposer, Result, Verdict

from .choice import by_ear
from .guards import judge_all
from .protect import protected_spans
from .render import compose, in_order, overlaps, render
from .sentences import Span, holding, passages, sentences
from .sound import same_sound
from .text import bare, is_word, norm, tokenize

#: How far down the suggestions of an engine to look for one that can be applied. Further than that
#: the engine is guessing: on the QA corpus the sixth suggestion for «Luer» was already a wrong «Lue».
CANDIDATES = 5
#: From 0 to 26. «sais» has 10, and rarer words («contant», 7) are often a wrong guess by ear.
COMMON = 10
_RANK = {"apply": 0, "doubt": 1, "refuse": 2}

Judged = list[tuple[Edit, Verdict]]


class CorePipeline:
    def __init__(self, first: Proposer, lexicon: Lexicon, second: Proposer | None = None,
                 judge: JudgeAll = judge_all) -> None:
        self.first, self.second, self.lexicon, self.judge = first, second, lexicon, judge

    # --- First stage: the whole text ------------------------------------------------------------

    def base(self, request_id: str, revision: int, text: str, level: str = "equilibre",
             dictionary: frozenset[str] = frozenset()) -> Result:
        began, failed, engine_s = time.perf_counter(), 0, 0.0
        own = _own_words(dictionary)
        spans = passages(text)
        judged: Judged = []
        for start, end in spans:
            passage = text[start:end]
            try:
                found, seconds = self._two_rounds(passage, own)
            except EngineError:
                failed += 1
                continue
            engine_s += seconds
            judged += [(edit.shift(start), verdict) for edit, verdict in found]
        groups = self._groups(judged, level)
        if failed == len(spans) and spans:
            status = "failed"
        elif failed:
            status = "partial"
        else:
            status = "corrected" if groups["applied"] or groups["doubtful"] else "nothing_found"
        total = time.perf_counter() - began
        return Result(request_id, revision, "base", status, text, **groups,
                      timings_ms={"engine": round(1000 * engine_s, 1), "core": round(1000 * (total - engine_s), 1)})

    def _two_rounds(self, passage: str, own: frozenset[str]) -> tuple[Judged, float]:
        """A corrected word often lets the engine see the next mistake: «les abre» → «les arbre» → «les arbres»."""
        began = time.perf_counter()
        offers = self.first.propose(passage, protected_spans(passage))
        engine_s = time.perf_counter() - began
        judged = self._settle(passage, offers, own)
        applied = [edit for edit, verdict in judged if verdict.action == "apply"]
        if not applied:
            return judged, engine_s
        middle = render(passage, applied)
        touched = holding(sentences(middle), _landed(applied))
        joined, places = _join(middle, touched)
        began = time.perf_counter()
        try:
            offers = self.first.propose(joined, protected_spans(joined))
        except EngineError:                                  # the first round stands on its own
            return judged, engine_s + time.perf_counter() - began
        engine_s += time.perf_counter() - began
        late = self._settle(middle, _spread(middle, offers, places), own)
        return self._merge(passage, middle, judged, late), engine_s

    def _merge(self, passage: str, middle: str, first: Judged, late: Judged) -> Judged:
        applied = [edit for edit, verdict in first if verdict.action == "apply"]
        extra = [edit for edit, verdict in late if verdict.action == "apply"]
        out: Judged = []
        if extra:
            both = compose(passage, applied, extra)
            verdicts = self.judge(passage, both, protected_spans(passage), self.lexicon)
            kept = [edit for edit, verdict in zip(both, verdicts) if verdict.action == "apply"]
            # Two safe steps can add up to an unsafe one. Then the first step stays alone.
            kept += [edit for edit in applied if not any(overlaps(edit, k) for k in kept)]
            out = self._judge(passage, in_order(kept))
        else:
            out = [pair for pair in first if pair[1].action == "apply"]
        settled = [edit for edit, _ in out]
        for edit, verdict in first:
            if verdict.action != "apply" and not any(overlaps(edit, s) for s in settled):
                out.append((edit, verdict))
        for edit, verdict in late:
            if verdict.action != "doubt":
                continue
            back = [e for e in compose(passage, applied, [edit]) if e not in applied]
            if len(back) == 1 and not any(overlaps(back[0], e) for e, _ in out) and back[0].replacement == edit.replacement:
                out.append((replace(back[0], alternatives=edit.alternatives, reason=edit.reason), verdict))
        return out

    # --- Second stage: one sentence with the AI ---------------------------------------------------

    def sentences(self, base: Result) -> list[Span]:
        """Sentences where the first stage corrected, doubted or refused something, or met an unknown word."""
        if self.second is None:
            return []
        text, spans = base.original, sentences(base.original)
        if base.status == "failed":
            return spans
        places = [(e.start, e.end) for e in (*base.applied, *base.doubtful, *(e for e, _ in base.refused))]
        places += [(t.start, t.end) for t in tokenize(text) if is_word(t.text) and not t.text[0].isdigit() and not self._known(t.text)]
        return holding(spans, places)

    def advanced(self, base: Result, span: Span, level: str = "equilibre",
                 dictionary: frozenset[str] = frozenset()) -> Result | None:
        if self.second is None:
            return None
        began, (start, end), text = time.perf_counter(), span, base.original
        sentence = text[start:end]
        try:
            offers = self.second.propose(sentence, protected_spans(sentence))
        except EngineError:
            return None
        engine_s = time.perf_counter() - began
        judged = self._settle(sentence, offers, _own_words(dictionary))

        def inside(edits: Iterable[Edit]) -> list[Edit]:
            return [e.shift(-start) for e in edits if start <= e.start and e.end <= end]

        # A model that rewrites the sentence may leave «ne» where «sé» was, and the first stage had «sais».
        heard = [e for e in inside(base.applied) if _as_heard(e) and self._common_word(e.replacement)]
        judged = [(e, v) for e, v in judged if v.action != "apply" or _as_heard(e) or not any(overlaps(e, h) for h in heard)]
        # One word made two has to sound as it was written: «sète année» is not «c'est année».
        judged = [(e, Verdict("doubt", v.reason)) if v.action == "apply" and _splits(e) and not _as_heard(e) else (e, v) for e, v in judged]
        applied = [edit for edit, verdict in judged if verdict.action == "apply"]
        # What the first stage was sure of and the AI left alone still counts.
        kept = inside(base.applied)
        # «grand pere» → «grand-père» already did what «pere» → «père» does, and more.
        for wide in kept:
            inner = [a for a in applied if overlaps(wide, a)]
            if _covers(wide, inner):
                applied = [a for a in applied if a not in inner]
        earlier = [e for e in kept if not any(overlaps(e, a) for a in applied)]
        both = self._judge(sentence, in_order([*applied, *earlier]))
        agreed = self._agreed(judged, [*kept, *inside(base.doubtful)], [e for e, v in both if v.action == "apply"])
        both = [(e, v) for e, v in both if not any(overlaps(e, a) for a, _ in agreed)] + agreed
        settled = [edit for edit, _ in both]
        for edit, verdict in [*judged, *((e, Verdict("doubt", e.reason)) for e in inside(base.doubtful))]:
            if verdict.action == "refuse" or verdict.action == "doubt" and not any(overlaps(edit, s) for s in settled):
                both.append((edit, verdict))
                if verdict.action == "doubt":
                    settled.append(edit)
        groups = self._groups([(e.shift(start), v) for e, v in both], level)
        same = {name: [e.id for e in groups[name]] == [e.id for e in getattr(base, name) if start <= e.start and e.end <= end]
                for name in ("applied", "doubtful")}
        if all(same.values()) or not (groups["applied"] or groups["doubtful"]):
            return None
        total = time.perf_counter() - began
        return Result(base.request_id, base.revision, "advanced", "corrected", text, replaced_span=span, **groups,
                      timings_ms={"engine": round(1000 * engine_s, 1), "core": round(1000 * (total - engine_s), 1)})

    def _agreed(self, judged: Judged, first: Sequence[Edit], settled: Sequence[Edit]) -> Judged:
        """Doubts that both engines propose on their own. The rules of one saw the word, the AI read the sentence:
        together they settle what neither could alone («le bu et en panne»). A possible name stays a doubt, and so does
        an accent that makes another word («ou», «où»): there LanguageTool is wrong too often to be a second opinion."""
        offered = {(e.start, e.end, word) for e in first for word in (e.replacement, *e.alternatives)}
        return [(edit, Verdict("apply", edit.reason)) for edit, verdict in judged
                if verdict.action == "doubt" and verdict.reason not in ("name", "accent") and (edit.start, edit.end, edit.replacement) in offered
                and not any(overlaps(edit, s) for s in settled)]

    # --- Shared pieces ----------------------------------------------------------------------------

    def _settle(self, text: str, offers: Sequence[Edit], own: frozenset[str]) -> Judged:
        """The best suggestion of each offer, without overlaps, judged together."""
        protected = protected_spans(text)
        choices: Judged = []
        for offer in offers:
            if offer.original == offer.replacement and not offer.alternatives or _uses(offer, own):
                continue
            choice = self._choose(text, offer, protected)
            if choice is not None:
                choices.append(choice)
        choices.sort(key=lambda c: (_RANK[c[1].action], -c[0].confidence, c[0].start, c[0].end - c[0].start))
        kept: list[Edit] = []
        refused: Judged = []
        for edit, verdict in choices:
            if verdict.action == "refuse":
                refused.append((edit, verdict))
            elif not any(overlaps(edit, k) for k in kept):
                kept.append(edit)
        return self._judge(text, in_order(kept), protected) + refused

    def _choose(self, text: str, offer: Edit, protected: Sequence[Span]) -> tuple[Edit, Verdict] | None:
        """The first suggestion that can be applied; otherwise the first that can be offered."""
        options = by_ear(text, offer, self.lexicon)[:CANDIDATES]
        seen: Judged = []
        for option in options:
            edit = Edit.make(text, offer.start, offer.end, option, kind=offer.kind, source=offer.source, confidence=offer.confidence)
            verdict = self.judge(text, [edit], protected, self.lexicon)[0]
            seen.append((edit, verdict))
            if verdict.action == "apply":
                break
        if not seen:
            return None
        edit, verdict = min(seen, key=lambda pair: _RANK[pair[1].action])
        if verdict.action != "refuse" and len(options) > 1:
            refused = {e.replacement for e, v in seen if v.action == "refuse"}
            edit = replace(edit, alternatives=tuple(w for w in options if w != edit.replacement and w not in refused))
        return edit, verdict

    def _judge(self, text: str, edits: Sequence[Edit], protected: Sequence[Span] | None = None) -> Judged:
        if not edits:
            return []
        verdicts = self.judge(text, edits, protected_spans(text) if protected is None else protected, self.lexicon)
        return [(replace(e, reason=v.reason or e.reason), v) for e, v in zip(edits, verdicts)]

    def _groups(self, judged: Judged, level: str) -> dict[str, tuple]:
        applied, doubtful, refused = [], [], []
        for edit, verdict in judged:
            if verdict.action == "refuse":
                refused.append((edit, verdict.reason))
            elif verdict.action == "apply" and (level != "fidele" or self._mends_unknown_word(edit)):
                applied.append(edit)
            else:
                doubtful.append(edit)
        return {"applied": tuple(in_order(applied)), "doubtful": tuple(in_order(doubtful)), "refused": tuple(refused)}

    def _mends_unknown_word(self, edit: Edit) -> bool:
        words = [t.text for t in tokenize(edit.original) if is_word(t.text)]
        return any(not self._known(w) for w in words)

    def _common_word(self, text: str) -> bool:
        """One word in small letters that people use. A word cut in two or a name is a guess, not a reading."""
        return text.islower() and " " not in text and self.lexicon.frequency(text) >= COMMON

    def _known(self, word: str) -> bool:
        w = bare(word).replace("’", "'")
        if w != word:
            return len(w) <= 2 or bool(self.lexicon.entries(w.lower()) or self.lexicon.entries(w.lower() + "e"))
        forms = {w, w.lower(), w.lower().replace("oe", "œ")}
        return any(self.lexicon.entries(f) for f in forms) or "-" in w and all(self._known(p) for p in w.split("-") if p)


def _as_heard(edit: Edit) -> bool:
    """The correction sounds as it was written, or only its accents change."""
    return norm(edit.original) == norm(edit.replacement) or same_sound(edit.original, edit.replacement)


def _splits(edit: Edit) -> bool:
    """«jai» → «j'ai», «parceque» → «parce que»: the correction has more words than the text."""
    def words(text: str) -> int:
        return sum(is_word(t.text) for t in tokenize(text.replace("'", " ").replace("’", " ")))
    return words(edit.replacement) > words(edit.original)


def _covers(wide: Edit, inner: Sequence[Edit]) -> bool:
    """The wider edit already leaves the letters that the narrower ones propose, and joins or cuts as well."""
    if not inner or any(e.start < wide.start or wide.end < e.end or e.replacement == wide.replacement for e in inner):
        return False
    return norm(render(wide.original, [e.shift(-wide.start) for e in inner])) == norm(wide.replacement)


def _own_words(dictionary: Iterable[str]) -> frozenset[str]:
    return frozenset(w.casefold() for w in dictionary)


def _uses(edit: Edit, own: frozenset[str]) -> bool:
    return bool(own) and (edit.original.casefold() in own or any(t.text.casefold() in own for t in tokenize(edit.original)))


def _landed(edits: Sequence[Edit]) -> list[Span]:
    """Where each edit falls in the text it produces."""
    out, shift = [], 0
    for edit in in_order(edits):
        start = edit.start + shift
        out.append((start, start + len(edit.replacement)))
        shift += len(edit.replacement) - (edit.end - edit.start)
    return out


def _join(text: str, spans: Sequence[Span]) -> tuple[str, list[tuple[int, int, int]]]:
    """Several sentences in one request, a paragraph each, and where each one starts there and in `text`."""
    parts, places, at = [], [], 0
    for start, end in spans:
        parts.append(text[start:end])
        places.append((at, at + end - start, start))
        at += end - start + 2
    return "\n\n".join(parts), places


def _spread(text: str, offers: Iterable[Edit], places: Sequence[tuple[int, int, int]]) -> list[Edit]:
    """Offers over the joined sentences, back in positions of `text`. One that crosses sentences is dropped."""
    out = []
    for offer in offers:
        for low, high, start in places:
            if low <= offer.start and offer.end <= high:
                out.append(offer.shift(start - low))
                break
    return out
