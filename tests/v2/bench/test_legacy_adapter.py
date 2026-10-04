"""Version 0.1 passes through the same evaluator. The real engine is slow, so here a stand-in improves."""
import json
from pathlib import Path

import pytest

from bench import run
from bench.legacy_adapter import LegacyPipeline
from dysfr.contracts import check_result
from dysfr.core.render import render

RESULTS = Path(__file__).resolve().parents[3] / "bench" / "results"


class Upper:
    def improve(self, text):
        return text.replace("sui ", "suis ").replace("tro ", "trop ")


def test_the_edits_rebuild_what_the_old_engine_wrote():
    text = "Je sui la.\nC'est tro bon."
    result = LegacyPipeline(Upper()).base("r", 1, text)
    check_result(result)
    assert render(text, result.applied) == Upper().improve(text) and len(result.applied) == 2


def test_nothing_to_say_about_blanks():
    assert LegacyPipeline(None).base("r", 1, "  \n").status == "nothing_found"


def test_the_baseline_covers_every_text_file():
    data = json.loads((RESULTS / "v01.json").read_text(encoding="utf-8"))
    assert set(data["texts"]) == set(run.TEXTS)
    assert data["texts"]["realista24"]["wrong_before"] == 103


@pytest.mark.slow
@pytest.mark.lt
def test_the_baseline_can_be_reproduced():
    from bench.legacy_adapter import v01
    stored = json.loads((RESULTS / "v01.json").read_text(encoding="utf-8"))["texts"]["realista24"]
    assert run.texts(v01(), "realista24", count_errors=None) == {k: v for k, v in stored.items() if k != "h4_historic"}
