"""The French lexicon read from LanguageTool's dictionary."""
from __future__ import annotations

import hashlib
import time

import pytest

from dysfr.engines.lt.lexicon import FrenchLexicon, load
from dysfr.engines.lt.server import default_paths
from tools.dev_lt import ASSETS

# A worktree has no `resources/`: there, the one of the main checkout.
LT_DIR = next((d for d in (default_paths()[1], ASSETS / "languagetool") if d.is_dir()), None)
pytestmark = pytest.mark.skipif(LT_DIR is None, reason="no LanguageTool assets")


@pytest.fixture(scope="module")
def lexicon():
    return load(LT_DIR)


def test_entries_and_frequency(lexicon):
    assert lexicon.entries("pommes") == (("pomme", "N f p"), ("pommer", "V ind pres 2 s"), ("pommer", "V sub pres 2 s"))
    assert ("être", "V etre ind pres 3 s") in lexicon.entries("est") and ("œuf", "N m s") in lexicon.entries("œuf")
    assert lexicon.entries("Paul") == (("Paul", "Z m sp"),)
    assert lexicon.frequency("est") > lexicon.frequency("pomme") > 0


@pytest.mark.parametrize("form", ["", "jamai", "pomm", "pommesx", "paul", "Pomme", "pomme_", "_", "👋", "\ud83d", "a\nb"])
def test_unknown_forms(lexicon, form):
    assert lexicon.entries(form) == () and lexicon.frequency(form) == 0


def test_loads_at_once(lexicon):
    begin = time.perf_counter()
    load(LT_DIR)
    assert time.perf_counter() - begin <= 0.3


def test_other_files_are_refused():
    with pytest.raises(ValueError):
        FrenchLexicon(b"\\fsa\x05" + bytes(100))


@pytest.mark.slow
def test_same_content_as_the_java_reader(lexicon):
    """Count and hash of `form TAB lemma TAB tag TAB frequency`, as dumped by morfologik itself."""
    digest, count = hashlib.sha256(), 0
    for word in lexicon.words():
        letter = chr(ord("A") + lexicon.frequency(word) - 1)
        for lemma, tag in lexicon.entries(word):
            digest.update(f"{word}\t{lemma}\t{tag}{letter}\n".encode())
            count += 1
    assert (count, digest.hexdigest()[:16]) == EXPECTED


EXPECTED = (666726, "b9c2ecdf3a789fac")
