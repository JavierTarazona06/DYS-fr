"""Rebuild `words.json`: the entries of the real dictionary that the guard asks for in the known batteries.

    DYSFR_ASSETS=<resources> python tests/v2/core/data/build_words.py

The tests of the core must run without LanguageTool, and a made-up dictionary would prove little.
Origin of the entries: Dicollecte, through LanguageTool, MPL 2.0.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests" / "v2" / "core")]


class Notes:
    def __init__(self, lexicon):
        self.lexicon, self.asked = lexicon, {}

    def entries(self, form):
        found = self.lexicon.entries(form)
        self.asked[form] = [self.lexicon.frequency(form), *map(list, found)]
        return found

    def frequency(self, form):
        self.entries(form)
        return self.lexicon.frequency(form)


if __name__ == "__main__":
    from batteries import every_pair
    from dysfr.core import align, judge_all, protected_spans
    from dysfr.core.grammar import problems
    from dysfr.core.guards import sentence_of
    from dysfr.core.text import tokenize
    from dysfr.core.words import view_of
    from dysfr.engines.lt.lexicon import load

    notes = Notes(load())
    for text, corrected in every_pair():
        judge_all(text, align(text, corrected), protected_spans(text), notes)
        judge_all(corrected, align(corrected, text), protected_spans(corrected), notes)
        for one in (text, corrected):
            list(problems(sentence_of([t.text for t in tokenize(one)], view_of(notes))))
    known = {form: found for form, found in sorted(notes.asked.items()) if len(found) > 1}
    lines = ",\n".join(f"{json.dumps(form, ensure_ascii=False)}: {json.dumps(found, ensure_ascii=False, separators=(',', ':'))}" for form, found in known.items())
    Path(__file__).with_name("words.json").write_text("{\n" + lines + "\n}\n", encoding="utf-8", newline="\n")
    print(len(known), "forms")
