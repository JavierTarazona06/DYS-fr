"""Measure a pipeline over the corpus.

    python -m bench                                       the stand-in pipeline, every text file
    python -m bench --pipeline dysfr.app.build:ready --cases realista24 dev      version 2, with its engine
    python -m bench --pipeline X --pairs trampas arreglos what the judge does with known proposals
    python -m bench --pipeline X --cases test --details --out result.json

The JSON has no dates and no times: two runs of the same code give the same bytes.
Times and memory are in `python -m bench.perf`; the installed program, in `python -m bench.audit`.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]

from bench import run                                     # noqa: E402
from bench.pipelines import by_name                       # noqa: E402

COLUMNS = ("texts", "wrong_before", "wrong_after", "perfect", "precision", "recall", "f05", "damaged_per_1000",
           "added", "removed", "untouched_with_errors", "doubts", "doubts_right", "failed")
SHORT = {"wrong_before": "mal antes", "wrong_after": "mal después", "perfect": "perfectos", "damaged_per_1000": "dañadas/1000",
         "added": "añadidas", "removed": "borradas", "untouched_with_errors": "intactos con faltas", "doubts": "dudas",
         "doubts_right": "dudas buenas", "failed": "fallos", "texts": "textos", "precision": "precisión", "recall": "cobertura", "f05": "F0.5"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m bench", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pipeline", default="fake")
    parser.add_argument("--cases", nargs="*", default=None, help="file names in bench/cases, or paths to a .jsonl")
    parser.add_argument("--pairs", nargs="*", default=None, help="files of (text, proposal) pairs")
    parser.add_argument("--level", default="equilibre", choices=("fidele", "equilibre"))
    parser.add_argument("--ai", action="store_true", help="add the second stage")
    parser.add_argument("--h4", action="store_true", help="also count the errors LanguageTool still sees (historic, needs tools/dev_lt.py)")
    parser.add_argument("--details", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    pipeline = by_name(args.pipeline)
    data: dict = {"pipeline": args.pipeline, "level": args.level, "ai": args.ai}
    names = args.cases if args.cases is not None else run.TEXTS if args.pairs is None else ()
    try:
        if names:
            data["texts"] = run.report(pipeline, names, level=args.level, ai=args.ai, details=args.details,
                                       count_errors=_lt_errors() if args.h4 else None)
        if args.pairs:
            judge, lexicon = getattr(pipeline, "judge", None), getattr(pipeline, "lexicon", None)
            if judge is None:
                from dysfr.fakes import fake_judge_all as judge
            data["pairs"] = {name: run.pairs(judge, lexicon, run.load(name), args.details) for name in args.pairs}
    finally:
        for engine in (getattr(pipeline, "first", None), getattr(pipeline, "second", None)):
            if engine is not None:
                engine.close()
    _show(data)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(run.dumps(data), encoding="utf-8", newline="\n")
    return 0


def _lt_errors():
    from tools import dev_lt
    dev_lt.start()
    return lambda text: len(dev_lt.check(text)) if text.strip() else 0


def _show(data: dict) -> None:
    for name, row in data.get("texts", {}).items():
        print(f"{name}: " + " · ".join(f"{SHORT[c]} {'—' if row[c] is None else row[c]}" for c in COLUMNS if row[c] != 0 or c in ("wrong_after", "added", "removed")))
        for case in row.get("details", ()):
            print(f"  {case['id']}\n    {case['text']!r}\n  → {case['output']!r}\n  = {case['reference']!r}")
            for doubt in case["doubtful"]:
                print("    ?", *doubt)
    for name, row in data.get("pairs", {}).items():
        print(f"{name}: {row['cases']} casos · texto cambiado {row['changed']} · aplicados enteros {row['whole']} · "
              f"ediciones {row['edits']['apply']} aplicadas, {row['edits']['doubt']} dudas, {row['edits']['refuse']} rechazadas")


if __name__ == "__main__":
    sys.exit(main())
