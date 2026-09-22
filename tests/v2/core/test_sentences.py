"""N3: sentences and passages."""

import random

import pytest

from dysfr.core.sentences import SENTENCE_WORDS, holding, passages, sentences
from dysfr.core.text import is_word, tokenize


@pytest.mark.parametrize("text, expected", [
    ("Je viens. Tu pars ?", ["Je viens.", "Tu pars ?"]),
    ("M. Paul est là. Oui !", ["M. Paul est là.", "Oui !"]),
    ("je mange .. et toi", ["je mange .. et toi"]),
    ("Titre\r\n\r\nTexte ici", ["Titre", "Texte ici"]),
    ("Il part. « Viens ! »", ["Il part.", "« Viens ! »"]),
    ("Prends 3.5 g. Merci 👋", ["Prends 3.5 g.", "Merci 👋"]),
    ("  ", []), ("", []),
])
def test_sentences(text, expected):
    assert [text[a:b] for a, b in sentences(text)] == expected


def test_every_word_belongs_to_one_sentence_and_one_passage():
    r = random.Random(4)
    words = ["je", "Tu", "pomme", "18h", "..", ".", "!", "\n", "\r\n\r\n", "«", "»", "👋", "M.", "a@b.fr", ","]
    for _ in range(300):
        text = " ".join(r.choice(words) for _ in range(r.randint(0, 120)))
        for spans in (sentences(text), passages(text, 80)):
            assert all(a < b for a, b in spans) and all(x[1] <= y[0] for x, y in zip(spans, spans[1:]))
            for t in tokenize(text):
                if is_word(t.text):
                    assert sum(a <= t.start and t.end <= b for a, b in spans) == 1


def test_a_text_without_full_stops_is_cut():
    text = "je vais au marché et je prends des pommes " * 20
    spans = sentences(text)
    assert len(spans) > 3
    assert all(sum(is_word(t.text) for t in tokenize(text[a:b])) <= SENTENCE_WORDS for a, b in spans)


def test_passages_keep_paragraphs_together():
    text = "\n".join(["Une phrase."] * 100)
    assert len(passages(text, 300)) == 4 and passages("a\n\nb") == [(0, 4)]


def test_holding():
    assert holding([(0, 5), (6, 9)], [(4, 5)]) == [(0, 5)] and holding([(0, 5), (6, 9)], [(6, 6)]) == [(6, 9)]
