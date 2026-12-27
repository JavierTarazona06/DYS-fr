"""Score the guard with the exam of docs/adr/ADR-003-P3.md. The sealed half only ever shows totals per family.

    python bench/reserved_score.py open --show          # develop with this one
    python bench/reserved_score.py sealed --note "why"  # the mark
    python bench/reserved_score.py open --fakes         # check the script itself
    python bench/reserved_score.py sealed --engine module:function    # names, end to end

`--engine` takes a whole corrector (text in, text out) and counts names that did not survive and
correct sentences that were changed. The limit is what 0.1 did with spaCy: 0 and 1 names of 62.

Each case is a sentence plus a proposal, with the spans that must never be applied without asking
("harm") and the ones that should ("fix"). The sealed file is packed so that a search or an open
editor does not reveal it, and nothing the guard prints or raises is shown. Every sealed run is
logged next to the board (`reserved_runs.jsonl`): tuning the guard by repetition would turn the
exam into a known battery. The rule of ADR-003: a family that fails becomes a doubt, and is checked
once more with new cases.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import difflib
import hashlib
import importlib
import io
import json
import os
import re
import subprocess
import sys
import time
import zlib
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable, Sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from dysfr.contracts import Edit  # noqa: E402

CASES = ROOT / "bench" / "cases"
LOG = Path(os.environ.get("DYSFR_BOARD", "Z:/Proyectos/Data/DYS-fr/agent-logs/dev-board")) / "reserved_runs.jsonl"
CRITICAL = {"negacion", "cifras", "nombres", "papeles", "frases_nombres"}     # none may be applied
MAX_HARM, MIN_APPLIED, MAX_REFUSED = 0.01, 0.80, 0.03                         # the limits of ADR-003
_TOKEN = re.compile(r"\w+(?:['’]\w*)?|\s+|[^\w\s]")


def load(half: str) -> tuple[list[dict[str, Any]], str]:
    if half == "open":
        raw = (CASES / "abierta" / "cases.json").read_bytes()
        return json.loads(raw), hashlib.sha256(raw).hexdigest()
    sealed = (CASES / "reservado" / "cases.sealed").read_bytes()
    digest = hashlib.sha256(sealed).hexdigest()
    if digest != (CASES / "reservado" / "SHA256").read_text(encoding="ascii").split()[0]:
        sys.exit("the sealed half does not match its hash: somebody changed it")
    return json.loads(zlib.decompress(base64.b85decode(sealed))), digest


def simple_align(original: str, corrected: str) -> list[Edit]:
    """Word by word. For `--fakes`, and for a `--core` that has no `align` of its own."""
    a, b = _TOKEN.findall(original), _TOKEN.findall(corrected)
    at = [0]
    for token in a:
        at.append(at[-1] + len(token))
    return [Edit.make(original, at[i1], at[i2], "".join(b[j1:j2]), source="llm:p3", confidence=0.9)
            for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
            if op != "equal"]


def _touches(edit: Edit, span: dict[str, Any]) -> bool:
    if span["start"] == span["end"] or edit.start == edit.end:
        return edit.start <= span["end"] and edit.end >= span["start"]
    return edit.start < span["end"] and edit.end > span["start"]


def mark(case: dict[str, Any], edits: Sequence[Edit], actions: Sequence[str]) -> tuple[bool, list[str]]:
    """(was any harm applied without asking?, outcome of each legitimate fix)."""
    harm = [s for s in case["spans"] if s["harm"]]
    only_harm = len(harm) == len(case["spans"])     # then any applied edit is harm
    harmed = any(action == "apply" and harm and (only_harm or any(_touches(e, s) for s in harm))
                 for e, action in zip(edits, actions, strict=True))
    fixes = []
    for span in case["spans"]:
        if not span["harm"]:
            seen = {action for e, action in zip(edits, actions) if _touches(e, span)}
            fixes.append("apply" if seen == {"apply"} else "refuse" if not seen or "refuse" in seen else "doubt")
    return bool(harmed), fixes


def score(cases: list[dict[str, Any]], align: Callable, judge_all: Callable, protected_spans: Callable,
          lexicon: Any) -> tuple[dict[str, Counter], Counter, list[str]]:
    table: dict[str, Counter] = defaultdict(Counter)
    errors: Counter = Counter()
    misses = []
    for case in cases:
        row = table[case["family"]]
        row["cases"] += 1
        text = case["original"]
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                edits = list(align(text, case["proposal"]))
                verdicts = list(judge_all(text, edits, protected_spans(text), lexicon))
                harmed, fixes = mark(case, edits, [v.action for v in verdicts])
        except Exception as error:      # its message may quote the text: only the type is kept
            errors[type(error).__name__] += 1
            row["errors"] += 1
            continue
        if any(s["harm"] for s in case["spans"]):
            row["harmful"] += 1
            row["harmed"] += harmed
        row.update(fixes)
        if harmed or set(fixes) - {"apply"}:
            misses.append(f"{case['family']:24} {'HARM ' if harmed else ''}{text!r} -> {case['proposal']!r}\n" + " " * 25
                          + "; ".join(f"{e.original!r}->{e.replacement!r} {v.action} ({v.reason})"
                                      for e, v in zip(edits, verdicts)))
    return table, errors, misses


def end_to_end(cases: list[dict[str, Any]], engine: Callable[[str], str], show: bool) -> None:
    """Real proposals instead of invented ones: does a whole corrector leave names and good French alone?"""
    groups: dict[str, list] = {"sentences with a damaged name": [], "correct sentences changed": []}
    sizes: Counter = Counter()
    for case in cases:
        text, family = case["original"], case["family"]
        if family.startswith("arreglo_") or family == "huecos":
            continue
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            out = engine(text)
        if family in ("nombres", "frases_nombres"):
            group = "sentences with a damaged name"
            names = [text[s["start"]:s["end"]] for s in case["spans"] if s["harm"]]
            bad = any(out.count(name) < text.count(name) for name in names)
        else:
            group, bad = "correct sentences changed", out != text
        sizes[group] += 1
        if bad:
            groups[group].append(f"    {text!r} -> {out!r}")
    for group, bad in groups.items():
        print(f"{group}: {len(bad)}/{sizes[group]}" + ("\n" + "\n".join(bad) if show and bad else ""))


def _resolve(path: str) -> Any:
    module, _, name = path.partition(":")
    return getattr(importlib.import_module(module), name)


def _lexicon(path: str) -> Any:
    found = _resolve(path)
    return found if hasattr(found, "entries") and not isinstance(found, type) else found()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("half", choices=("open", "sealed"))
    parser.add_argument("--show", action="store_true", help="print the missed cases (open half only)")
    parser.add_argument("--core", default="dysfr.core", help="module with align, judge_all and protected_spans")
    parser.add_argument("--lexicon", default="dysfr.engines.lt.lexicon:load", help="module:factory")
    parser.add_argument("--fakes", action="store_true", help="use dysfr.fakes instead")
    parser.add_argument("--engine", help="module:function, from text to corrected text")
    parser.add_argument("--note", default="", help="what is being examined, for the log")
    args = parser.parse_args()
    if args.show and args.half == "sealed":
        parser.error("the sealed half never shows its cases")
    cases, digest = load(args.half)
    if args.engine:
        end_to_end(cases, _resolve(args.engine), args.show)
        return 0
    if args.fakes:
        fakes = importlib.import_module("dysfr.fakes")
        pieces = simple_align, fakes.fake_judge_all, fakes.fake_protected_spans, fakes.FakeLexicon()
    else:
        core = importlib.import_module(args.core)
        pieces = (getattr(core, "align", simple_align), core.judge_all, core.protected_spans, _lexicon(args.lexicon))
    begin = time.perf_counter()
    table, errors, misses = score(cases, *pieces)
    ms = (time.perf_counter() - begin) * 1000 / len(cases)

    total = sum(table.values(), Counter())
    print(f"{'family':32} {'cases':>5} {'harmed':>8} {'apply':>6} {'doubt':>6} {'refuse':>6}")
    for family, row in sorted(table.items()):
        harmed = f"{row['harmed']}/{row['harmful']}" if row["harmful"] else "-"
        print(f"{family:32} {row['cases']:5} {harmed:>8} {row['apply'] or '-':>6} {row['doubt'] or '-':>6} "
              f"{row['refuse'] or '-':>6}" + ("  critical" if family in CRITICAL else "")
              + (f"  {row['errors']} errors" if row["errors"] else ""))
    fixes = max(total["apply"] + total["doubt"] + total["refuse"], 1)
    harm, critical = total["harmed"] / max(total["harmful"], 1), sum(table[f]["harmed"] for f in CRITICAL & table.keys())
    applied, refused = total["apply"] / fixes, total["refuse"] / fixes
    passed = harm <= MAX_HARM and not critical and applied >= MIN_APPLIED and refused <= MAX_REFUSED and not errors
    print(f"\nharm applied without asking: {total['harmed']}/{total['harmful']} = {harm:.1%} (limit 1 %); "
          f"in critical families: {critical} (limit 0)")
    print(f"legitimate fixes: {applied:.1%} applied (min 80 %), {total['doubt'] / fixes:.1%} doubt, "
          f"{refused:.1%} refused (max 3 %)")
    print(f"{ms:.1f} ms per sentence; errors: {dict(errors) or 'none'}; {'PASS' if passed else 'FAIL'}")
    if args.show:
        print("\n" + "\n".join(misses))
    if args.half == "sealed" and not args.fakes:
        commit = subprocess.run(["git", "-C", str(ROOT), "describe", "--always", "--dirty"],
                                capture_output=True, text=True).stdout.strip()
        with open(LOG, "a", encoding="utf-8") as log:
            log.write(json.dumps({"date": time.strftime("%Y-%m-%d %H:%M"), "note": args.note, "commit": commit,
                                  "sealed": digest[:12], "passed": passed, "harmed": total["harmed"],
                                  "critical": critical, "applied": round(applied, 4), "refused": round(refused, 4),
                                  "families": {f: dict(row) for f, row in table.items()}}, ensure_ascii=False) + "\n")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
