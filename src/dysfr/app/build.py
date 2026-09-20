"""Puts the pieces together. E1 swaps the fakes for the real ones here, one at a time."""
from __future__ import annotations

from typing import Callable

from dysfr.app.api import Api, MemoryStore
from dysfr.app.service import Service
from dysfr.fakes import FAKE_ADVANCED_TABLE, FakePipeline, FakeProposer


def build(emit: Callable[[dict], None]) -> tuple[Api, Service]:
    first, second = FakeProposer(), FakeProposer("llm:FAKE", FAKE_ADVANCED_TABLE)
    store = MemoryStore()
    service = Service(FakePipeline(first, second), emit, first=first, second=second,
                      dictionary=lambda: store.words)
    return Api(service, store), service
