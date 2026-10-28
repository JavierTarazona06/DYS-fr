"""One short French sentence for each reason the core gives.

The same key can come with an applied correction or with a doubt, so the sentences describe the place
and never announce what was done. No grammar terms beyond «verbe», «nom» and «accent», and an example
where a rule would be long. A key without a sentence gives "": the window then explains the kind of mistake.
"""

from __future__ import annotations

LONGEST = 90

_SENTENCES = {
    # How the word is written
    "spelling": "Ce mot ne s’écrit pas comme ça.",
    "accent": "L’accent manque, ou ce n’est pas le bon.",
    "capital": "Un nom propre prend une majuscule, un mot courant n’en prend pas.",
    "homophone": "Ces mots se prononcent presque pareil. Le sens aide à choisir.",
    "segmentation": "À l’oral, on n’entend pas toujours où les mots se séparent.",
    "one_word": "Ces morceaux s’écrivent ensemble : c’est un seul mot.",
    "repeated_word": "Le même mot est écrit deux fois de suite.",
    "contraction": "« à le » devient « au », « de les » devient « des ».",
    "elision": "Ce petit mot change selon la lettre qui suit : l’école, cet ami.",
    "spaces": "Il y a un espace en trop, ou il en manque un.",
    "punctuation": "Un autre signe peut changer le sens de la phrase.",
    "linked": "Cela dépend de la correction du mot d’à côté.",
    # Words that go together
    "agreement": "Ces mots vont ensemble : ils s’accordent.",
    "agreement_after_be": "Après « être », le mot s’accorde : elle est partie, ils sont partis.",
    "participle_after_have": "Après « avoir », ce mot ne prend ni « e » ni « s » : elle a mangé.",
    "number": "Un seul, ou plusieurs ? La fin du mot le montre, même si elle ne s’entend pas.",
    "heard_number": "Un seul, ou plusieurs ? Le nom et le petit mot devant vont ensemble.",
    "heard_gender": "Masculin ou féminin ? Le nom et le petit mot devant vont ensemble.",
    # Verbs
    "person": "La fin du verbe change avec la personne : tu manges, ils mangent.",
    "have_without_participle": "Après « avoir », on écrit : il a mangé, il a fini, il a pris.",
    "be_without_participle": "Après « être », on écrit : elle est tombée, il est parti.",
    "infinitive_expected": "Ici, le verbe garde sa forme de base : manger, finir, prendre.",
    "indicative_expected": "Ici, le verbe dit un fait : il est, il a, il voit.",
    "order_expected": "Pour donner un ordre, on met un trait d’union : dis-moi.",
    "two_verbs": "Deux verbes se suivent ici. L’un des deux est sans doute un autre mot.",
    "verb_expected": "On attend un verbe ici, et un autre mot se prononce presque pareil.",
    "subject_without_verb": "Après « il », « elle » ou « on », on attend un verbe.",
    "subject_expected": "On attend ici le mot qui dit qui fait l’action.",
    "reflexive_expected": "« s’est » va avec un verbe : elle s’est levée.",
    "other_form": "C’est le même mot, sous une autre forme.",
    # Small words that sound the same
    "determiner_alone": "Ce petit mot annonce un nom, mais aucun nom ne le suit.",
    "determiner_without_noun": "Ce petit mot annonce un nom. Sans nom, il s’écrit autrement.",
    "bare_noun_after_have": "Après « avoir », on n’attend pas ce mot tout seul.",
    "article_expected": "Il manque un petit mot devant le nom : le, la, un, une.",
    "demonstrative_expected": "« ces » montre quelque chose, « ses » veut dire : à lui ou à elle.",
    "possessive_expected": "« mes », « ta », « sa » disent à qui est la chose.",
    "possessive_pronoun": "« le nôtre » et « le vôtre » prennent un accent.",
    "this_is_expected": "« c’est » veut dire « cela est ».",
    "noun_after_se": "« ce » va devant un nom, « se » va devant un verbe.",
    "pronoun_before_participle": "« l’a » contient le verbe « avoir » : il l’a vu.",
    "orphan_negation": "« ne » va avec un autre mot : pas, plus, jamais, rien.",
    "little_expected": "« peu » veut dire : pas beaucoup.",
    "ready_expected": "« prêt » veut dire : préparé. « près » veut dire : à côté.",
    "there": "« là » avec un accent veut dire : à cet endroit.",
    "where": "« où » avec un accent parle d’un lieu ou d’un moment.",
    "or": "« ou » sans accent veut dire : ou bien.",
    "preposition_expected": "On attend ici un petit mot comme « dans », « à » ou « sans ».",
    "fixed_expression": "C’est une expression toute faite : elle s’écrit toujours ainsi.",
    # Only the writer knows
    "name": "C’est peut-être le nom d’une personne ou d’un lieu : à vous de voir.",
    "other_word": "Les deux mots existent. Le sens de la phrase aide à choisir.",
    "far": "Ce mot est assez loin de ce que vous avez écrit : à vous de voir.",
    "figure": "Il s’agit d’un nombre, d’une date ou d’une mesure : à vous de vérifier.",
    "negation": "Ce changement touche « ne », « pas » ou « jamais » : il peut inverser le sens.",
    # Refused. The window only shows how many, but every key has its sentence
    "adds_word": "Cela ajouterait un mot que vous n’avez pas écrit.",
    "removes_word": "Cela effacerait un mot que vous avez écrit.",
    "grammar_word": "Cela remplacerait un petit mot important de la phrase.",
    "new_name": "Cela mettrait un nom que vous n’avez pas écrit.",
    "not_a_word": "Le mot proposé n’est pas dans le dictionnaire.",
    "protected": "On ne touche pas ici : lien, adresse, nombre ou blanc laissé exprès.",
    "same_look": "Cela ne changerait que l’apparence du mot.",
    "same_letters": "Ce mot reste comme vous l’avez écrit.",
    "structure": "Cela changerait les lignes ou les paragraphes.",
    "swap": "Cela échangerait deux mots, et la phrase dirait autre chose.",
    "symbol": "Cela changerait un symbole.",
}


def explain(key: str) -> str:
    return _SENTENCES.get(key, "")
