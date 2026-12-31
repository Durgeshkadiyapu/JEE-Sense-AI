"""Rank optional study-card choices locally. Only explicit matches can reach generation."""

import math
import re
from collections import Counter, defaultdict
from difflib import get_close_matches

from app.concept_lessons import LESSONS

STOP = frozenset("""
why what how when does explain help with and can you from the have that for about this please
example are which tell change changes using use there between check find should calculate
would could these give need another gets get two three both some same after before where
difference during there simple words more called always point explain determine one whether
""".split())

# Search-only equivalents. A related phrase never substitutes for a confirmed topic.
EQUIVALENTS = {
    "gradient": "slope", "rolls": "rolling", "rolled": "rolling", "ke": "kinetic",
    "resistors": "resistor", "resistances": "resistance", "branches": "branch",
    "caliper": "calipers", "callipers": "calipers", "centre": "center",
    "litres": "litre", "liter": "litre", "liters": "litre", "kg": "kilogram",
    "kilograms": "kilogram", "concentrations": "concentration", "concs": "concentration",
    "neutralisation": "neutralization", "ionisation": "ionization", "vapour": "vapor",
    "halflife": "half life", "units": "unit", "consistency": "consistent",
    "orthogonal": "perpendicular", "titre": "titer",
    "brightness": "intensity",
}

HINTS = {
    "limiting reagent": "reactant runs out first consumed completely used up reaction yield",
    "geometric meaning of a derivative": "gradient tangent slope curve",
    "area under a velocity time graph": "signed displacement v t plot",
    "parallel resistors": "resistor branch net resistance equivalent resistor",
    "photoelectric effect": "brightness electrons intensity threshold frequency emission",
    "dimensional analysis": "unit consistency physical dimensions",
    "shape of water": "h2o lone pairs bent molecular geometry",
    "integration by substitution": "transformed upper lower bounds variable substitution definite integrals",
    "onto functions": "mapping targets codomain covered surjection",
    "terminal voltage of a cell": "closed circuit open circuit load voltage drop internal resistance",
    "conditional probability": "sample space reduced known outcome",
    "molarity and molality": "moles solute litre solution kilogram solvent",
    "buffer at half equivalence": "equal concentrations weak acid conjugate base ph titration",
    "grignard reagents and water": "grignard moisture destroys dry ether",
    "work energy theorem": "net work kinetic energy",
    "basicity of aniline": "aromatic amines lone pair benzene",
}


def tokens(text):
    terms = re.findall(r"[a-z]+[0-9]*[a-z]*", text.lower())
    return [part for word in terms if (len(word) > 2 or word in {"ph", "ke", "hf", "hi", "kg"})
            and word not in STOP for part in EQUIVALENTS.get(word, word).split()]


def _document(card):
    title = card["topic"]
    primary = tokens(" ".join([title] * 3 + card["aliases"] + [HINTS.get(title, "")]))
    words = Counter(primary + tokens(card["explanation"]) + tokens(card["example"]))
    return card, words, sum(words.values()), frozenset(primary)


DOCS = [_document(card) for card in LESSONS]
DF = Counter(word for _, doc, _, _ in DOCS for word in doc)
AVG = sum(length for _, _, length, _ in DOCS) / len(DOCS)
VOCAB = sorted(set().union(*(primary for _, _, _, primary in DOCS)))
NEAR = defaultdict(list)
for word in VOCAB:
    for length in range(len(word) - 1, len(word) + 2):
        NEAR[length].append(word)


def _terms(question):
    terms = set(tokens(question))
    hits = terms & DF.keys()
    # Limit work on long/unfamiliar requests. Never correct short scientific symbols.
    for t in sorted(terms - hits)[:12]:
        if 6 <= len(t) <= 25:
            hits.update(get_close_matches(t, NEAR.get(len(t), ()), n=1, cutoff=.85))
    return sorted(hits)


def suggest_topics(question, subject=None, chapter=None):
    terms = _terms(question)
    if not terms:
        return []
    ranked = []
    for card, doc, length, primary in DOCS:
        if (subject and card["subject"] != subject) or (chapter and card["chapterId"] != chapter):
            continue
        hits = [t for t in terms if t in doc]
        focused = primary.intersection(hits)
        if not focused and len(hits) < 2:
            continue
        score = sum(
            math.log1p((len(DOCS) - DF[t] + 0.5) / (DF[t] + 0.5))
            * doc[t] * 2.2 / (doc[t] + 1.2 * (0.25 + 0.75 * length / AVG))
            for t in hits
        )
        if score > 0:
            ranked.append((-(score + 1.5 * len(focused)), card["topic"]))
    return [name for _, name in sorted(ranked)[:3]]


def suggestions(body):
    return suggest_topics(body.question, body.subject, body.chapterId)
