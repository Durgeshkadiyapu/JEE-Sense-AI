"""Conservative contradictions in cited explanations. No general entailment claim."""

import re
from fractions import Fraction

from app import math_checks
from app.api.v1.endpoints import arithmetic


def facts(text):
    """Extract a few high-specificity subject/relation/value triples."""
    text = " ".join(text.lower().split()).replace("−", "-")
    if re.search(r"\b(?:not|never|except|unlike|false|incorrect)\b", text) or "?" in text:
        return {}
    found = {}

    def pair(key, anchor, a, b):
        if re.search(anchor, text):
            left, right = bool(re.search(a, text)), bool(re.search(b, text))
            if left != right:
                found[key] = left

    pair(
        "redox",
        r"\boxidation\b.*\belectrons?\b",
        r"\b(?:loss|lose|loses|losing)\b",
        r"\b(?:gain|gains|gaining)\b",
    )
    pair(
        "barrier",
        r"\bcatalysts?\b.*\bactivation (?:energy|barrier)\b",
        r"\b(?:lower\w*|decreas\w*|reduc\w*)\b",
        r"\b(?:higher|increas\w*|rais\w*)\b",
    )
    pair(
        "ionisation",
        r"\bweak acid\b.*\bioni[sz]",
        r"\b(?:partly|partially|incompletely)\b",
        r"\b(?:fully|completely)\b",
    )
    pair("geometry", r"\b(?:water|h2o)\b", r"\bbent\b", r"\blinear\b")
    pair(
        "dot",
        r"(?=.*\b(?:perpendicular|orthogonal)\b)(?=.*\bdot product\b)",
        r"(?<!non-)(?<!non )\b(?:zero|0)\b",
        r"\bnon[- ]?zero\b",
    )
    pair(
        "ohmic",
        r"(?=.*\bcurrent\b)(?=.*\bvoltage\b)",
        r"\bdirectly proportional\b",
        r"\binversely proportional\b",
    )
    match = re.search(
        r"\bderivative of sin\s*(?:x|\(x\)) (?:is|equals|=)\s*([+-]?)\s*cos\s*(?:x\b|\(x\))\s*[.]?$",
        text,
    )
    if match:
        found["sine"] = match[1] != "-"
    match = re.search(
        r"\b(?:electric )?charge (?:is (?:the |measured in )?|has units of )(coulomb|joule|ampere|volt|newton)s?\b",
        text,
    )
    if match:
        found["charge"] = match[1]
    if re.search(r"\bneutral (?:water|solution)\b", text) and re.search(r"\b25\s*°?\s*c\b", text):
        match = re.search(r"\bph\s*(?:is|=|of)?\s*(\d+(?:\.\d+)?)", text)
        if not match:
            match = re.search(
                r"\bph of (?:a )?neutral (?:water|solution) (?:is|=) (\d+(?:\.\d+)?)", text
            )
        if match:
            found["neutral"] = Fraction(match[1])
    if "kinetic energy" in text and "speed" in text:
        if "square of" in text or "speed squared" in text:
            found["speed"] = 4
        match = re.search(
            r"doubling (?:the )?speed (doubles|quadruples|halves) (?:the )?kinetic energy", text
        )
        if match:
            found["speed"] = {"doubles": 2, "quadruples": 4, "halves": 0.5}[match[1]]
    return found


def contradicts(quote, claim):
    source = facts(quote)
    if not source:
        return False
    for sentence in re.split(r"(?<=[.!?])\s+|[;\n]", claim):
        stated = facts(sentence)
        if any(source[k] != stated[k] for k in source.keys() & stated.keys()):
            return True
    return False


def validate(result, kind=None):
    if result.get("status") != "generated":
        return result
    steps = result["steps"]
    explanations = [s["explanation"] for s in steps]
    original = arithmetic.inspect_steps(explanations)
    check = math_checks.inspect(explanations)
    if original["conflicting_steps"] or check["conflicting_steps"]:
        return {"status": "arithmetic_disagreement"}
    if any(contradicts(s.get("quote", ""), s["explanation"]) for s in steps):
        return {"status": "evidence_disagreement"}
    if kind and result.get("final_answer"):
        if len(result["final_answer"]) > 128:
            return {"status": "invalid_response"}
        pattern = (
            r"\b(?:correct (?:answer|option)|answer|option)\s*(?:is|=|:)?\s*\(?([1-4])\)?"
            if kind == "MCQ"
            else r"\b(?:final answer|answer|result)\s*(?:is|=|:)\s*([-+]?\d+(?:\.\d+)?)"
        )
        match = re.search(pattern + r"\s*[.]?$", explanations[-1].strip(), re.IGNORECASE)
        if match and Fraction(match[1]) != Fraction(result["final_answer"]):
            return {"status": "arithmetic_disagreement"}
    checks = max(original["comparisons"], check["comparisons"])
    if checks:
        result["arithmetic_checks"] = checks
    return result
