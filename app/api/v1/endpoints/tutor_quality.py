"""Extra vetoes for new drafts. These do not certify any reasoning."""
import re
from fractions import Fraction

from . import arithmetic

# Deliberately conservative. Conflicting calculations need another review even
# when the explanation ends in the right option.
REVERSAL = re.compile(
    r"\b(?:wait|recalculat\w*|miscalculat\w*|misread|i was wrong|i made a mistake|"
    r"none of the options (?:fits?|matches?)|no (?:exact|matching) option|"
    r"i (?:guess|cannot|can't)|cannot determine|not enough information|"
    r"image is (?:unclear|blurry)|not (?:legible|readable))\b", re.IGNORECASE
)
OPTION = re.compile(
    r"(?:^|\b(?:correct|choose|select|answer(?: is)?|hence|thus|therefore)[,: ]+)"
    r"(?:option|choice)\s*\(?([1-4])\)?(?:[. !]|$)", re.IGNORECASE
)

def flags(row,draft):
    found=set()
    for part in [draft.problem,*draft.steps]:
        if re.search(r"[\x00-\x08\x0b-\x1f]|[\u202a-\u202e\u2066-\u2069]",part):
            found.add("control_character")
        if bad_conversion(part):
            found.add("energy_conversion")
        if REVERSAL.search(part):
            found.add("uncertain_derivation")
    if row["type"]=="MCQ":
        for part in draft.steps:
            if any(opt!=draft.answer for opt in OPTION.findall(part)):
                found.add("conflicting_options")
    if len(draft.steps)<2 or len(set(draft.steps))<2:
        found.add("incomplete_explanation")
    if arithmetic.inspect_steps(draft.steps)["conflicting_steps"]:
        found.add("arithmetic_conflict")
    return sorted(found)

def gate(row,drafts):
    return next((issue for draft in drafts for issue in flags(row,draft)),None)


# Scientific notation is common in physics. Accept only signed decimal
# constants and tightly bounded exponents, never Python expressions.


NUMBER=r"[+-]?(?:\d{1,16}(?:\.\d{0,16})?|\.\d{1,16})"
POWER=r"(?:[eE]|[×*]\s*10\s*\^\s*)(?:\{?([+-]?\d{1,2})\}?)"
SCALAR=re.compile(rf"({NUMBER})\s*(?:{POWER})?")
ENERGY=re.compile(rf"(?<![\w.^])({NUMBER}\s*(?:{POWER})?)\s*(J|eV)\s*=\s*({NUMBER}\s*(?:{POWER})?)\s*(J|eV)\b")
SUPERSCRIPTS=str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺","0123456789-+")

def magnitude(s):
    match=SCALAR.fullmatch(s.strip())
    if not match:
        return None
    value,exponent=match.groups()
    return Fraction(value)*Fraction(10)**int(exponent or 0)

def bad_conversion(text):
    text=text.replace("−","-")
    text=re.sub(r"10([⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]{1,2})(?![⁰¹²³⁴⁵⁶⁷⁸⁹])",lambda m:"10^"+m[1].translate(SUPERSCRIPTS),text)
    for match in ENERGY.finditer(text):
        left,_,lu,right,_,ru=match.groups()
        a,b=magnitude(left),magnitude(right)
        if lu==ru or a is None or b is None:
            continue
        joules,volts=(a,b) if lu=="J" else (b,a)
        converted=volts*Fraction("1.602176634e-19")
        # Conservative 10% margin for printed constants and coarse rounding.
        if abs(joules-converted)>max(abs(joules),abs(converted))/10:
            return True
    return False

