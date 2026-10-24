"""The known batteries and a dictionary cut down to them. Nothing here opens the sealed half."""

import json
from functools import lru_cache
from pathlib import Path

CASES = Path(__file__).resolve().parents[3] / "bench" / "cases"


class SmallLexicon:
    """The real entries of the words in the batteries. Any other word is unknown."""

    def __init__(self):
        self._words = json.loads((Path(__file__).parent / "data" / "words.json").read_text(encoding="utf-8"))

    def entries(self, form):
        return tuple(tuple(e) for e in self._words.get(form, [0])[1:])

    def frequency(self, form):
        return self._words.get(form, [0])[0]


@lru_cache(maxsize=1)
def lexicon():
    return SmallLexicon()


def lines(name):
    return [json.loads(line) for line in (CASES / f"{name}.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]


def open_half():
    return json.loads((CASES / "abierta" / "cases.json").read_text(encoding="utf-8"))


#: Pairs written in the tests themselves: they need their words in the small dictionary too.
def written_in_tests():
    return json.loads((Path(__file__).parent / "data" / "sentences.json").read_text(encoding="utf-8"))


def every_pair():
    for name in ("trampas", "arreglos"):
        for case in lines(name):
            yield case["text"], case["proposal"]
    for case in open_half():
        yield case["original"], case["proposal"]
    for group in written_in_tests().values():
        for text, corrected in group:
            yield text, corrected
