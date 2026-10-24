"""Certain grammar problems of a French sentence, counted around its words.

This is what lets the guard change a word that exists: «a» → «à» or «mange» → «mangent» is applied on
its own only when it *removes* a problem found here. On a correct sentence there is nothing to remove,
so a harmful change between two real words cannot be justified.

Every rule must stay silent when in doubt: a false alarm on a correct sentence is a door left open. A
word the dictionary does not know, a name or a punctuation mark in between makes a rule stop.
"""

from __future__ import annotations

from typing import Callable, Iterator, Sequence

from .words import ALL, CALENDAR, NUMBERS, Word

SUBJECT = {"je": "1s", "j": "1s", "tu": "2s", "il": "3s", "elle": "3s", "on": "3s", "ils": "3p", "elles": "3p"}
_GENDER = {"il": "m", "ils": "m", "elle": "f", "elles": "f"}
_CLITICS = set("ne n me m te t se s le la l les lui leur y en nous vous".split())
_REFLEXIVE = set("ne n me m te t se s l lui leur y en nous vous".split())
_SKIP = set(
    "pas plus jamais rien tout tous toutes bien mal deja toujours encore aussi beaucoup trop peu presque vraiment meme "
    "souvent donc alors vite enfin ensuite parfois tres si assez moins juste hier longtemps quand surtout".split()
)
_DEGREE = set("tres trop plus moins si aussi bien assez peu vraiment tellement pas toujours encore super hyper".split())
_BARE = set(
    "faim soif peur envie besoin honte raison tort mal chaud froid sommeil lieu cours classe sport ecole conscience "
    "connaissance droit hate pitie confiance trait affaire acces interet rapport recours rendez-vous mission pouvoir valeur "
    "vocation coutume conge piscine musique examen reunion entrainement danse foot maths histoire tendance horreur bonne "
    "mauvaise grand beau fort plaisir idee espoir force priorite autorite obligation ordre charge chance part place pied "
    "prise qualite preuve ete".split()
)
_STRICT = set("ma ta sa mes tes ses ces cet cette mon ton son leurs un une ce".split())
_SUBORDINATE = set("auquel duquel lequel laquelle lesquels lesquelles auxquels auxquelles desquels desquelles que qu qui ou dont quand si lorsque lorsqu comme quoi quel quelle quels quelles".split())
_LINK = _SUBORDINATE | set("et mais car donc puis alors parce ni puisque puisqu sinon".split())
_SEE = set("sais sait savoir savez savent sache savais savait demande demander montre montrer dire dis comprends".split())
_MODAL = {"pouvoir", "vouloir", "devoir", "falloir", "aller"}
_NEGATIVE = set("pas plus jamais rien personne aucun aucune que qu ni guere point nul nulle nullement goutte".split())
_NO_COMPANION = {"cesser", "oser", "pouvoir", "savoir"}
_MOVES = {"tomber", "monter", "rester", "entrer", "rentrer", "arriver", "passer", "retourner", "descendre", "sortir"}
_NEEDS_DE = {"demander", "essayer", "oublier", "décider", "arrêter", "permettre", "refuser", "proposer", "promettre", "éviter", "conseiller", "accepter"}
_NEEDS_A = {"commencer", "apprendre", "réussir", "aider", "arriver", "continuer", "chercher", "penser", "hésiter"}
_ORDERS = {"dit": "dire", "fait": "faire", "prend": "prendre", "met": "mettre", "écrit": "écrire", "lit": "lire", "attend": "attendre", "tient": "tenir"}
_AFTER_ORDER = set("moi lui leur nous le la les un une des du mon ton son ma ta sa mes tes ses bonjour merci bonsoir attention vite pardon au a".split())
#: «ils se sont parlé»: what is received does not agree.
_INDIRECT = set(
    "parler dire écrire téléphoner plaire sourire succéder permettre demander acheter donner faire rendre mentir ressembler nuire offrir "
    "envoyer répondre serrer casser laver partager promettre raconter imaginer".split()
)
_PLURAL_BE = set("sont etaient seront seraient soient furent sommes".split())
_SINGULAR_BE = set("est etait sera serait soit fut suis es".split())
_AFTER_A = {
    "cause": "de du des d", "cote": "de du des d", "partir": "de du des d", "propos": "de du des d", "travers": "", "peine": "",
    "droite": "", "gauche": "", "nouveau": "", "bientot": "", "demain": "", "midi": "", "minuit": "", "pied": "", "table": "",
    "force": "de d", "moins": "de d que qu", "condition": "de d que qu", "velo": "", "fond": "",
}
_BEFORE_NOUN = set("petit grand gros bon beau mauvais nouveau vieux joli autre petite grande grosse bonne belle mauvaise nouvelle vieille jolie".split())
_MUTE_H = set(
    "homme histoire heure hiver hopital herbe habitude huile hotel hote honneur humeur horloge habit huitre hirondelle horreur heritage "
    "humain habitant horaire hamecon hymne helicoptere hesitation harmonie humour".split()
)
_ELIDES = {"que", "je", "ne", "me", "te", "se", "de", "lorsque", "puisque", "jusque", "quoique"}
#: Two words that are only the pieces of another, and the word that must follow, if it matters.
_SPLIT = {("tout", "jours"), ("lors", "que"), ("puis", "que"), ("long", "temps"), ("beau", "coup"), ("mal", "gre"), ("quel", "que"), ("en", "semble")}
_FEELINGS = set("faim soif froid chaud peur mal raison tort sommeil envie besoin hate honte".split())
_ADDRESS = set("rue avenue boulevard place impasse quai allee route chemin square bis ter page".split())
_COLOURS = set("bleu vert rouge jaune noir blanc gris brun rose violet orange marron roux blond".split())
_PLACES = set(
    "maison endroit lieu ville village pays rue ecole classe college lycee chambre cuisine pays quartier hotel magasin moment jour "
    "annee semaine mois heure epoque epoque periode soir matin nuit cas parc plage foret pays appartement bureau salle coin cote region".split()
)
_BEFORE_A = set("jusqu grace face quant suite".split())
_NOT_COUNTED = CALENDAR | NUMBERS | set("h g kg mg l ml cl m cm mm km eur fois %".split())
_VOWEL = tuple("aeiou")
_NO_ELISION = ("onz", "oui", "ouat", "uhl", "iod", "un", "huit")

Problem = tuple[int, str]


class Sentence:
    """The words of a passage and where punctuation cuts it. `breaks[k]`: something stands before word k."""

    def __init__(self, words: Sequence[Word], breaks: Sequence[bool], question: bool = False) -> None:
        self.words, self.breaks, self.question = words, breaks, question

    def at(self, k: int) -> Word | None:
        return self.words[k] if 0 <= k < len(self.words) else None

    def after(self, k: int) -> int:
        """Index of the next word, or -1 at the end or before punctuation."""
        return k + 1 if k + 1 < len(self.words) and not self.breaks[k + 1] else -1

    def before(self, k: int) -> int:
        return k - 1 if k > 0 and not self.breaks[k] else -1

    def skip(self, k: int, passed: set[str], limit: int = 4) -> int:
        """Next word after k that is not in `passed`."""
        j = self.after(k)
        while j >= 0 and limit and (self.words[j].n in passed or (passed is _SKIP and self.words[j].adverb and self.words[j].n.endswith("ment"))):
            j, limit = self.after(j), limit - 1
        return j

    def clause(self, k: int) -> range:
        """The stretch around k without punctuation."""
        low = high = k
        while low > 0 and not self.breaks[low]:
            low -= 1
        while high + 1 < len(self.words) and not self.breaks[high + 1]:
            high += 1
        return range(low, high + 1)

    def finite_here(self, k: int) -> bool:
        """The word is surely a conjugated verb in this place."""
        w = self.words[k]
        if not w.finite or w.form == "à" or _capital(w) and w.name:
            return False
        if w.verb_only or w.lemmas & {"être", "avoir", "aller"}:
            return True
        j = self.before(k)
        while j >= 0 and self.words[j].n in _CLITICS:
            j = self.before(j)
        return j >= 0 and self.words[j].n in SUBJECT

    def finite_before(self, k: int) -> bool:
        return any(self.finite_here(i) for i in range(self.clause(k).start, k))


def _is(word: Word, lemma: str) -> bool:
    return lemma in word.lemmas and bool(word.finite) and word.form not in {"à", "été"}


def _nominal(word: Word) -> frozenset:
    return word.noun | word.adjective | word.participle


def _capital(word: Word) -> bool:
    return word.text[:1].isupper()


def _subject(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    person = SUBJECT.get(w.n)
    if not person or "-" in w.text:
        return None
    p = s.before(k)
    if p >= 0:
        prev = s.words[p]
        if prev.n in {"avec", "pour", "chez", "sans", "a", "de", "d", "par", "contre", "sur", "entre", "vers", "comme", "ni"} and w.n in {"elle", "elles"}:
            return None
        if person in prev.finite and (prev.n not in SUBJECT):          # «dit il», «où vas tu»
            return None
    j = s.skip(k, _CLITICS)
    if j < 0:
        return None
    v = s.words[j]
    if not v.known or _capital(v) or "-" in v.text:
        return None
    if v.finite:
        if person in v.finite:
            alone = v.subjunctive and not s.question and not any(x.n.startswith("qu") or x.n.endswith(("que", "qu")) or x.n in {"dont", "ou"} for x in s.words[:k])
            return "indicative_expected" if alone and v.n not in {"fut", "eut", "puisse"} else None
        return "person"
    if v.n in {"et", "ou"}:
        nxt = s.at(s.after(j)) if s.after(j) >= 0 else None
        if nxt is None or nxt.n in SUBJECT or nxt.n in {"moi", "toi", "lui", "nous", "vous", "eux"}:
            return None
        if w.n in {"elle", "elles"} and not ((nxt.adjective or nxt.participle or nxt.adverb) and not _capital(nxt)):
            return None
        return "subject_without_verb"
    if v.form == "peu" and w.n in {"je", "tu", "il", "on"}:
        return "subject_without_verb"
    if v.adverb and not v.verb and not v.noun and not v.adjective or v.n in {"meme", "memes", "seul", "seule", "aussi", "qui", "que", "qu", "tous", "toutes", "deux", "autres"}:
        return None
    if w.n in {"elle", "elles"} and not (v.verb_only or p < 0 and j == k + 1 and v.noun and not (v.adjective or v.adverb or v.participle or v.determiner) or v.n in {"a", "son", "c", "ce", "ces", "on"}):
        return None
    return "subject_without_verb"


def _nous_vous(s: Sentence, k: int) -> str | None:
    """Only where «nous» and «vous» cannot be objects: «les fleurs que vous offriront ces deux»."""
    w = s.words[k]
    person = {"nous": "1p", "vous": "2p"}.get(w.n)
    if not person:
        return None
    p = s.before(k)
    if p >= 0 and s.words[p].n not in {"quand", "si", "comme", "lorsque", "parce"} or p < 0 and k > 0 and s.words[k - 1].n not in _LINK:
        return None
    j = s.skip(k, _CLITICS)
    if j < 0:
        return None
    v = s.words[j]
    if v.infinitive and k > 0:
        return None
    if v.verb_only or _is(v, "être") or _is(v, "avoir"):
        return None if person in v.finite else "person"
    return None


def _have(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    if not _is(w, "avoir"):
        return None
    if w.form in {"ait", "aies", "aient"}:
        return None if any(x.n in {"que", "qu", "qui", "dont", "ou"} for x in s.words[:k]) or k == 0 else "indicative_expected"
    j = s.skip(k, _SKIP)
    if j < 0:
        return None
    v = s.words[j]
    if not v.known or _capital(v):
        return None
    if v.participle:
        if ("m", "s") in v.participle or v.noun or v.adjective and not v.participle:
            return None
        objects = {"que", "qu", "l", "les", "la", "nous", "vous", "m", "t", "s", "me", "te", "se", "combien", "quel", "quelle", "quels", "quelles",
                   "lesquels", "lesquelles", "laquelle", "en"}
        return None if any(x.n in objects for x in s.words[max(0, k - 10):k]) else "participle_after_have"
    if v.verb_only and s.before(k) >= 0 and s.words[s.before(k)].n == "y" and j > k + 1:       # «il y a longtemps vivait»
        return None
    if v.verb_only:
        return "have_without_participle"
    if v.noun and not v.determiner and not v.adjective and not v.adverb and v.n not in _BARE and v.n not in NUMBERS and j == k + 1:
        return "bare_noun_after_have"
    return None


def _noun_phrase(s: Sentence, k: int) -> tuple[int, frozenset] | None:
    """The noun phrase that ends at word k: where its determiner is, and its gender and number."""
    j, seen = k, ALL
    has_noun = False
    for _ in range(4):
        w = s.words[j]
        if not w.known or not (w.noun or w.adjective or w.participle):
            return None
        if w.noun:
            has_noun = True
        seen = (seen & _nominal(w)) or seen
        j = s.before(j)
        if j < 0:
            return None
        d = s.words[j]
        if d.determiner and not (d.noun and not d.n in {"tout", "tous"}):
            gn = (d.determiner & seen) or d.determiner
            return (j, gn) if has_noun else None
    return None


def _opens_clause(s: Sentence, k: int) -> bool:
    p = s.before(k)
    return p < 0 or s.words[p].n in _LINK


def _be(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    if not _is(w, "être"):
        return None
    p, reflexive = s.before(k), False
    while p >= 0 and s.words[p].n in {"ne", "n", "y", "s", "se", "m", "t", "me", "te", "en"}:
        reflexive = reflexive or s.words[p].n in {"s", "se", "m", "me", "t", "te"}
        p = s.before(p)
    prev = s.words[p] if p >= 0 else None
    if w.n == "est" and prev is not None and prev.n == "l":
        return None
    j = s.skip(k, _SKIP)
    if j < 0:
        return None
    v = s.words[j]
    if not v.known or _capital(v):
        return None
    if any(tag.startswith("P") for _, tag in v.entries):     # «les plus petits sont devant»
        return None
    impersonal = prev is not None and prev.n in {"c", "ce", "ca", "cela", "ceci"}
    if v.adverb and s.after(j) >= 0 and s.words[s.after(j)].adjective:           # «ils sont fort intéressants»
        return None
    if v.verb_only and not v.participle:
        return None if impersonal or v.lemmas & {"être"} else "be_without_participle"
    if v.finite and v.lemmas & _MOVES and not v.participle and not v.adjective and prev is not None and prev.n in SUBJECT:
        return "be_without_participle"
    gn = v.participle | v.adjective
    if reflexive and v.lemmas & _INDIRECT:
        return None
    if not gn or impersonal or v.n in {"sauf", "entendu"} or v.n == "fait" and s.words[k - 1].n in {"s", "se"}:
        return None
    nxt = s.after(j)
    if nxt >= 0 and s.words[nxt].noun and v.adjective & s.words[nxt].noun and not s.words[nxt].adjective:
        return None
    gn |= v.noun
    if prev is not None and prev.n in {"on", "vous", "nous"} and w.n not in _PLURAL_BE:
        return None
    numbers = {n for _, n in gn}
    if w.n in _PLURAL_BE and "p" not in numbers or w.n in _SINGULAR_BE and "s" not in numbers:
        return "agreement_after_be"
    if prev is None:
        return None
    if prev.n in _GENDER:
        number = "p" if prev.n.endswith("s") else "s"
        return None if (_GENDER[prev.n], number) in gn else "agreement_after_be"
    phrase = _noun_phrase(s, p)
    if phrase and _opens_clause(s, phrase[0]) and not (s.before(phrase[0]) >= 0 and s.words[s.before(phrase[0])].n in {"et", "ou", "ni"}):
        return None if phrase[1] & gn else "agreement_after_be"
    return None


def _determiner(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    if w.n in {"leur", "leurs"} and s.before(k) >= 0 and s.words[s.before(k)].n in {"les", "le", "la", "des", "aux"}:
        return None
    if not w.determiner or w.n in NUMBERS or w.n in {"tout", "tous", "toute", "toutes"} or w.text.isupper() and len(w.text) > 1:
        return None
    j = s.after(k)
    if j < 0:
        return "determiner_alone" if w.n in {"ma", "ta", "sa", "mes", "tes", "ses", "ces", "cet"} and k > 0 else None
    v = s.words[j]
    p = s.before(k)
    prev = s.words[p] if p >= 0 else None
    pronoun_too = w.n in {"le", "la", "les", "l", "leur"}
    if pronoun_too:
        if w.n in {"le", "la", "les"} and v.verb_only and v.participle and not v.finite and not v.infinitive:
            return "pronoun_before_participle"
        if v.verb and (v.infinitive or prev is not None and (prev.n in SUBJECT or prev.n in _CLITICS or prev.n in {"qui", "nous", "vous"} or prev.noun or prev.name or _capital(prev))):
            return None
        if v.finite and p < 0 and (k or not v.noun):
            return None
    degree = False
    if w.n == "un" and v.n == "peu" or w.n in {"un", "une"} and prev is not None and prev.n == "et":
        return None
    while v.n in _DEGREE and not (v.noun and w.determiner & v.noun):
        j, degree = s.after(j), True
        if j < 0:
            return None
        v = s.words[j]
    if not v.known or v.name and _capital(v) or _capital(v) or v.n[:1].isdigit():
        return None
    gn = v.noun | v.adjective | (v.participle if not v.noun else frozenset())
    if v.n in NUMBERS or v.n in {"autre", "autres", "meme", "memes", "quelques", "plusieurs"}:
        return None
    if gn:
        if not w.determiner & gn:
            return "agreement"
        if degree or "-" in v.text:
            return None
        both = w.determiner & gn
        vowel = v.n.startswith(_VOWEL) and not v.n.startswith(_NO_ELISION)
        if w.n in {"mon", "ton", "son"} and both and all(g == "f" for g, _ in both) and not v.n.startswith(_VOWEL + ("h", "y")):
            return "agreement"
        if w.n in {"ma", "ta", "sa", "cette"} and vowel and w.n != "cette":
            return "elision"
        if w.n == "cet" and not v.n.startswith(_VOWEL + ("h", "y")):
            return "elision"
        if w.form == "ce" and v.noun and v.n.rstrip("s") in _MUTE_H:
            return "elision"
        if w.form in {"ce", "le", "la"} and vowel and not (pronoun_too and v.verb):
            return "elision"
        return None
    if w.n in _STRICT and w.form != "ce":
        if w.n in {"un", "une"} and (p < 0 or prev is not None and prev.n in {"l", "quelqu", "d", "chac", "n", "les", "a"} or not v.verb_only):
            return None
        if w.n in {"mon", "ton", "son", "un", "une"} and v.infinitive and not v.finite:
            return None
        if v.verb_only or v.determiner or v.n in SUBJECT or v.n in {"et", "qui", "que", "qu", "pour", "dans", "avec", "a", "de", "d", "comme", "quoi", "moi", "toi", "lui", "ca", "chez", "sur", "en"}:
            return "determiner_without_noun"
    return None


def _all(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    if w.n not in {"tout", "tous", "toute", "toutes"}:
        return None
    j = s.after(k)
    if j < 0:
        return None
    v = s.words[j]
    own = {"tout": {("m", "s")}, "tous": {("m", "p")}, "toute": {("f", "s")}, "toutes": {("f", "p")}}[w.n]
    p = s.before(k)
    if p >= 0 and (s.words[p].finite or s.words[p].n in {"pas", "nous", "vous", "a", "le"}) and w.n in {"tous", "toutes", "tout"}:
        return None
    if v.determiner and v.n not in NUMBERS and v.n not in {"leur", "l"}:
        nxt = s.after(j)
        gn = v.determiner
        if nxt >= 0 and s.words[nxt].known and (s.words[nxt].noun or s.words[nxt].adjective):
            gn = (gn & _nominal(s.words[nxt])) or gn
            if s.words[nxt].finite and v.n in {"le", "la", "les"} and not s.words[nxt].noun:
                return None
        elif nxt >= 0 and s.words[nxt].verb:
            return None
        return None if own & gn else "agreement"
    return None


def _count(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    if not (w.n.isdigit() and len(w.n) < 4 and int(w.n) > 1 or w.n in NUMBERS and w.determiner and w.n not in {"cent", "mille", "zero"}):
        return None
    j = s.after(k)
    if j < 0:
        return None
    v = s.words[j]
    p = s.before(k)
    if p >= 0 and w.n.isdigit() and (s.words[p].noun and not s.words[p].verb or s.words[p].n in {"le", "du", "au", "n", "numero"} or s.words[p].n in CALENDAR):
        return None
    if p >= 0 and s.words[p].n in {"les", "sur", "numero"} and not w.n.isdigit() or v.n in {"virgule", "sec"}:
        return None
    if v.n in _NOT_COUNTED or v.n in _ADDRESS or not v.known or _capital(v) or not v.noun or v.adverb or v.n in _BARE and w.n.isdigit() and False:
        return None
    return "agreement" if "p" not in {n for _, n in v.noun | v.adjective} else None


def _noun_adjective(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    if not w.noun or w.adjective and s.before(k) >= 0 and s.words[s.before(k)].noun or w.n in {"air", "fois", "peu", "plupart", "chose", "personne", "rien", "sorte", "espece", "type", "genre", "tiers", "quarts", "moitie", "cas", "plein", "chez"} or w.n in CALENDAR:
        return None
    j = s.after(k)
    if j < 0:
        return None
    v = s.words[j]
    if not v.known or _capital(v) or v.adverb or v.determiner or not (v.adjective or v.participle) or v.n in NUMBERS:
        return None
    if v.n == "plein" and s.after(j) >= 0 and s.words[s.after(j)].determiner:       # «des étoiles plein les yeux»
        return None
    if v.finite and "3p" in v.finite or v.infinitive or v.participle and not v.adjective and s.finite_before(k):
        return None
    phrase = _noun_phrase(s, k)
    if not phrase:
        return None
    d, gn = phrase
    if s.words[d].n in {"du", "des", "au", "aux"} and s.before(d) >= 0 or s.before(d) >= 0 and s.words[s.before(d)].n in {"de", "d", "a", "en", "dans", "sur", "avec", "par", "et", "ou"}:
        head = s.before(d)
        if head >= 0 and s.words[head].n in {"de", "d", "a", "en", "dans", "sur", "avec", "par"}:
            head = s.before(head)
        if head >= 0 and (s.words[head].noun or s.words[head].adjective or s.words[head].participle or s.words[head].n in {"et", "ou"}):
            return None
        if head >= 0 and s.words[d].n in {"du", "des", "au", "aux"} and not s.words[head].known:
            return None
    nxt = s.after(j)
    if nxt >= 0 and (v.n in _COLOURS and (s.words[nxt].noun or s.words[nxt].n == "de") or v.n == "grand" and s.words[nxt].n == "public"):
        return None
    if nxt >= 0 and s.words[nxt].n in {"clair", "fonce", "vif", "pale", "sombre", "olive", "marine"}:
        return None
    if nxt >= 0 and s.words[nxt].noun and not s.words[nxt].adjective and s.words[nxt].noun & (v.adjective | v.participle):
        return None
    if v.finite and {n for _, n in gn} != {"p"}:
        return None
    return None if gn & (v.adjective | v.participle | v.noun) else "agreement"


def _noun_verb(s: Sentence, k: int) -> str | None:
    v = s.words[k]
    if not v.finite or v.form == "à" or not v.known or v.adverb:
        return None
    j = s.before(k)
    while j >= 0 and s.words[j].n in _REFLEXIVE:
        j = s.before(j)
    if j < 0:
        return None
    phrase = _noun_phrase(s, j)
    if not phrase or not _opens_clause(s, phrase[0]) or s.words[phrase[0]].n.startswith("quel") or s.words[j].n in {"plupart", "avant", "arriere"}:
        return None
    if v.n in _PLURAL_BE and s.after(k) >= 0 and s.words[s.after(k)].determiner:      # «sa matière préférée sont les maths»
        return None
    d, gn = phrase
    p = s.before(d)
    link = s.words[p].n if p >= 0 else ""
    numbers = {n for _, n in gn}
    if len(numbers) != 1 or link in {"dont", "ou", "comme", "ni"} or link in {"que", "qu"} and p >= 1 and s.words[p - 1].noun:
        return None
    number = numbers.pop()
    if v.adjective & gn or v.participle & gn or v.noun & gn and not v.verb_only:
        return None
    if "3" + number in v.finite:
        return None
    if number == "s" and ("3p" in v.finite) and (link in {"et", "ou"} or d > 0 and s.breaks[d]):
        return None
    if "3s" not in v.finite and "3p" not in v.finite and not v.verb_only:
        return None
    return "person"


def _preposition(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    if not (w.n in {"pour", "sans", "de"} or w.form in {"à", "d"}):
        return None
    j = s.skip(k, _CLITICS | {"pas", "plus", "jamais", "rien"})
    if j < 0 or s.words[j].n == "importe":
        return None
    v = s.words[j]
    if v.past and w.n == "pour" and not _capital(v) and not any(s.words[i].n in {"que", "qu"} for i in s.clause(k)):
        return "infinitive_expected"                 # «pour gagné, il faut courir»
    if v.past and w.form == "à" and s.before(k) >= 0 and not _capital(v) and (s.words[s.before(k)].n in {"rien", "chose"} or s.words[s.before(k)].lemmas & _NEEDS_A):
        return "infinitive_expected"
    if w.n in {"de", "d"} and v.participle and not v.infinitive and not v.finite and s.before(k) >= 0 and not _capital(v):
        prev, nxt = s.words[s.before(k)], s.after(j)
        if prev.n == "avant" and not v.noun or prev.verb and prev.lemmas & (_NEEDS_DE | {"venir", "finir", "risquer"}) and (nxt < 0 or s.words[nxt].determiner):
            return "infinitive_expected"             # «avant de joué», «oublié de fermé la porte»
    if v.n in {"est", "sont"} or not v.verb_only and not (w.form == "à" and v.form == "été") or v.infinitive or _capital(v):
        return None
    if w.n in {"de", "d"}:
        p = s.before(k)
        if p < 0 or s.words[p].n in {"rien", "chose", "quoi", "personne", "truc", "plus", "moins", "jamais", "tant", "autant", "peu", "beaucoup",
                                      "trop", "assez", "combien", "pas", "ceux", "celui", "celle", "celles", "un", "une"} or s.words[p].n in NUMBERS or s.words[p].n.isdigit():
            return None
    return "infinitive_expected"


def _modal(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    if w.n == "puis" and not (s.before(k) >= 0 and s.words[s.before(k)].n in {"je", "ne", "n", "y"}):
        return None
    if w.finite and w.lemmas & {"aimer", "adorer", "détester", "préférer"} and s.after(k) >= 0:
        v, nxt = s.words[s.after(k)], s.after(s.after(k))
        return "infinitive_expected" if v.past and v.form.endswith("é") and nxt >= 0 and s.words[nxt].determiner else None
    if s.before(k) >= 0 and s.words[s.before(k)].n in {"le", "la", "les", "l"}:       # «elle le veut cassé»
        return None
    if not w.finite or not w.lemmas & _MODAL or w.noun and w.n not in {"peut", "peux", "veut", "veux", "doit", "dois", "faut", "va", "vas", "vais"}:
        return None
    j = s.skip(k, _SKIP | _CLITICS)
    if j < 0:
        return None
    v = s.words[j]
    if v.infinitive or _capital(v) or v.finite and v.lemmas & {"être", "avoir"}:
        return None
    spoken = v.participle and v.form.endswith("é") and not (v.finite or v.infinitive or v.adverb)
    if spoken and not any(s.words[i].n in {"le", "la", "les", "l", "me", "te", "nous", "vous"} for i in range(k + 1, j)):
        return "infinitive_expected"
    return "infinitive_expected" if v.verb_only else None


def _needs_de(s: Sentence, k: int) -> str | None:
    """«il a demandé décrire»: these verbs never take a bare infinitive."""
    w, j = s.words[k], s.after(k)
    if j < 0 or not w.verb or not w.lemmas & _NEEDS_DE:
        return None
    v = s.words[j]
    return "preposition_expected" if v.infinitive and not v.noun and not v.finite else None


def _awaits_verb(s: Sentence, k: int) -> bool:
    """«Ce qui est vrai a une valeur»: the relative is over at k and the main verb is still to come."""
    clause = s.clause(k)
    for i in range(clause.start + 1, k):
        if s.words[i].n in _SUBORDINATE and s.words[i - 1].n not in {"estce", "est-ce"}:
            return not any(s.words[h].finite for h in range(clause.start, i))
    return False


def _two_verbs(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    if not s.finite_here(k) or _capital(w) and k or _awaits_verb(s, k):
        return None
    j = s.after(k)
    if j >= 0 and s.words[j].n == "a" and s.after(j) >= 0 and s.words[s.after(j)].n in {"priori", "posteriori", "fortiori", "minima", "maxima", "et", "b", "ou"}:
        return None
    if j >= 0 and s.finite_here(j) and not s.words[j].participle and not _capital(s.words[j]):
        return "two_verbs"
    if w.form in {"a", "est", "ont", "sont"}:                  # another verb earlier, with nothing that links them
        p = s.before(k)
        if p >= 0 and s.words[p].n in {"on", "il", "elle", "qui", "ca", "c", "y", "ils", "elles", "n", "l", "m", "t", "s", "en", "lui", "tu", "ne", "cela"}:
            return None
        i = p
        while i >= 0:
            x = s.words[i]
            if s.finite_here(i):
                return "two_verbs"
            if x.n in _LINK or not x.known or _capital(x) and i:
                return None
            i = s.before(i)
    return None


def _a(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    p, j = s.before(k), s.after(k)
    prev = s.words[p] if p >= 0 else None
    nxt = s.words[j] if j >= 0 else None
    if w.form == "a":
        if prev is not None and prev.n in _BEFORE_A:
            return "fixed_expression"
        if prev is not None and prev.n in {"il", "elle", "on", "qui", "y", "n", "l", "m", "t", "en", "lui", "ca", "cela", "tu", "leur", "nous", "vous"} or nxt is None:
            return None
        if nxt.n in _AFTER_A:
            follow = _AFTER_A[nxt.n].split()
            f = s.at(s.after(j)) if s.after(j) >= 0 else None
            return "fixed_expression" if not follow or f is not None and f.n in follow else None
        if nxt.n[:1].isdigit() and ("h" in nxt.n or s.after(j) >= 0 and s.words[s.after(j)].n in {"h", "heure", "heures"}):
            return "fixed_expression"
    elif w.form == "à":
        if prev is not None and (prev.n in {"qui", "y", "n"} or prev.n in {"ca", "cela"} and p == 0):
            return "verb_expected"
    return None


def _cote(s: Sentence, k: int) -> str | None:
    """«à cote», «à coté»: only «à côté» goes on with «de»."""
    w = s.words[k]
    if w.n != "cote" or w.form == "côté":
        return None
    p, j = s.before(k), s.after(k)
    return "fixed_expression" if p >= 0 and s.words[p].n == "a" and j >= 0 and s.words[j].n in {"de", "du", "des", "d"} else None


def _who(s: Sentence, k: int) -> str | None:
    if s.words[k].n != "qui":
        return None
    j = s.skip(k, _CLITICS)
    if j < 0:
        return None
    v = s.words[j]
    if not v.known or _capital(v):
        return None
    if not v.finite:
        return "verb_expected" if v.n in {"et", "on", "son", "ces", "c"} or v.verb_only and not v.infinitive else None
    p = s.before(k)
    if p < 0 or not s.words[p].noun:
        return None
    phrase = _noun_phrase(s, p)
    if not phrase or not _opens_clause(s, phrase[0]):
        return None
    numbers = {n for _, n in phrase[1]}
    if len(numbers) != 1 or v.noun or v.adjective:
        return None
    return None if "3" + numbers.pop() in v.finite else "person"


def _and(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    if w.form != "et":
        return None
    p, j = s.before(k), s.after(k)
    if p < 0 or j < 0:
        return None
    prev, nxt = s.words[p], s.words[j]
    if prev.n in {"c", "cela", "ce"} or prev.n == "ca" and nxt.n != "la":
        return "verb_expected"
    if nxt.n in SUBJECT or _capital(nxt) or nxt.determiner:
        return None
    clause = s.clause(k)
    if nxt.adjective and not nxt.noun and s.after(j) >= 0 and s.words[s.after(j)].form == "est" and s.words[p].noun:
        phrase, last = _noun_phrase(s, p), s.after(s.after(j))
        if phrase and _opens_clause(s, phrase[0]) and last >= 0 and s.words[last].adjective and s.after(last) < 0:
            return "verb_expected"                   # «mon père et grand est fort»
    if any(s.words[i].finite and not s.words[i].adverb and i != k for i in clause) or any(not s.words[i].known for i in clause):
        return None
    compares = {i for i in clause if s.words[i].n in {"que", "qu"} and any(s.words[h].n in {"plus", "moins", "aussi"} for h in range(k, i))}
    if any(s.words[i].n in _SUBORDINATE and i not in compares for i in clause):
        return None
    phrase = _noun_phrase(s, p)
    if not phrase or not s.words[p].noun or not _opens_clause(s, phrase[0]):
        return None
    i = s.skip(k, _DEGREE)
    if i < 0:
        return None
    v = s.words[i]
    if v.adjective & phrase[1] and not (v.noun and i == j) or v.verb_only and v.participle & phrase[1] or i == j and nxt.n in {"en", "dans", "chez", "avec"}:
        return "verb_expected"
    return None


def _is_wrong(s: Sentence, k: int) -> str | None:
    """«est» where only «et» fits, and the verbs that open a sentence without a subject."""
    w = s.words[k]
    if w.form == "est":
        j = s.after(k)
        if j >= 0 and s.words[j].n in SUBJECT:
            v = s.skip(j, _CLITICS)
            if v >= 0 and SUBJECT[s.words[j].n] in s.words[v].finite and s.before(k) >= 0:
                return "two_verbs"
        return None
    if w.form in {"ont", "sont"} and s.before(k) < 0 and not s.question:
        j = s.after(k)
        return "subject_expected" if k == 0 and w.form == "ont" or k == 0 and j >= 0 and s.words[j].noun and not s.words[j].adjective else None
    if w.form == "sont":
        j = s.after(k)
        v = s.words[j] if j >= 0 else None
        if v is not None and v.n not in {"fonction", "legion", "monnaie", "moitie", "debut", "avant", "devant", "partie"} and v.noun and not v.adjective and not v.participle and "p" not in {n for _, n in v.noun}:
            return "agreement_after_be"
    return None


def _where(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    if w.form == "ou":
        p, j = s.before(k), s.after(k)
        if j < 0:
            return None
        nxt = s.words[j]
        if p < 0:
            return "where" if s.question and k == 0 and (nxt.lemmas & {"être", "aller", "avoir"} and nxt.finite or "-" in nxt.text) and nxt.form != "à" else None
        prev = s.words[p]
        if s.question and prev.finite and prev.verb and prev.lemmas & {"aller", "être", "habiter", "partir"} and nxt.n in {"ce", "se", "cet", "cette", "demain", "apres", "maintenant"}:
            return "where"
        if prev.n == "pas" and s.before(p) >= 0:
            prev = s.words[s.before(p)]
        if prev.n in _SEE and (nxt.n in SUBJECT or nxt.n in {"nous", "vous", "est", "sont", "c"} or nxt.determiner):
            return "where"
        if nxt.n in SUBJECT and s.words[p].noun:
            phrase = _noun_phrase(s, p)
            if phrase and s.before(phrase[0]) < 0 and s.words[p].n in _PLACES:
                return "where"
    elif w.form == "où":
        j, p = s.after(k), s.before(k)
        if s.question or p >= 0 and s.words[p].verb:
            return None
        if j >= 0 and (s.words[j].noun or s.words[j].adjective) and not s.words[j].verb and not s.words[j].determiner and s.before(k) >= 0:
            return "or"
        if not any(s.words[i].verb or "-" in s.words[i].text for i in range(k + 1, len(s.words))) and s.before(k) >= 0 and k + 1 < len(s.words):
            return "or" if all(s.words[i].known and not _capital(s.words[i]) for i in range(k + 1, len(s.words))) else None
    return None


def _ce_se(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    j = s.after(k)
    p = s.before(k)
    if w.form == "ce" and j >= 0:
        v = s.words[j]
        if v.verb_only and v.known and not v.lemmas & {"être", "pouvoir", "devoir", "avoir"} and not v.participle:
            return "reflexive_expected"
        if v.n in {"me", "te", "lui", "se"}:
            return "reflexive_expected"
    if w.form == "c" and j >= 0 and p >= 0 and _is(s.words[j], "être"):
        prev, i = s.words[p], s.skip(j, _SKIP)
        after = s.words[i] if i >= 0 else None
        if prev.n in SUBJECT and prev.n not in {"elle", "elles"}:
            return "reflexive_expected"              # «on c'est vu»
        if after is not None and after.participle and after.verb_only and (prev.noun or prev.name or prev.n in SUBJECT):
            phrase = _noun_phrase(s, p)
            if prev.n in SUBJECT or prev.name and p == 0 or phrase and _opens_clause(s, phrase[0]):
                return "reflexive_expected"
    if w.form in {"se", "s"}:
        j = s.skip(k, {"y", "en", "le", "la", "les", "l", "lui", "leur"})
        if p >= 0 and s.words[p].n in {"a", "de", "pour", "sans"} and j >= 0 and s.words[j].n in {"mieux", "bien", "mal"}:
            return None
        if w.form == "s" and k == 0 and not (j >= 0 and s.words[j].n in {"il", "ils"}) and not (j >= 0 and s.words[j].infinitive):
            return "this_is_expected"
        if j < 0:
            return None
        v = s.words[j]
        if not v.known or _capital(v) or "-" in v.text:
            return None
        if not v.verb and v.n not in {"il", "ils", "pas"} | _SKIP:
            return "noun_after_se"
        if w.form == "se" and v.noun and j == k + 1 and p >= 0 and (s.words[p].verb_only and s.words[p].infinitive and not s.words[p].lemmas & {"pouvoir", "devoir", "falloir", "savoir"} and not v.infinitive or s.words[p].n in {"dans", "avec", "chez", "sur", "sous", "tout"}):
            return "noun_after_se"
    return None


def _there(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    j, p = s.after(k), s.before(k)
    if w.form == "la":
        if j < 0:
            return "there" if p >= 0 else None
        v = s.words[j]
        if p >= 0 and s.words[p].finite and v.n in {"depuis", "pour", "avec", "dans", "chez", "demain", "hier", "maintenant"}:
            return "there"
        if v.known and not (v.noun or v.adjective or v.verb or v.name or v.adverb) and v.n not in NUMBERS and not v.n[:1].isdigit() and v.n not in _CLITICS and v.n not in {"quelle", "leur", "plus", "meme"} and not v.determiner and "-" not in v.text and not _capital(v) and v.n not in {"voila", "voici"}:
            return "there"
    elif w.form == "là" and j >= 0 and (p < 0 or not s.words[p].noun):
        v = s.words[j]
        if ("f", "s") in v.noun and not v.verb and not v.adverb and not v.determiner and p >= 0:
            return "article_expected"
    return None


def _that(s: Sentence, k: int) -> str | None:
    """«ça maison», «mais parents»."""
    w = s.words[k]
    j = s.after(k)
    if j < 0:
        return None
    v = s.words[j]
    if w.form in {"ça", "ca"} and v.noun and not (v.adverb or v.adjective or v.determiner or v.n in CALENDAR or v.n in {"dommage", "madame", "monsieur", "maman", "papa"}):
        p = s.before(k)
        if not v.verb or p >= 0 and (s.words[p].verb_only or s.words[p].past) and not s.words[p].lemmas & {"être"} and ("f", "s") in v.noun:
            return "possessive_expected"
    if w.form == "mais" and v.noun and not (v.verb or v.adverb or v.determiner) and {n for _, n in v.noun} == {"p"}:
        f = s.after(j)
        return "possessive_expected" if f >= 0 and (s.words[f].finite or s.words[f].adjective or s.words[f].n in {"ne", "n", "me", "m"}) else None
    return None


def _noun_then_possessive(s: Sentence, k: int) -> str | None:
    """«mes amis son partis»: a possessive right after the subject, and no verb before it."""
    w = s.words[k]
    if w.form not in {"son", "mon", "ton", "ces", "ses", "mes", "on", "sa", "ma", "ta"}:
        return None
    p, j = s.before(k), s.after(k)
    if p < 0 or j < 0:
        return None
    if w.form in {"sa", "ma", "ta"}:                 # «mon chien sa pelle Rex»
        phrase = _noun_phrase(s, p) if s.words[p].noun else None
        return "verb_expected" if phrase and s.before(phrase[0]) < 0 and phrase[0] == s.clause(k).start and not s.words[p].finite else None
    prev, nxt = s.words[p], s.words[j]
    if w.form in {"mon", "ton"} and not nxt.past:
        return None
    if w.form == "on" and ("3s" in nxt.finite or nxt.n in _CLITICS):
        return None
    if _capital(prev) and (prev.name or not prev.known) and (s.before(p) < 0 or s.words[s.before(p)].n == "et"):
        start = 0
    else:
        phrase = _noun_phrase(s, p) if prev.noun or prev.adjective else None
        if not phrase or not (_opens_clause(s, phrase[0]) or s.before(phrase[0]) >= 0 and s.words[s.before(phrase[0])].n == "et"):
            return None
        start = phrase[0]
    if any(s.finite_here(i) for i in range(s.clause(k).start, k)) or not (nxt.adjective or nxt.participle or nxt.adverb or nxt.infinitive or nxt.determiner or nxt.n in {"en", "dans", "a", "chez"}):
        return None
    return "verb_expected" if start >= 0 else None


def _order(s: Sentence, k: int) -> str | None:
    """«Dit bonjour», «Fait attention»: an order takes the «tu» form."""
    w = s.words[k]
    if k or w.form not in _ORDERS or _ORDERS[w.form] not in w.lemmas:
        return None
    j = s.after(k)
    if j < 0 or s.words[j].n not in _AFTER_ORDER or s.after(j) >= 0 and s.words[s.after(j)].n[:1].isdigit() or s.words[j].form == "à":
        return None
    return "order_expected"


def _little(s: Sentence, k: int) -> str | None:
    w = s.words[k]
    j, p = s.after(k), s.before(k)
    if w.form == "peu":
        i = s.skip(k, _CLITICS)
        if i >= 0 and s.words[i].verb_only and s.words[i].infinitive and not (p >= 0 and s.words[p].n in {"un", "de", "a", "trop", "tres", "si"}):
            return "verb_expected"
    elif w.form in {"peut", "peux"}:
        if p >= 0 and s.words[p].n in {"un", "tres", "trop", "si", "assez"}:
            return "little_expected"
        if j >= 0 and s.words[j].n in {"de", "d"} and s.after(j) >= 0 and s.words[s.after(j)].noun and not s.words[s.after(j)].determiner and s.words[s.after(j)].n not in {"part", "fait", "nouveau", "facon", "maniere", "moins", "plus", "toute"} and not (p >= 0 and s.words[p].noun):
            return "little_expected"
    return None


def _orphan_negation(s: Sentence, k: int) -> str | None:
    if s.words[k].form not in {"ne", "n"}:
        return None
    if k and any(x.n in {"avant", "sans", "peur", "moins", "craindre", "crains", "empecher", "plus", "mieux", "autre", "autres", "si", "rien", "personne", "aucun", "aucune", "jamais", "ni", "nul"} for x in s.words[:k]):
        return None
    rest = s.words[k + 1:k + 12]
    if any(x.n in _NEGATIVE for x in rest) or rest and rest[0].lemmas & _NO_COMPANION:
        return None
    return "orphan_negation"


def _noun_for_verb(s: Sentence, k: int) -> str | None:
    """«mon frère travail dans une usine»: no verb anywhere, and a bare noun where it should be."""
    w = s.words[k]
    if not w.noun or w.verb or w.adjective or w.adverb or w.determiner or _capital(w):
        return None
    p, j = s.before(k), s.after(k)
    if p == 0 and j >= 0 and s.words[p].name and _capital(s.words[p]) and s.words[j].n in {"dans", "a", "chez", "avec", "pour", "beaucoup", "trop", "bien"}:
        return None if any(x.finite or not x.known for x in s.words[1:]) else "verb_expected"
    if p < 0 or j < 0 or not s.words[p].noun or s.words[p].adjective & w.noun or not (s.words[j].determiner or s.words[j].n in {"dans", "a", "chez", "avec", "pour", "sur", "en", "beaucoup", "trop", "bien"}):
        return None
    phrase = _noun_phrase(s, p)
    if not phrase or s.before(phrase[0]) >= 0:
        return None
    if any(x.finite or not x.known for x in s.words[phrase[0]:]):
        return None
    return "verb_expected"


def _elision(s: Sentence, k: int) -> str | None:
    """«que il», «je ai», «si il»."""
    w, j = s.words[k], s.after(k)
    if j < 0 or w.form not in _ELIDES and not (w.form == "si" and s.words[j].n in {"il", "ils"}):
        return None
    v = s.words[j]
    if not v.known or len(v.n) < 2 or v.text.isupper() or v.n in NUMBERS or not v.n.startswith(_VOWEL) or v.n.startswith(_NO_ELISION):
        return None
    return "elision"


def _contraction(s: Sentence, k: int) -> str | None:
    """«à le marché», «de les enfants»."""
    j = s.after(k)
    if s.words[k].form not in {"à", "de"} or j < 0 or s.words[j].form not in {"le", "les"} or s.after(j) < 0:
        return None
    v = s.words[s.after(j)]
    return "contraction" if v.noun and not v.infinitive and v.n not in _CLITICS and not _capital(v) else None


def _pieces(s: Sentence, k: int) -> str | None:
    """One word written as two that exist."""
    w, j = s.words[k], s.after(k)
    if j < 0:
        return None
    p, i, n = s.before(k), s.after(j), s.words[j].n
    prev, nxt = s.at(p) if p >= 0 else None, s.at(i) if i >= 0 else None
    if w.n == "peut" and n == "etre":
        return "one_word" if p < 0 and not s.question or p >= 0 and s.finite_here(p) else None
    if (w.n, n) == ("en", "semble"):
        return None if prev is not None and (prev.n in SUBJECT or prev.n in {"ne", "n"}) else "one_word"
    if (w.n, n) == ("quel", "que"):
        return "one_word" if nxt is not None and nxt.noun and not nxt.finite & {"3s"} or nxt is not None and nxt.n in {"chose", "part", "temps", "peu"} else None
    if (w.n, n) in _SPLIT:
        return None if (w.n, n) == ("puis", "que") and prev is not None else "one_word"
    if (w.n, n) == ("en", "fin"):
        return None if nxt is not None and nxt.n in {"de", "du", "d", "des"} or i < 0 else "one_word"
    if (w.n, n) == ("par", "ce"):
        return "one_word" if k == 0 and nxt is not None and nxt.n in {"que", "qu"} else None
    if (w.n, n) == ("part", "terre"):
        return "one_word"
    return None


def _look_alikes(s: Sentence, k: int) -> str | None:
    """Short words that only fit in one place, and here they are in another."""
    w, j, p = s.words[k], s.after(k), s.before(k)
    v = s.words[j] if j >= 0 else None
    prev = s.words[p] if p >= 0 else None
    if v is None:
        return "possessive_pronoun" if w.form in {"notre", "votre"} and prev is not None and prev.n in {"le", "la", "les", "du", "des", "au", "aux"} else None
    if w.n == "quant" and v.n not in {"a", "au", "aux"} or w.n == "quand" and v.n == "a" and s.after(j) >= 0 and s.words[s.after(j)].n in {"moi", "toi", "lui", "nous", "eux"}:
        return "fixed_expression"
    if w.text in {"notre", "votre"} and prev is not None and prev.n in {"le", "la", "les"} and not _capital(v) or w.form in {"nôtre", "vôtre"} and v.noun and not (prev is not None and prev.determiner):
        return "possessive_pronoun"
    if w.form == "près" and v.form == "à" and s.after(j) >= 0 and s.words[s.after(j)].infinitive:
        return "ready_expected"
    if w.form == "si" and v.infinitive and not v.noun:
        return "verb_expected"
    if w.n in {"ses", "sa", "son", "se"} and v.text.lower().endswith("-là"):
        return "demonstrative_expected"
    if w.n == "dans" and v.n in {"haut", "bas"} and not (s.after(j) >= 0 and s.words[s.after(j)].noun):
        return "fixed_expression"
    if w.n == "en" and prev is not None and prev.n == "d" and v.n in {"le", "la", "les", "un", "une", "mon", "ma", "mes", "ton", "ta", "tes", "sa", "ses"}:
        return "preposition_expected"
    if w.n in {"quel", "quelle", "quels", "quelles"} and v.verb_only and v.finite and not v.lemmas & {"être", "pouvoir", "devoir"}:
        return "subject_expected"
    if w.n in {"sait", "sais", "ces", "ses"} and prev is not None and prev.n in SUBJECT and v.participle and not (v.finite or v.infinitive or v.noun):
        return "reflexive_expected"
    if w.n == "dan" and v.determiner and prev is not None and not (prev.determiner or prev.adjective or prev.n in NUMBERS):
        return "preposition_expected"
    if w.form == "à" and p == 0 and (prev.name and _capital(prev) or prev.n in SUBJECT) and (v.n in _FEELINGS or v.past):
        return "verb_expected"
    return None


def _adjective_noun(s: Sentence, k: int) -> str | None:
    """«de grand pieds», «les petit chats»."""
    w, j, p = s.words[k], s.after(k), s.before(k)
    if w.n not in _BEFORE_NOUN and w.n.rstrip("sx") not in _BEFORE_NOUN or not w.adjective or j < 0 or p < 0:
        return None
    v = s.words[j]
    if not v.known or not v.noun or v.adjective or v.adverb or v.verb or _capital(v) or not (s.words[p].determiner or s.words[p].n in {"de", "d"}):
        return None
    return None if w.adjective & v.noun or w.n == "grand" and v.n in {"mere", "meres", "rue", "chose", "peur"} else "agreement"


_RULES: tuple[Callable[[Sentence, int], str | None], ...] = (
    _subject, _nous_vous, _have, _be, _determiner, _all, _count, _noun_adjective, _noun_verb, _preposition, _modal, _two_verbs, _a, _cote,
    _needs_de, _noun_then_possessive, _order, _who, _and, _is_wrong, _where, _ce_se, _there, _that, _little, _orphan_negation, _noun_for_verb,
    _elision, _contraction, _pieces, _look_alikes, _adjective_noun,
)


def problems(sentence: Sentence, low: int = 0, high: int | None = None) -> Iterator[Problem]:
    """Every certain problem that starts at a word of [low, high)."""
    for k in range(max(0, low), min(len(sentence.words), len(sentence.words) if high is None else high)):
        for rule in _RULES:
            name = rule(sentence, k)
            if name:
                yield k, name
