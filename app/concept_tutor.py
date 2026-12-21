"""Attach a short local lesson only to an explicitly supported question and source."""

import re

from pydantic import BaseModel

from app.concept_lessons import LESSONS


class Lesson(BaseModel):
    topic: str
    evidence_id: str
    explanation: str
    example: str
    check: str
    answer: str


# Constrain paraphrases to the relation taught. Extra conditions, numbers
# and negated premises must not silently become a general lesson.
RELATIONS = {
    "static friction": "static friction (?:sometimes )?(?:smaller|less) than (?:its |the )?(?:limiting value|maximum(?: value)?)",
    "kinetic energy and speed": "kinetic energy (?:change )?(?:when|if) (?:the )?speed doubles(?: at (?:fixed|constant) mass)?",
    "conservation of momentum": "(?:condition for )?conservation of (?:linear )?momentum",
    "isotopes": "(?:two )?isotopes (?:have|differ in) (?:different )?mass(?:es| numbers)?",
    "catalysts": "(?:adding )?(?:a )?catalyst (?:increase|change|affect) (?:the )?(?:reaction rate|rate of reaction)",
    "limiting reagent": "(?:identify|find|determine) (?:a |the )?limiting (?:reactant|reagent)",
    "independent events": "(?:tell whether |check if )?(?:two )?events (?:are |being )?independent",
    "arithmetic progression": "common difference (?:of|in) (?:an )?arithmetic (?:sequence|progression)",
    "geometric meaning of a derivative": "(?:meaning of )?(?:a |the )?derivative (?:at a point )?on (?:a |the )?(?:graph|curve)",
    "complement rule": "probability of (?:the )?complement (?:of (?:an |the )?event)?",
    "inertia": "(?:a )?(?:passenger|person) (?:move|fall|lean) forward when (?:a |the )?(?:bus|car) (?:brakes|stops|slows down)",
    "frequency and period": "(?:relation(?:ship)? between )?(?:frequency and period|period and frequency)",
    "parallel resistors": "(?:connecting )?resistors in parallel|parallel resistors (?:reduce|decrease|lower) (?:the )?(?:equivalent |total )?resistance",
    "unit of electric charge": "(?:si )?unit (?:of|for) (?:electric )?charge",
    "photoelectric effect": "photo ?electric effect",
    "oxidation": "oxidation(?: reaction)?(?: in terms of electrons)?",
    "shape of water": "water (?:have a bent (?:molecular )?shape|bent)|(?:molecular )?(?:geometry|shape) of (?:water|h2o)",
    "conjugate acid base pair": "conjugate acid (?:and )?base pairs?",
    "neutral pH": "ph of (?:a )?neutral (?:aqueous )?solution at 25 (?:degrees? celsius|c)",
    "atomic radius across a period": "atomic radius (?:usually |generally )?decrease across (?:a |the )?period",
    "derivative of sine": "derivative of (?:sin|sine) x(?: with x in radians| in radians)?",
    "quadratic discriminant": "discriminant (?:determine|affect) (?:the )?(?:number of )?(?:real )?roots of (?:a )?quadratic(?: equation)?",
    "permutations and combinations": "(?:difference between )?permutations (?:different from|differ from|and|vs) combinations",
    "perpendicular vectors": "dot product of (?:two )?(?:orthogonal|perpendicular) vectors",
}


def match(question):
    # Full phrases avoid turning a specific calculation or a false premise into
    # a generic answer just because it includes the topic name.
    q = " ".join(re.findall(r"\w+", question.casefold()))
    q = re.sub(
        r"^(?:please )?(?:can you |could you )?(?:explain|teach me|define|what is|what are|tell me about) (?:the |a |an )?",
        "",
        q,
    )
    q = re.sub(r" (?:with (?:an )?example|in simple terms|please)$", "", q)
    relation = re.sub(
        r"^(?:why (?:is|are|do|does)|how (?:can i|can|do i|do|does|are)|when is) (?:the )?", "", q
    )
    return next(
        (
            card
            for card in LESSONS
            if q in card["aliases"]
            or (card["topic"] in RELATIONS and re.fullmatch(RELATIONS[card["topic"]], relation))
            or "what is " + q in card["aliases"]
            or "what are " + q in card["aliases"]
        ),
        None,
    )
