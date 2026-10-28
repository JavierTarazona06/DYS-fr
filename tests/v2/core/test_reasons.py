"""Every reason of the core has its sentence, and the sentences can be read at a glance."""

import ast
import re
from pathlib import Path

import pytest

from dysfr.core import align, judge_all, protected_spans
from dysfr.core import reasons as module
from dysfr.core.reasons import LONGEST, _SENTENCES, explain

from . import batteries

CORE = Path(module.__file__).parent


def words(node):
    """The string constants an expression can give."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        yield node.value
    elif isinstance(node, ast.IfExp):
        yield from words(node.body)
        yield from words(node.orelse)


def written_in_guards():
    """`return DOUBT, "name"`, `action, reason = REFUSE, "swap"`, `reason="protected"` and the default value."""
    for node in ast.walk(ast.parse((CORE / "guards.py").read_text(encoding="utf-8"))):
        value = getattr(node, "value", None)
        if isinstance(node, (ast.Return, ast.Assign)) or isinstance(node, ast.IfExp):
            for pair in [value] if value is not None else [node.body, node.orelse]:
                if isinstance(pair, ast.Tuple) and len(pair.elts) == 2:
                    yield from words(pair.elts[1])
        elif isinstance(node, ast.keyword) and node.arg == "reason" or isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "reason" and value:
            yield from words(value)


def written_in_grammar():
    """The name of each problem is what its function returns; solving it becomes the reason."""
    for node in ast.walk(ast.parse((CORE / "grammar.py").read_text(encoding="utf-8"))):
        if isinstance(node, ast.Return) and node.value is not None:
            yield from words(node.value)


def test_every_reason_in_the_source_has_a_sentence():
    found = {*written_in_guards(), *written_in_grammar()}
    assert len(found) > 50 and {"spelling", "swap", "protected", "same_letters", "removes_word", "possessive_expected"} <= found
    assert {key for key in found if not explain(key)} == set()
    assert set(_SENTENCES) - found == set()                 # and none is left over


def test_every_reason_of_the_known_batteries_has_a_sentence():
    seen = set()
    for text, corrected in batteries.every_pair():
        seen |= {v.reason for v in judge_all(text, align(text, corrected), protected_spans(text), batteries.lexicon())}
    assert len(seen) > 30 and all(map(explain, seen)), {key for key in seen if not explain(key)}


@pytest.mark.parametrize("key, sentence", _SENTENCES.items())
def test_a_sentence_is_short_and_plain(key, sentence):
    assert len(sentence) <= LONGEST and sentence[0].isupper() | (sentence[0] == "«") and sentence.endswith(".")
    assert "'" not in sentence and "  " not in sentence     # typographic apostrophes, like the rest of the window
    assert not re.search(r"participe|auxiliaire|infinitif|indicatif|homophone|détermina|pronom|préposition|\bCOD\b", sentence)


def test_no_sentence_is_repeated_and_an_unknown_key_is_silent():
    assert len(set(_SENTENCES.values())) == len(_SENTENCES)
    assert explain("") == explain("something_new") == ""
