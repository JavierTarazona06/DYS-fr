"""Version 0.1 behind the contract of version 2, to have a baseline measured by the same evaluator.

    python -m bench --pipeline bench.legacy_adapter:v01 --out bench/results/v01.json

It is the light mode as it was shipped: LanguageTool, spaCy to mask names and the final gate over the
whole text. It only runs from this repository, with the packages of 0.1 installed. Nothing of version 2
imports it, and it goes away with the old code.
"""
from __future__ import annotations

import sys
from pathlib import Path

from dysfr.contracts import Result
from dysfr.core.align import align

ROOT = Path(__file__).resolve().parents[1]


class LegacyPipeline:
    """One stage, and no doubts: 0.1 either changed the text or did not."""

    def __init__(self, improver, name: str = "lt:0.1") -> None:
        self.improver, self.name = improver, name

    def base(self, request_id: str, revision: int, text: str, level: str = "equilibre",
             dictionary: frozenset[str] = frozenset()) -> Result:
        output = self.improver.improve(text) if text.strip() else text
        applied = tuple(align(text, output, source=self.name, confidence=1.0))
        return Result(request_id, revision, "base", "corrected" if applied else "nothing_found", text, applied)

    def sentences(self, base: Result) -> list[tuple[int, int]]:
        return []

    def advanced(self, base: Result, span: tuple[int, int], level: str = "equilibre",
                 dictionary: frozenset[str] = frozenset()) -> Result | None:
        return None


def v01() -> LegacyPipeline:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from src.guardrails.spacy_loader import load_french_nlp
    from src.improvers.lt_improver import LTImprover
    from src.utils.config import load_config
    from tools import dev_lt
    dev_lt.start()
    settings = load_config()["spacy"]
    nlp = load_french_nlp(settings["model"], only_ner_pos=settings["only_ner_pos"], add_date_ruler=settings["add_date_ruler"])
    return LegacyPipeline(LTImprover("fr", dev_lt.URL, nlp=nlp))
