"""N1: tokens, sound, alignment, rendering and positions."""

import random

import pytest

from dysfr.contracts import Edit
from dysfr.core import align, compose, protected_spans, render, to_corrected
from dysfr.core.align import kind_of
from dysfr.core.sound import same_sound
from dysfr.core.text import distance, norm, sentence_starts, tokenize

PIECES = (
    "je tu il est et a à la là pomme pommes, manger mangé 12 18h30 l'été j'ai «oui» . ! ? .. … 👋 👨‍👩‍👧 œuf cœur "
    "https://a.fr/x a@b.fr ___ \n \r\n \u00a0 \u202f aujourd'hui rendez-vous parsque parce que e\u0301te\u0301 5\u202f€"
).split(" ")


def random_text(r: random.Random, words: int) -> str:
    return "".join(r.choice(PIECES) + r.choice([" ", " ", " ", "", "  ", "\u202f"]) for _ in range(words))


def mutate(r: random.Random, text: str) -> str:
    chars = list(text)
    for _ in range(r.randint(1, 6)):
        at, dice = r.randint(0, len(chars)), r.random()
        if dice < 0.4:
            chars.insert(at, r.choice("aeé s'.\n👋1-"))
        elif chars and dice < 0.8:
            chars.pop(min(at, len(chars) - 1))
        elif chars:
            chars[min(at, len(chars) - 1)] = r.choice("aeé s'.")
    return "".join(chars)


def pairs(seed: int, count: int):
    r = random.Random(seed)
    for _ in range(count):
        a = random_text(r, r.randint(0, 12))
        yield a, (mutate(r, a) if r.random() < 0.75 else random_text(r, r.randint(0, 12)))


def test_tokens_cover_the_text():
    for a, _ in pairs(1, 500):
        assert "".join(t.text for t in tokenize(a)) == a


def test_rendering_the_alignment_gives_the_correction_back():
    """500 random texts: nothing outside an edit changes, and all the edits together give the correction."""
    for a, b in pairs(2, 500):
        edits = align(a, b)
        assert render(a, edits) == b
        for left, right in zip(edits, edits[1:]):
            assert left.end <= right.start
        r = random.Random(len(a))
        some = [e for e in edits if r.random() < 0.5]
        at, out = 0, render(a, some)
        for e in some:                                   # what is not chosen stays identical, character by character
            assert out.startswith(a[at:e.start])
            out, at = out[e.start - at + len(e.replacement):], e.end
        assert out == a[at:]


def test_a_second_round_is_carried_back_to_the_original():
    r = random.Random(3)
    for a, b in pairs(3, 400):
        c = mutate(r, b)
        merged = compose(a, align(a, b), align(b, c))
        assert render(a, merged) == c
        for left, right in zip(merged, merged[1:]):
            assert left.end <= right.start and (left.start, left.end) != (right.start, right.end)


def test_compose_merges_edits_over_the_same_word():
    text = "je mange des pome"
    first = [Edit.make(text, 13, 17, "pomme", source="lt:A", confidence=0.9)]
    second = [Edit.make("je mange des pomme", 13, 18, "pommes", kind="concordancia", source="lt:B", confidence=0.8)]
    (edit,) = compose(text, first, second)
    assert (edit.original, edit.replacement, edit.source, edit.confidence) == ("pome", "pommes", "lt:B", 0.8)
    back = [Edit.make("je mange des pomme", 13, 18, "pome")]
    assert compose(text, first, back) == []


def test_positions_after_the_edits():
    text = "un abre vert"
    edits = [Edit.make(text, 3, 7, "arbre")]
    assert [to_corrected(edits, p) for p in (0, 3, 5, 7, 12)] == [0, 3, 3, 8, 13]


def test_render_refuses_edits_that_overlap():
    text = "le chat"
    with pytest.raises(ValueError):
        render(text, [Edit.make(text, 0, 4, "la "), Edit.make(text, 3, 7, "chien")])


@pytest.mark.parametrize("before, after, expected", [
    ("parsque jétait la", "parce que j'étais là", [("parsque", "parce que"), ("jétait", "j'étais"), ("la", "là")]),
    ("le le chat dort", "le chat dort", [("le ", "")]),
    ("Je vais bien", "Je vais très bien", [("", "très ")]),
    ("il ya une foto", "il y a une photo", [("ya", "y a"), ("foto", "photo")]),
    ("Salut 👋 je sui content", "Salut 👋 je suis content", [("sui", "suis")]),
    ("un\r\nabre", "un\r\narbre", [("abre", "arbre")]),
    ("Écris à a@b.fr", "Écris à c@b.fr", [("a@b.fr", "c@b.fr")]),
])
def test_alignment_by_likeness(before, after, expected):
    assert [(e.original, e.replacement) for e in align(before, after)] == expected


@pytest.mark.parametrize("a, b, equal", [
    ("koman", "comment", True), ("kan", "quand", True), ("poisson", "poison", False), ("port", "porte", False),
    ("et", "est", True), ("mange", "mangent", True), ("maire", "mère", True), ("bon", "bonne", False), ("sa", "ça", True),
    ("mange", "manje", True), ("glace", "glasse", True), ("base", "basse", False), ("rose", "roze", True), ("don", "donne", False),
])
def test_sound(a, b, equal):
    assert same_sound(a, b) is equal


def test_swapping_two_letters_is_one_slip():
    assert distance("trian", "train") == 1 and distance("juors", "jours") == 1 and distance("abc", "xyz") == 3


def test_norm_joins_ligatures_and_decomposed_accents():
    assert norm("Sœur") == norm("soeur") == "soeur" and norm("e\u0301te\u0301") == norm("été") == "ete"


def test_sentence_starts():
    tokens = ["Bonjour", ".", " ", "Il", " ", "M", ".", " ", "Paul", " ", "..", " ", "non", "\n", "Oui"]
    starts = sentence_starts(tokens)
    assert [t for t, s in zip(tokens, starts) if s and t[0].isalpha()] == ["Bonjour", "Il", "Oui"]


@pytest.mark.parametrize("text, spans", [
    ("Voir https://a.fr/x?b=1.", ["https://a.fr/x?b=1"]), ("Écris à a.b@c-d.fr, merci", ["a.b@c-d.fr"]),
    ("Le .. est à 18h30", ["..", "18h30"]), ("5 € ou 3,50€ le 12/03", ["5 €", "3,50€", "12/03"]), ("code AB12", ["AB12"]),
    ("Je mange", []),
])
def test_protected_spans(text, spans):
    assert [text[s:e] for s, e in protected_spans(text)] == spans


@pytest.mark.parametrize("a, b, kind", [
    ("a", "à", "homofono"), ("jamai", "jamais", "concordancia"), ("eleve", "élève", "acento"), ("jai", "j'ai", "segmentacion"),
    ("ya", "y a", "segmentacion"), ("foto", "photo", "ortografia"), ("et", "est", "homofono"), (",", ".", "puntuacion"),
])
def test_kind(a, b, kind):
    assert kind_of(a, b) == kind
