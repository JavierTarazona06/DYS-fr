"""Fail if the slim engine answers anything different from the complete LanguageTool.

    python packaging/v2/engine/verify_engine.py build/v2/engine [--every 8]

Texts: the corpus in bench/cases, every month with its seven weekdays, and the ~19,000 example
sentences of LanguageTool's own French rules, so that every rule, filter and dictionary is used at
least once. The dates are there because their names come from Java, and each version has its own table.
One JVM at a time, about 4 minutes each; `--every 8` samples the examples and takes about a minute. One
request at a time, like the application: with two at once LanguageTool itself drops a match now and then.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import date
from html import unescape
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from dysfr.engines.lt.server import LTServer  # noqa: E402

EXTRA = (       # what the corpus does not cover: other scripts, very long words, dates, bare symbols
    "This is an English sentence inside a French text. Et puis je revient au français.",
    "Der Hund schläft. El perro come. 日本語のテキスト. Привет, je suis la.",
    "La réunion du lundi 28 décembre 2026 aura lieu le mardi 28 décembre 2026.",
    "Rendez-vous le mercredi 31/12/2025 ou le lundi 1er janvier 2026.",
    "👨‍👩‍👧‍👦 Ma famille et moi on es parti en vacance 🏖️ !", "« Les cœur » brisé , l’œuvre d’art ; est‑ce vrai ?",
    "LOUIS XIV ETAIT ROI DE FRANCE. LA TABLE EST GRAND.", "a" * 300 + " mot tres lon", "...", "👋", "5 €", "-5°C",
)


def rule_examples(lt_dir: Path, per_text: int = 40) -> list[str]:
    sentences = []
    for name in ("grammar.xml", "style.xml"):
        raw = (lt_dir / "org/languagetool/rules/fr" / name).read_text(encoding="utf-8")
        for example in re.findall(r"<example\b[^>]*>(.*?)</example>", re.sub(r"<!--.*?-->", "", raw, flags=re.S), re.S):
            sentences.append(re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", example))).strip())
    sentences = [s for s in sentences if s]
    return ["\n\n".join(sentences[i:i + per_text]) for i in range(0, len(sentences), per_text)]


DAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MONTHS = (("janvier", "janv."), ("février", "févr."), ("mars", "mars"), ("avril", "avr."), ("mai", "mai"),
          ("juin", "juin"), ("juillet", "juill."), ("août", "août"), ("septembre", "sept."), ("octobre", "oct."),
          ("novembre", "nov."), ("décembre", "déc."))


def dates(year: int = 2027) -> list[str]:
    """One text per month: its 28th with the right weekday and the six wrong ones, as people write it."""
    texts = []
    for month, (name, short) in enumerate(MONTHS, 1):
        first = date(year, month, 28).weekday()
        days = [DAYS[(first + k) % 7] for k in range(7)]
        texts.append("\n\n".join(line for day in days for line in (
            f"La réunion aura lieu le {day} 28 {name} {year}.", f"Rendez-vous {day[:3]}. 28 {short} {year}.",
            f"On se voit {day} 28/{month:02}/{year}.")))
    return texts


def corpus() -> list[str]:
    texts = [*EXTRA, *dates()]
    for path in sorted((ROOT / "bench" / "cases").glob("*.jsonl")):
        texts += [json.loads(line)["text"] for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return texts


def answers(java: Path, lt_dir: Path, texts: list[str]) -> list[list[dict[str, Any]]]:
    begin = time.perf_counter()
    server = LTServer(java, lt_dir, heap_mb=512, request_timeout_s=120)
    try:
        server.start()
        found = [server.check(text) for text in texts]
    finally:
        server.close()
    print(f"{lt_dir}: {len(texts)} texts, {sum(map(len, found))} matches, {time.perf_counter() - begin:.0f} s", flush=True)
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("engine", type=Path)
    parser.add_argument("--lt", type=Path, default=Path(os.environ.get("DYSFR_ASSETS", "resources")) / "languagetool")
    parser.add_argument("--java", type=Path, default=Path("C:/Program Files/Java/jdk-25/bin/java.exe"),
                        help="the java.exe that runs the complete LanguageTool")
    parser.add_argument("--every", type=int, default=1, help="use one of every N groups of examples")
    args = parser.parse_args()
    texts = corpus() + rule_examples(args.lt)[::args.every]
    full = answers(args.java, args.lt, texts)
    slim = answers(args.engine / "jre/bin/java.exe", args.engine / "lt", texts)
    different = [i for i, (a, b) in enumerate(zip(full, slim)) if a != b]
    for i in different[:10]:
        a, b = ({json.dumps(m, sort_keys=True) for m in side[i]} for side in (full, slim))
        print(f"DIFFERENT: {texts[i][:80]!r}\n   only full: {sorted(a - b)[:2]}\n   only slim: {sorted(b - a)[:2]}")
    print(f"differences: {len(different)} in {len(texts)} texts")
    return 1 if different else 0


if __name__ == "__main__":
    sys.exit(main())
