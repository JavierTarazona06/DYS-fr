"""Puts the pieces together: LanguageTool, the French lexicon and the core, behind the window's API."""
from __future__ import annotations

import logging
import os
import sys
import zipfile
from pathlib import Path
from typing import Callable

from dysfr.app.api import Api
from dysfr.app.service import Service
from dysfr.app.settings import Store
from dysfr.contracts import EngineError, Pipeline, Proposer
from dysfr.core.reasons import explain

log = logging.getLogger(__name__)


def build(emit: Callable[[dict], None]) -> tuple[Api, Service]:
    store = Store()
    # Tests of everything around the engine: no Java, no wait. The packaged program does not carry it.
    if os.environ.get("DYSFR_FAKE") and not getattr(sys, "frozen", False):
        from dysfr.fakes import FAKE_ADVANCED_TABLE, FakePipeline, FakeProposer
        first, second = FakeProposer(), FakeProposer("llm:FAKE", FAKE_ADVANCED_TABLE)
        pipeline: Pipeline = FakePipeline(first, second)
    else:
        (pipeline, first), second = real(), None
    service = Service(pipeline, emit, first=first, second=second, explain=explain, dictionary=lambda: store.words)
    return Api(service, store), service


def real() -> tuple[Pipeline, Proposer]:
    """The corrector and its engine, not started yet. Without its files the window opens all the same,
    and every correction ends as «failed» with the text untouched."""
    from dysfr.core.pipeline import CorePipeline
    from dysfr.engines.lt.lexicon import load
    from dysfr.engines.lt.proposer import LTProposer
    from dysfr.engines.lt.server import LTServer

    beside = Path(sys.executable).parent / "engine"
    if getattr(sys, "frozen", False) and beside.is_dir():
        os.environ.setdefault("DYSFR_ENGINE", str(beside))
    try:
        lexicon = load()
        # DYSFR_LT_URL: borrow a server that is already running, such as tools/dev_lt.py.
        first: Proposer = LTProposer(LTServer(url=os.environ.get("DYSFR_LT_URL", "")), lexicon)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        log.error("the engine is not complete: %s", type(error).__name__)
        first = lexicon = _Missing()
    return CorePipeline(first, lexicon), first


def ready() -> Pipeline:
    """For the bench: python -m bench --pipeline dysfr.app.build:ready"""
    pipeline, first = real()
    first.prepare()
    return pipeline


class _Missing:
    """Proposer and lexicon of an installation without its engine."""
    name = "lt"

    def prepare(self) -> None:
        raise EngineError("LanguageTool: the engine is not complete")

    def propose(self, passage: str, protected: object) -> list:
        raise EngineError("LanguageTool: the engine is not complete")

    def close(self) -> None:
        pass

    def entries(self, form: str) -> tuple:
        return ()

    def frequency(self, form: str) -> int:
        return 0
