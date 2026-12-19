"""Apply, doubt or refuse: what happens with each proposed correction.

The first versions listed what was forbidden, and something was always missing. Here the question is the
other way round: *is there evidence that this was a mistake?*

- The written word does not exist and the new one looks or sounds like it: that is evidence. Apply.
- Both words exist. Then the correction must **remove a certain grammar problem** of the sentence
  (`grammar.py`), or it is only offered. A correct sentence has no problem to remove, so a harmful change
  between two real words has nothing to lean on.
- Some things are never touched: figures, links, blanks, names, negation, line breaks, and words that the
  writer did not write.

All the corrections of a passage are judged together, because some damage only shows in the whole: in
«Le père aide la mère» → «La mère aide le père» each step alone looks like an ordinary agreement.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass, field
from itertools import combinations
from typing import Iterable, Sequence

from dysfr.contracts import Edit, Lexicon, Verdict

from .align import changes
from .grammar import SUBJECT, Sentence, problems
from .protect import is_protected
from .sound import close_sound, is_grammatical_pair, same_sound, same_sound_loosely
from .text import Token, bare, edit_budget, is_atomic, is_word, near, norm, sentence_starts, tokenize
from .words import View, Word, calendar_of, number_of, same_inflection, view_of

APPLY, DOUBT, REFUSE = "apply", "doubt", "refuse"
#: Not a verdict yet: both words exist, so the sentence decides.
EVIDENCE = "evidence"
#: The written word exists but is hardly ever the one meant («kan», «foret»): apply unless the sentence gets worse.
LIKELY = "likely"
_ORDER = {APPLY: 0, LIKELY: 1, EVIDENCE: 2, DOUBT: 3, REFUSE: 4}

NEGATION = set("ne n pas jamais rien plus aucun aucune personne ni sans non guere nul nulle".split())
_CLITICS = {"y", "en"}
_GRAMMAR_WORDS = set(
    "je j tu il ils elle elles on nous vous me m te t se s le la l les lui leur leurs moi toi soi eux mon ma mes ton ta tes son sa ses "
    "notre nos votre vos un une des du de d ce cet cette ces au aux sur sous dans avec sans pour contre avant apres chez par entre vers "
    "et ou mais donc or ni car que qu qui quoi dont si quand comme tres trop peu assez".split()
)
_UNCOMMON, _COMMONER = 6, 8       # in steps of the frequency scale of the dictionary, which has 26
_UNITS = set("g kg mg l ml cl dl m cm mm km h min s e eur euro euros heures heure minutes minute".split())
_QUESTION = re.compile(r"(?:qu?|k|c)?e(?:s|c|ss|st|sc|t|ts)e?(?:qu|k|c)e?")
_PREFIXES = set("anti auto pre de des re mini maxi micro macro multi inter intra extra super hyper sur sous contre non co bi tri mono poly semi mal haut bas ex".split())
_CONTRACTED = {"à le": "au", "à les": "aux", "de le": "du", "de les": "des"}
#: Doubts that a sentence can still settle, if two separate problems disappear at once.
_HEARD = {"heard_number", "heard_gender"}
_AGREEMENTS = {"agreement", "agreement_after_be", "person"}
_PRONOUN = re.compile(r"-(?:t-)?(en|y|on|il|ils|elle|elles|tu|je|nous|vous|moi|toi|lui|ce|la|le|les|leur)\b")
_PLAIN = set(" \t\r\n\u00a0\u202f,.;:'’\"«»“”-–—")
_ENDS = re.compile(r"[?!.\s\u00a0\u202f]*")
_DOUBLED = re.compile(r"[,;:]\s*[.,;:!?]|\.\s+\.")
_REFORM = str.maketrans("îû", "iu")
_REFORM_KEEPS = {"du", "mur", "sur", "jeune", "mure", "sure", "croit", "cru", "crut"}     # «dû», «sûr»: the accent tells two words apart


@dataclass
class _Atom:
    """One separate change: tokens [i, j) become `new`."""
    i: int
    j: int
    new: list[str]
    action: str
    reason: str


@dataclass
class _Case:
    """One edit: it is applied whole or not at all."""
    atoms: list[_Atom] = field(default_factory=list)
    action: str = APPLY
    reason: str = "same_letters"

    def settle(self) -> None:
        for atom in self.atoms:
            if _ORDER[atom.action] > _ORDER[self.action] or self.reason == "same_letters":
                self.action, self.reason = atom.action, atom.reason


def judge_all(text: str, edits: Sequence[Edit], protected: Sequence[tuple[int, int]], lexicon: Lexicon) -> list[Verdict]:
    """One verdict per edit, in the same order. The edits must not overlap."""
    if not edits:
        return []
    page = _Page(text, view_of(lexicon))
    cases = [page.case(edit, protected) for edit in edits]
    _refuse_swaps(page, cases)
    page.weigh(cases)
    _follow_neighbours(page, cases)
    return [Verdict(case.action, case.reason) for case in cases]


class _Page:
    def __init__(self, text: str, view: View) -> None:
        self.text, self.view = text, view
        self.tokens: list[Token] = tokenize(text)
        self.starts = [t.start for t in self.tokens]
        self.opens = sentence_starts([t.text for t in self.tokens])

    # --- From an edit to separate changes between whole tokens ------------------------------------

    def case(self, edit: Edit, protected: Sequence[tuple[int, int]]) -> _Case:
        if is_protected(edit.start, edit.end, protected):
            return _Case(action=REFUSE, reason="protected")
        i, j = self._range(edit)
        start = self.tokens[i].start if i < len(self.tokens) else len(self.text)
        end = self.tokens[j - 1].end if j > i else start
        old = self.text[start:end]
        new = old[: edit.start - start] + edit.replacement + old[len(old) - (end - edit.end):]
        case = _Case()
        for a, b, piece in changes(old, new):
            low, high = self._index(start + a), self._index(start + b)
            if low < len(self.tokens) and self.tokens[low].start != start + a:      # inside a run of blanks
                high = max(high, low + 1)
            atom = _Atom(low, high, [t.text for t in tokenize(piece)], APPLY, "")
            atom.action, atom.reason = self._judge(atom)
            case.atoms.append(atom)
        case.settle()
        return case

    def _index(self, position: int) -> int:
        """The token that starts at a position, or the one that holds it."""
        k = bisect_right(self.starts, position) - 1
        return k + 1 if k < 0 or position >= self.tokens[k].end else k

    def _range(self, edit: Edit) -> tuple[int, int]:
        """The whole tokens an edit touches, with the neighbour it would stick to."""
        tokens, i = self.tokens, self._index(edit.start)
        j = i
        while j < len(tokens) and tokens[j].start < edit.end:
            j += 1
        if edit.start == edit.end and i < len(tokens) and tokens[i].start < edit.start:
            j = i + 1
        new = edit.replacement
        glue = re.compile(r"[\w'’-]")
        if i and tokens[i - 1].end == edit.start and new and glue.match(new[0]) and (is_word(tokens[i - 1].text) or tokens[i - 1].text == "-"):
            i -= 1
        if j < len(tokens) and tokens[j].start == edit.end and new and glue.match(new[-1]) and is_word(tokens[j].text) and not (new[-1] in "'’"):
            j += 1
        return i, j

    # --- One separate change ----------------------------------------------------------------------

    def _judge(self, atom: _Atom) -> tuple[str, str]:
        tokens = self.tokens
        old, new = [t.text for t in tokens[atom.i:atom.j]], atom.new
        o, r = "".join(old), "".join(new)
        if o.count("\n") != r.count("\n"):
            return REFUSE, "structure"
        if any(is_atomic(t) for t in (*old, *new)):
            return REFUSE, "protected"
        words, written = [t for t in new if is_word(t)], [t for t in old if is_word(t)]
        before = tokens[atom.i - 1].text if atom.i else ""
        after = tokens[atom.j].text if atom.j < len(tokens) else ""
        if not written and not words:
            return self._signs(o, r, before, after)
        if not written:
            return REFUSE, "adds_word"
        if not words:
            around = [t.text for t in tokens[max(0, atom.i - 2):atom.i] + tokens[atom.j:atom.j + 2] if is_word(t.text)]
            return (DOUBT, "repeated_word") if len(written) == 1 and norm(written[0]) in map(norm, around) else (REFUSE, "removes_word")
        if any(c.isdigit() for c in o + r):
            return REFUSE, "figure"
        if any(not (c.isalnum() or c in _PLAIN or c == "_" or "\u0300" <= c <= "\u036f") for c in o + r):
            return REFUSE, "symbol"
        previous = next((t.text for t in reversed(tokens[: atom.i]) if is_word(t.text)), "")
        if previous[-1:].isdigit() and norm(written[0]) in _UNITS and norm(o) != norm(r):
            return REFUSE, "figure"
        olds = {norm(bare(t)) for t in written}
        if _asks(o, r):
            sure = self.opens[atom.i] or not all(self.view[t].chosen for t in written)
            return (APPLY if sure else DOUBT), "segmentation"
        if any(p not in olds and f"-{p}" not in o.lower() for p in _PRONOUN.findall(r.lower())):
            return REFUSE, "adds_word"
        first = self.opens[atom.i]
        if o[:1].islower() and r[:1].isupper() and "".join(t.text for t in tokens[max(0, atom.i - 3):atom.i]).rstrip().endswith(".."):
            return REFUSE, "structure"
        a, b = _pieces(written), _pieces(words)
        if len(a) == len(b):
            previous = _pieces([previous])[-1] if previous else ""
            verdicts = [self._pair(x, y, first and k == 0, a[k - 1] if k else previous) for k, (x, y) in enumerate(zip(a, b)) if x != y]
            verdicts.append(self._joint(o, r, written, words))
            return max(verdicts, key=lambda v: _ORDER[v[0]])
        return self._cut(o, r, a, b, first)

    def _signs(self, o: str, r: str, before: str, after: str) -> tuple[str, str]:
        """Blanks and punctuation, with no word involved."""
        if is_atomic(before) or is_atomic(after):
            return REFUSE, "protected"               # «la capitale est ______ .»
        if before[-1:].isdigit() and after[:1].isdigit() or after[:1].isdigit() and (o + r).strip():
            return REFUSE, "figure"
        if not set(o) | set(r) <= _PLAIN | set("?!()"):
            return REFUSE, "symbol"
        if _ENDS.fullmatch(o + r) and re.search(r"[?!]", o + r) and o.strip() != r.strip():
            return DOUBT, "punctuation"
        near_by = before + r + after
        if _DOUBLED.search(near_by) and not _DOUBLED.search(before + o + after):
            return REFUSE, "punctuation"
        if o and r and not (o + r).strip():
            return REFUSE, "same_look"               # and it may be on purpose
        if {o.strip(), r.strip()} == {"'", "’"}:
            return REFUSE, "same_look"
        if o.strip() in {"'", "’", '"'} and r.strip() or o.strip() == r.strip() != "":
            return APPLY, "spaces"
        if not after and not (o + r).strip():
            return REFUSE, "same_look"
        if o.strip() or r.strip():
            return DOUBT, "punctuation"              # a comma can change who does what
        if not o and (before[-1:] in "'’" or after[:1] in {",", "."}) or not r and is_word(after) and before.strip():
            return REFUSE, "punctuation"
        return APPLY, "spaces"

    def _pair(self, o: str, r: str, first: bool, previous: str) -> tuple[str, str]:
        """One word instead of another. Whatever may be a name is only offered."""
        action, reason = self._compare(o, r, first, previous)
        if action in (APPLY, LIKELY, EVIDENCE) and reason not in {"capital", "same_look"} and self._may_be_a_name(o, r, first):
            return DOUBT, "name"
        return action, reason

    def _may_be_a_name(self, o: str, r: str, first: bool) -> bool:
        """A capital letter in the middle of a sentence, or at its start when the word is not a grammatical one."""
        if not o[:1].isupper():
            return False
        if not first:
            return True
        a, b = self.view[o], self.view[r]
        if b.n in _GRAMMAR_WORDS or b.determiner or b.adverb or r[-1:] in "'’" or o[1:] == r[1:]:      # «Kan», «Les», «Ecole»
            return False
        return a.name or not a.known or not (a.determiner or a.adverb or a.verb_only)

    def _compare(self, o: str, r: str, first: bool, previous: str) -> tuple[str, str]:
        a, b, no, nr = self.view[o], self.view[r], norm(o), norm(r)
        upper, upper_new = o[:1].isupper(), r[:1].isupper()
        if any(c.isupper() for c in o[1:]) != any(c.isupper() for c in r[1:]) or not o.isupper() and any(c.isupper() for c in o[1:]):
            return REFUSE, "name"                    # «OpenGL», «SNCF»
        if no == nr:
            if upper and not upper_new:
                return (DOUBT, "capital") if a.common else (REFUSE, "name")
            if upper and a.name and o.lower() != r.lower() and not (first and a.common):
                return DOUBT, "name"
            if not first and upper_new and not upper:
                return (APPLY, "capital") if b.name and not a.common else (DOUBT, "capital")
            if o.replace("’", "'") == r.replace("’", "'"):
                return REFUSE, "same_look"
            if o.lower() == r.lower() or bare(o) != o and bare(o).lower() == bare(r).lower():
                return APPLY, "capital"
            if not b.known:
                return REFUSE, "not_a_word"
            if not a.known or _same_since_1990(a, b):
                return APPLY, "accent"
            return LIKELY if _slip(a, b, True) else EVIDENCE, "accent"
        if upper and not first:
            return (DOUBT, "name") if not a.known and b.name and near(no, nr, 2) else (REFUSE, "name")
        if upper_new and not first:
            return REFUSE, "new_name"
        if not b.known:
            return REFUSE, "not_a_word"
        if first and upper and a.name and not a.common:
            return REFUSE, "name"
        alike = same_sound(o, r)
        if first and upper and not a.known and b.name and not (alike and b.common):
            return DOUBT, "name"
        person = SUBJECT.get(norm(bare(previous)))
        if person and person in a.finite and b.verb and person not in b.finite:
            return REFUSE, "person"
        for value in (number_of, calendar_of):
            if value(no) and value(no) != value(nr):
                return (DOUBT if alike else REFUSE), "figure"
        kin = same_inflection(a, b)
        if no in NEGATION and nr not in NEGATION:
            if no == "personne" and kin:
                return EVIDENCE, "agreement"
            return (DOUBT if alike else REFUSE), "negation"
        if nr in NEGATION and not alike and not (len(no) >= 4 and near(no, nr, 1)):
            return DOUBT, "negation"                 # «je sé pas» → «je ne pas»
        if (not kin or b.n in _GRAMMAR_WORDS) and _slip(a, b, alike):
            return LIKELY, "spelling"
        if a.known:
            return self._between_words(a, b, alike, kin)
        if first and upper and not (alike or same_sound_loosely(o, r) or sorted(no) == sorted(nr)):
            return DOUBT, "name"                     # «Naël» → «Napel»: it may be a name nobody listed
        if near(no, nr, edit_budget(no)) or close_sound(o, r):
            return APPLY, "spelling"
        return DOUBT, "far"

    def _between_words(self, a: Word, b: Word, alike: bool, kin: bool) -> tuple[str, str]:
        """Both exist, and the first was common enough to have been written on purpose."""
        if {a.n, b.n} in ({"il", "ils"}, {"elle", "elles"}):
            return EVIDENCE, "number"
        if a.lemmas & b.lemmas and not kin and not alike and b.finite and not (b.participle or b.infinitive):
            return DOUBT, "other_form"               # «ai» → «aurais»: another tense, and it sounds different
        if kin or a.lemmas & b.lemmas:
            if a.determiner and b.determiner and not alike and not {n for _, n in a.determiner} & {n for _, n in b.determiner}:
                return DOUBT, "heard_number"         # «mes habitude»: «mes» was heard, the mute «s» was forgotten
            if a.noun and b.noun and not a.finite and not a.adjective and not alike and not {g for g, _ in a.noun} & {g for g, _ in b.noun}:
                return DOUBT, "heard_gender"         # «cousin» and «cousine» are two people
            if alike and (a.n in _GRAMMAR_WORDS) != (b.n in _GRAMMAR_WORDS):
                return EVIDENCE, "homophone"         # «dan» and «dans»: a rank in judo has a plural too
            return EVIDENCE, "agreement"
        if alike:
            if b.frequency < _UNCOMMON and not b.verb:
                return DOUBT, "homophone"
            if is_grammatical_pair(a.text, b.text) or a.n in _GRAMMAR_WORDS or b.n in _GRAMMAR_WORDS:
                return EVIDENCE, "homophone"
            if (a.noun or a.adjective) and (b.noun or b.adjective) and not (b.verb and not a.verb):
                return DOUBT, "homophone"            # «maire» and «mère»: only the writer knows
            return EVIDENCE, "homophone"
        if a.n in _GRAMMAR_WORDS and b.n in _GRAMMAR_WORDS:
            return REFUSE, "grammar_word"
        if near(a.n, b.n, 1) and min(len(a.n), len(b.n)) >= 4 and a.verb_only and not b.verb:
            return EVIDENCE, "other_word"            # «une rode bleue» → «une robe bleue»
        return DOUBT, "other_word"

    def _joint(self, o: str, r: str, written: list[str], words: list[str]) -> tuple[str, str]:
        """Same number of pieces: only the hyphens or blanks between them may change."""
        if len(written) == len(words):
            return (DOUBT, "segmentation") if _marks(o) > _marks(r) else (APPLY, "spelling")
        whole = self.view[min(written, words, key=len)[0]]
        if norm(o) == norm(r) and norm(o) == "peutetre":
            return EVIDENCE, "segmentation"
        if len(words) < len(written):                # a hyphen appears
            verb, rest = self.view[written[0]], "".join(written[1:])
            asks = verb.finite and "-" not in rest and _PRONOUN.search(r.lower())
            sure = whole.entries and not number_of(norm(written[0])) or asks or r.lower().startswith("est-ce")
            return (APPLY if sure else DOUBT), "segmentation"
        return DOUBT, "segmentation"

    def _cut(self, o: str, r: str, a: list[str], b: list[str], first: bool) -> tuple[str, str]:
        """Words that were joined or cut: «jai» → «j'ai», «parsque» → «parce que», «en suite» → «ensuite»."""
        if abs(len(a) - len(b)) > 2:
            return REFUSE, "adds_word" if len(b) > len(a) else "removes_word"
        no, nr = norm(o), norm(r)
        if _CONTRACTED.get(o.lower()) == r.lower():
            return EVIDENCE, "contraction"
        if any(any(c.isupper() for c in t[1:]) for t in a) and not o.isupper():
            return REFUSE, "name"
        if any(t[:1].isupper() for t in a[0 if not first else 1:]):
            return REFUSE, "name"                    # «Mme Lefort», «M. Leroux»
        glued = len(a) == 1 and len(b) > 1 and _marks(r) == _marks(o) and not self.view[a[0]].common
        if glued and a[0][:1].isupper() and not (self.view[b[0]].adverb and norm(b[0]) not in _PREFIXES):
            return DOUBT, "name"
        article = len(a) == 1 and len(b) == 2 and norm(b[0]) in {"l", "d"} and self.view[b[1]].noun and norm(b[1]) not in {"abord", "accord", "habitude"}
        if article and a[0][:1].isupper() and not self.view[a[0]].common and o.isascii():
            return DOUBT, "name"                     # «Loiseau», «Lami»
        if glued and norm(b[0]) in _PREFIXES:
            return DOUBT, "segmentation"             # «antidérapant», «déstigmatiser»: words nobody listed
        if any(not self.view[t].known for t in b) or any(t[:1].isupper() for t in b[1:]) and not any(t[:1].isupper() for t in a):
            return REFUSE, "not_a_word"
        real = all(self.view[t].chosen for t in a)
        if len(a) == 1 and _marks(r) == _marks(o) and self.view[a[0]].known:
            real = True                              # a word, however rare, is not two by chance
        if real and len(a) == 1 and no == nr and _marks(r) > _marks(o):      # «na», «sen»: an apostrophe is missing
            only = self.view[a[0]]
            real = only.frequency > 1 and bool(only.verb or only.determiner) or only.frequency > _UNCOMMON + 4
        if no == nr:
            return (EVIDENCE if real else APPLY), "segmentation"
        olds, news = {norm(bare(t)) for t in a}, {norm(bare(t)) for t in b}
        alike = same_sound(o, r)
        if olds & NEGATION - news:
            return (DOUBT if alike else REFUSE), "negation"
        if (news & {"ne", "n"}) - olds and not alike:
            return REFUSE, "negation"
        if olds & _CLITICS - news and not alike:
            return REFUSE, "removes_word"
        lost = [t for t in a if self.view[t].chosen and norm(t) not in news and not any(same_sound(t, w) for w in b)]
        if lost and not alike:                       # «alon a» → «allons», «des» → «de l'»
            return (DOUBT, "heard_number") if self.view[lost[0]].determiner and len(b) >= len(a) else (REFUSE, "removes_word")
        if real:
            return (EVIDENCE if alike or near(no, nr, 1) else DOUBT), "segmentation"
        if alike:
            return APPLY, "segmentation"
        loose = same_sound_loosely(o, r)
        if _marks(r) > _marks(o) and not loose:
            return (DOUBT if near(no, nr, 1) else REFUSE), "other_word"      # «depui» → «d'appui»
        if near(no, nr, 2) or close_sound(o, r):
            return APPLY, "segmentation"
        return DOUBT, "far"

    # --- Evidence -----------------------------------------------------------------------------------

    def weigh(self, cases: Sequence[_Case]) -> None:
        """Decide what waits for evidence, sentence by sentence, in the text as it is being corrected."""
        for low, high in self._sentences([c for c in cases if c.action in (EVIDENCE, LIKELY) or c.reason in _HEARD]):
            here = [c for c in cases if c.atoms and low <= c.atoms[0].i and c.atoms[-1].j <= high]
            scale = _Scale(self, low, high, [c for c in here if c.action == APPLY], [c for c in here if c.action in (EVIDENCE, LIKELY)])
            scale.run()
            scale.reconsider([c for c in here if c.action == DOUBT and c.reason in _HEARD])
        for case in cases:
            if case.action in (EVIDENCE, LIKELY):
                case.action = DOUBT

    def _sentences(self, cases: Iterable[_Case]) -> list[tuple[int, int]]:
        spans: list[tuple[int, int]] = []
        for case in cases:
            low, high = case.atoms[0].i, case.atoms[-1].j
            while low > 0 and not (self.opens[low] and is_word(self.tokens[low].text)):
                low -= 1
            while high < len(self.tokens) and not (self.opens[high] and is_word(self.tokens[high].text)):
                high += 1
            if not spans or spans[-1] != (low, high):
                spans.append((low, high))
        return list(dict.fromkeys(spans))


class _Scale:
    """The grammar problems of one sentence with and without each correction."""

    def __init__(self, page: _Page, low: int, high: int, given: list[_Case], waiting: list[_Case]) -> None:
        self.page, self.low, self.high, self.given, self.waiting = page, low, high, given, waiting
        self.taken: list[_Case] = []
        self._seen: dict[frozenset[int], list[str]] = {}

    def problems(self, extra: Iterable[_Case] = ()) -> list[str]:
        chosen = [*self.taken, *extra]
        mark = frozenset(map(id, chosen))
        if mark not in self._seen:
            atoms = sorted((a for c in (*self.given, *chosen) for a in c.atoms), key=lambda a: (a.i, a.j))
            tokens, at = [], self.low
            for atom in atoms:
                tokens += [t.text for t in self.page.tokens[at:atom.i]]
                tokens += atom.new
                at = max(at, atom.j)
            tokens += [t.text for t in self.page.tokens[at:self.high]]
            self._seen[mark] = [name for _, name in problems(sentence_of(tokens, self.page.view))]
        return self._seen[mark]

    def run(self) -> None:
        for case in [c for c in self.waiting if c.action == LIKELY]:
            if len(self.problems([case])) <= len(self.problems()):
                self._take([case], case.reason)
        changed = True
        while changed and self.waiting:
            changed = False
            for size in (1, 2, 3):
                for group in self._groups(size):
                    before, after = self.problems(), self.problems(group)
                    if len(after) >= len(before):
                        continue
                    if size > 1 and any(len(self.problems([c for c in group if c is not one])) <= len(after) for one in group):
                        continue                     # one of them brings nothing: it must wait on its own
                    solved = _solved(before, after)
                    if solved in _AGREEMENTS and not all(self._agrees(case) for case in group):
                        continue
                    self._take(group, solved)
                    changed = True
                    break
                if changed:
                    break

    def reconsider(self, heard: Iterable[_Case]) -> None:
        """«Le fleurs sont fanées»: the article was heard, but the verb and the noun both speak against it."""
        for case in heard:
            if len(self.problems([case])) <= len(self.problems()) - 2:
                case.action = APPLY
                self.taken.append(case)

    def _take(self, group: Iterable[_Case], reason: str) -> None:
        for case in group:
            case.action, case.reason = APPLY, reason or case.reason
            self.waiting.remove(case)
            self.taken.append(case)

    def _agrees(self, case: _Case) -> bool:
        """An agreement is mended with the same word, not with another one that hides it: «prêt» → «près»."""
        for atom in case.atoms:
            old = [t.text for t in self.page.tokens[atom.i:atom.j] if is_word(t.text)]
            new = [t for t in atom.new if is_word(t)]
            if atom.action == EVIDENCE and len(old) == len(new) == 1 and atom.reason != "number" and not is_grammatical_pair(old[0], new[0]):
                a, b = self.page.view[old[0]], self.page.view[new[0]]
                if b.infinitive and not a.infinitive:
                    return False                     # «les faits regroupé» → «regrouper» only hides the agreement
                rare = a.frequency <= 1 < _COMMONER <= b.frequency and same_sound(a.text, b.text)       # «bruie» → «bruit»
                if not rare and not same_inflection(a, b) and not (a.lemmas & b.lemmas and same_sound_loosely(a.text, b.text)):
                    return False
        return True

    def _groups(self, size: int) -> Iterable[tuple[_Case, ...]]:
        """Corrections of the same place: far apart they do not explain each other."""
        for group in combinations(self.waiting, size):
            if all(b.atoms[0].i - a.atoms[-1].j <= 6 for a, b in zip(group, group[1:])):
                yield group


def sentence_of(tokens: Iterable[str], view: View) -> Sentence:
    words, breaks, cut, question = [], [], False, False
    for token in tokens:
        if is_word(token) and not is_atomic(token):
            words.append(view[token])
            breaks.append(cut)
            cut = False
        elif not token.isspace():
            cut, question = True, question or token == "?"
    return Sentence(words, breaks, question)


def _solved(before: list[str], after: list[str]) -> str:
    left = list(after)
    for name in before:
        if name in left:
            left.remove(name)
        else:
            return name
    return ""


def _refuse_swaps(page: _Page, cases: Sequence[_Case]) -> None:
    """X → Y next to Y → X trades two roles. Small grammatical words do it by chance: «et … est»."""
    pairs = []
    for case in cases:
        for atom in case.atoms:
            old = "".join(t.text for t in page.tokens[atom.i:atom.j])
            pairs.append((norm(old), norm("".join(atom.new)), sum(page.opens[: atom.i]), old, "".join(atom.new), case))
    for (o, r, at, old, new, case), (o2, r2, at2, _, _, other) in combinations(pairs, 2):
        if o != r and (o, r) == (r2, o2) and abs(at - at2) <= 1 and not is_grammatical_pair(old, new):
            for one in (case, other):
                one.action, one.reason = REFUSE, "swap"


def _follow_neighbours(page: _Page, cases: Sequence[_Case]) -> None:
    """A blank shares the fate of the sign it touches."""
    for case in cases:
        if case.action == APPLY and case.reason == "spaces" and case.atoms:
            i, j = case.atoms[0].i, case.atoms[-1].j
            if any(c.action != APPLY and c.atoms and (c.atoms[0].i == j or c.atoms[-1].j == i) for c in cases):
                case.action, case.reason = DOUBT, "linked"


def _asks(o: str, r: str) -> bool:
    """«eske», «quesque»: the question is one word to the ear and three on paper."""
    return bool(re.match(r"(?:qu['’])?est-ce\b", r.lower()) and _QUESTION.fullmatch(norm(o)))


def _slip(a: Word, b: Word, alike: bool) -> bool:
    """A rare word one step away from a very common one: «sui», «tain», «fiat». The dictionary gives 1 to words without data."""
    if not a.known or a.verb or bare(a.text) != a.text or a.frequency > _UNCOMMON:
        return False
    if alike and not (a.noun or a.adjective):
        return True
    if b.frequency < a.frequency + _COMMONER:
        return False
    return near(a.n, b.n, 1) and _swapped_letters(a.n, b.n) if a.frequency == 1 and not a.n == b.n else alike or near(a.n, b.n, 1)


def _swapped_letters(a: str, b: str) -> bool:
    return len(a) == len(b) and sorted(a) == sorted(b) and near(a, b, 1)


def _pieces(words: Iterable[str]) -> list[str]:
    return [p for t in words for p in t.split("-") if p]


def _marks(text: str) -> int:
    return text.count("'") + text.count("’")


def _same_since_1990(a: Word, b: Word) -> bool:
    """«maitresse» = «maîtresse»: the reform drops the circumflex on i and u, except where it tells words apart."""
    if not a.verb and not a.entries:
        return True
    if not {t for _, t in a.entries} & {t for _, t in b.entries}:       # «vint» and «vînt» are two tenses
        return False
    return a.form.translate(_REFORM) == b.form.translate(_REFORM) and a.n.rstrip("s") not in _REFORM_KEEPS
