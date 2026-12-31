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
    "separable differential equations": r"(?:separate (?:the )?variables|separate x and y) in (?:a )?(?:separable )?differential equation",
    "spin only magnetic moment": r"spin only (?:magnetic )?moment depend on (?:the )?(?:number of )?unpaired electrons",
    "burette readings": r"(?:find|calculate|determine) (?:the )?(?:delivered volume|volume delivered) from (?:two )?burette readings",
    "standard cell potential": r"(?:find|calculate) (?:standard )?cell (?:emf|potential) (?:from|using) (?:standard )?reduction potentials",
    "counting a union": r"(?:count|find the number of) (?:the )?elements in (?:the )?union of two (?:overlapping )?sets",
    "triangle area using vectors": r"(?:find|calculate) (?:the )?area of a triangle (?:using|with) (?:a |the )?cross product",
    "exclusive or gate": r"(?:an )?xor gate (?:work|behave)(?: when (?:its |both )?inputs are equal)?",
    "reaction enthalpy from bond energies": r"(?:find|estimate|calculate) (?:the )?(?:enthalpy|heat) of reaction (?:using|from) (?:mean )?bond (?:energies|enthalpies)",
    "vernier zero correction": r"correct (?:a )?vernier reading for (?:a )?(?:positive |negative )?zero error",
    "horizontal velocity of a projectile": r"horizontal (?:component of )?velocity (?:stay|remain) constant (?:during|in) (?:ideal )?projectile motion",
    "time of flight of a projectile": r"(?:find |calculate )?(?:the )?(?:time of flight|flight time) (?:of|for) (?:a )?projectile(?: (?:at|for) (?:the )?same (?:level|height))?",
    "work energy theorem": r"(?:net )?work (?:relate to|change|affect) (?:the )?kinetic energy(?: of a body)?",
    "rolling without slipping": r"(?:a )?(?:rolling (?:body|ball|wheel)) have (?:both )?(?:rotational and translational|translational and rotational) kinetic energy",
    "parallel axis theorem": r"moment of inertia change (?:when|if) (?:the )?axis (?:is )?shifted parallel to itself",
    "gravity inside a uniform sphere": r"(?:gravity|gravitational field) (?:change|vary) (?:inside|within) (?:a )?uniform (?:sphere|planet)",
    "rms speed of gas molecules": r"(?:rms|root mean square) speed (?:of (?:a |an )?(?:ideal )?gas )?(?:depend on|vary with) (?:absolute temperature|temperature|molar mass)",
    "thin lens sign convention": r"(?:apply|use) (?:the )?(?:cartesian )?sign convention for (?:a )?thin lens",
    "beats in sound": r"(?:calculate|find) (?:the )?beat frequency(?: of two tuning forks)?",
    "floating and buoyancy": r"(?:calculate|find) (?:the )?fraction of (?:a )?floating (?:block|object) (?:that is )?submerged",
    "first order half life": r"half life of (?:a )?first order reaction (?:depend on|independent of) (?:initial )?concentration",
    "buffer at half equivalence": r"ph (?:equal|equal to) pka at (?:the )?half equivalence point",
    "grignard reagents and water": r"(?:grignard reagents? (?:react with|destroyed by) water|water destroy (?:a )?grignard reagent)",
    "radii of isoelectronic ions": r"(?:compare|order|arrange) (?:the )?(?:sizes|radii) of isoelectronic ions",
    "coordination number": r"(?:find|calculate|determine|count) (?:the )?coordination number(?: of (?:a )?(?:complex|metal ion))?",
    "basicity of aniline": r"aniline (?:a )?(?:weaker base|less basic) than (?:methylamine|an alkylamine|alkylamines)",
    "reducing sugars": r"(?:identify|recognise|recognize) (?:a )?reducing sugar",
    "continuity at a point": r"(?:check (?:if|whether) (?:a )?function is continuous at (?:a )?point|(?:a )?function continuous at (?:a )?point)",
    "vector projection": r"(?:compute|find|calculate) (?:the )?(?:scalar |vector )?projection of (?:a |one )?vector (?:on|onto) another(?: vector)?",
    "conditional probability": r"(?:find|calculate|compute) (?:the )?conditional probability(?: of a given b)?",
    "constant term in a binomial expansion": r"(?:find|determine|locate) (?:the |a )?constant term in (?:a |the )?binomial expansion",
    "complex modulus and distance": r"(?:modulus|absolute value) of z (?:minus a )?represent (?:on|in) (?:an |the )?(?:argand diagram|complex plane)",
    "median from a frequency table": r"(?:find|calculate) (?:the )?median (?:from|using) (?:a )?(?:discrete )?frequency table",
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
    # Do not discard a mathematical operator and silently change a request.
    if re.search(r"[=+*/<>−×÷^]|(?<=\d)-", question):
        return None
    q = " ".join(re.findall(r"\w+", question.casefold()))
    q = re.sub(
        r"^(?:please )?(?:can you |could you )?(?:explain|teach me|define|what is|what s|what are|tell me about|help me understand) (?:the |a |an )?",
        "",
        q,
    )
    q = re.sub(r" (?:with (?:an )?example|in simple (?:terms|words)|please|briefly)$", "", q)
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
