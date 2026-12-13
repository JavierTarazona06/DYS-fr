"""Puts the pieces together: LanguageTool, the French lexicon and the core, behind the window's API."""
from __future__ import annotations

import logging
import os
import sys
import zipfile
from pathlib import Path
from typing import Callable

from dysfr.app.api import Api
from dysfr.app.models import Ai
from dysfr.app.service import Service
from dysfr.app.settings import Store
from dysfr.contracts import EngineError, Pipeline, Proposer
from dysfr.core.reasons import explain

log = logging.getLogger(__name__)


def _find_engine() -> None:
    """The packaged program carries its engine beside it, and may be opened from any folder. Before anything looks for it."""
    beside = Path(sys.executable).parent / "engine"
    if getattr(sys, "frozen", False) and beside.is_dir():
        os.environ.setdefault("DYSFR_ENGINE", str(beside))


def build(emit: Callable[[dict], None]) -> tuple[Api, Service]:
    _find_engine()
    store, ai = Store(), None
    # Tests of everything around the engine: no Java, no wait. The packaged program does not carry it.
    if os.environ.get("DYSFR_FAKE") and not getattr(sys, "frozen", False):
        from dysfr.fakes import FAKE_ADVANCED_TABLE, FakePipeline, FakeProposer
        first, second = FakeProposer(), FakeProposer("llm:FAKE", FAKE_ADVANCED_TABLE)
        pipeline: Pipeline = FakePipeline(first, second)
    else:
        second = ai = Ai(lambda: store.settings, emit)
        pipeline, first = real(ai)
    service = Service(pipeline, emit, first=first, second=second, explain=explain, dictionary=lambda: store.words)
    if ai is not None:
        ai.on_ready = service.ai_changed
    return Api(service, store, ai), service


def real(ai: Proposer | None = None) -> tuple[Pipeline, Proposer]:
    """The corrector and its engine, not started yet, with the optional AI behind. Without its files the window opens all the same,
    and every correction ends as «failed» with the text untouched."""
    from dysfr.core.pipeline import CorePipeline
    from dysfr.engines.lt.lexicon import load
    from dysfr.engines.lt.proposer import LTProposer
    from dysfr.engines.lt.server import LTServer

    try:
        lexicon = load()
        # DYSFR_LT_URL: borrow a server that is already running, such as tools/dev_lt.py.
        first: Proposer = LTProposer(LTServer(url=os.environ.get("DYSFR_LT_URL", "")), lexicon)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        log.error("the engine is not complete: %s", type(error).__name__)
        first = lexicon = _Missing()
    return CorePipeline(first, lexicon, ai), first


def ready() -> Pipeline:
    """For the bench: python -m bench --pipeline dysfr.app.build:ready"""
    pipeline, first = real()
    first.prepare()
    return pipeline


def with_ai() -> Pipeline:
    """For the bench: python -m bench --pipeline dysfr.app.build:with_ai --ai. Needs the model downloaded and DYSFR_LLAMA."""
    ai = Ai(lambda: {"advanced_enabled": True}, lambda event: None)
    pipeline, first = real(ai)
    first.prepare()
    ai.prepare()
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
