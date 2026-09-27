"""Run a pipeline over the corpus files and over the known pairs."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

from dysfr.contracts import Edit, JudgeAll, Lexicon, Pipeline, check_result
from dysfr.core.align import align, changes
from dysfr.core.protect import protected_spans
from dysfr.core.render import in_order, render

from .metrics import score_text, total

CASES = Path(__file__).with_name("cases")
TEXTS = ("realista24", "realista", "dev", "test", "largos", "raros", "limpio")


def load(name: str) -> list[dict[str, Any]]:
    path = Path(name) if name.endswith(".jsonl") else CASES / f"{name}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def correct(pipeline: Pipeline, text: str, level: str = "equilibre", ai: bool = False) -> tuple[list[Edit], list[Edit], list[str]]:
    """(applied, doubtful, statuses) of the whole route, as the person would see it at the end."""
    base = pipeline.base("bench", 1, text, level)
    check_result(base)
    applied, doubtful, statuses = list(base.applied), list(base.doubtful), [base.status]
    for span in pipeline.sentences(base) if ai else ():
        better = pipeline.advanced(base, span, level)
        if better is None:
            continue
        check_result(better)
        applied = [e for e in applied if not _inside(e, span)] + list(better.applied)
        doubtful = [e for e in doubtful if not _inside(e, span)] + list(better.doubtful)
        statuses.append(better.status)
    return in_order(applied), in_order(doubtful), statuses


def _inside(edit: Edit, span: tuple[int, int]) -> bool:
    return span[0] <= edit.start and edit.end <= span[1]


def texts(pipeline: Pipeline, name: str, *, level: str = "equilibre", ai: bool = False, details: bool = False,
          count_errors: Callable[[str], int] | None = None) -> dict[str, Any]:
    rows, shown, failed, before, after = [], [], 0, 0, 0
    for case in load(name):
        text = case["text"]
        applied, doubtful, statuses = correct(pipeline, text, level, ai)
        output = render(text, applied)
        failed += any(s in ("failed", "partial") for s in statuses)
        offered = [c for e in doubtful for c in changes(text, render(text, [e]))]
        row = score_text(text, case["reference"], output, offered)
        rows.append(row)
        if count_errors is not None:
            before, after = before + count_errors(text), after + count_errors(output)
        if details and (output != case["reference"] or doubtful):
            shown.append({"id": case["id"], "text": text, "output": output, "reference": case["reference"],
                          "doubtful": [[e.original, e.replacement, e.reason] for e in doubtful]})
    out = {**total(rows), "failed": failed}
    if count_errors is not None:
        # Historic: the engine marks its own work, and removing a wrong word also «reduces» its errors.
        out["h4_historic"] = round(max(0.0, 1 - after / before), 4) if before else 1.0
    if details:
        out["details"] = shown
    return out


def pairs(judge: JudgeAll, lexicon: Lexicon, rows: Iterable[dict[str, Any]], details: bool = False) -> dict[str, Any]:
    """What the guard does with whole proposals. A change slips through if the text changes on its own."""
    families: dict[str, Counter] = defaultdict(Counter)
    verdicts: Counter = Counter()
    shown = []
    for row in rows:
        text, proposal = row["text"], row["proposal"]
        edits = align(text, proposal)
        given = judge(text, edits, protected_spans(text), lexicon)
        output = render(text, [e for e, v in zip(edits, given) if v.action == "apply"])
        worst = "refuse" if any(v.action == "refuse" for v in given) else "doubt" if any(v.action == "doubt" for v in given) else "apply"
        family = families[row.get("family") or "-"]
        family["cases"] += 1
        family["changed"] += output != text
        family["whole"] += output == proposal
        family[worst] += 1
        verdicts.update(v.action for v in given)
        if details:
            shown.append({"id": row["id"], "text": text, "output": output, "proposal": proposal,
                          "verdicts": [[e.original, e.replacement, v.action, v.reason] for e, v in zip(edits, given)]})
    names = ("cases", "changed", "whole", "apply", "doubt", "refuse")
    out: dict[str, Any] = {n: sum(f[n] for f in families.values()) for n in names}
    out["edits"] = {a: verdicts[a] for a in ("apply", "doubt", "refuse")}
    out["families"] = {k: {n: families[k][n] for n in names} for k in sorted(families)}
    if details:
        out["details"] = shown
    return out


def report(pipeline: Pipeline, names: Sequence[str] = TEXTS, **options: Any) -> dict[str, Any]:
    return {name: texts(pipeline, name, **options) for name in names}


def dumps(data: Any) -> str:
    """Always the same bytes for the same measures: sorted keys, no dates, no times."""
    return json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
