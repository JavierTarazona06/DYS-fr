"""Pipelines to measure, by name."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

from dysfr.contracts import Pipeline


def fake() -> Pipeline:
    from dysfr.fakes import FakePipeline
    return FakePipeline()


def by_name(name: str) -> Pipeline:
    """`fake`, or `package.module:factory`, a function without arguments that returns a ready pipeline."""
    if name == "fake":
        return fake()
    module, factory = name.split(":")
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    return getattr(importlib.import_module(module), factory)()
