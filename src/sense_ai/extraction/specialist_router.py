from __future__ import annotations
import re
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class SpecialistDecision:
    specialist: str
    confidence: float
    reasons: tuple[str, ...]
    canonical_mutation_allowed: bool = False

_MATH_2D = re.compile(r"(?:√|sqrt|\\frac|/|\^|_|\bmatrix\b|\bdet\b|∫|Σ|∑|≤|≥)")
_RADICAL = re.compile(r"√|sqrt")
_FRACTION = re.compile(r"\\frac|\d+\s*/\s*\d+|\b\d+\s+\d+\b")


def _text(q: dict) -> str:
    return " ".join([str(q.get("question", "")), *[str(x) for x in q.get("options", [])]])


def route(rev26: dict, v18: dict | None = None, final: dict | None = None) -> SpecialistDecision:
    text = _text(rev26)
    reasons = []
    risk = 0.0
    if _MATH_2D.search(text):
        risk += 0.25; reasons.append("math_structure_signal")
    if _RADICAL.search(text):
        risk += 0.20; reasons.append("radical_signal")
    if _FRACTION.search(text):
        risk += 0.20; reasons.append("fraction_signal")
    opts = rev26.get("options", [])
    if any(not str(x).strip() for x in opts):
        risk += 0.20; reasons.append("empty_option_signal")
    if v18 is not None:
        if v18.get("question", "") != rev26.get("question", ""):
            risk += 0.10; reasons.append("specialist_disagreement")
        vo = v18.get("options", [])
        if vo != opts:
            risk += 0.10; reasons.append("option_disagreement")
    if risk >= 0.45 and v18 is not None:
        return SpecialistDecision("v18_geometry_specialist", min(risk, .95), tuple(reasons))
    if risk >= 0.25:
        return SpecialistDecision("rev26_math_native", min(.90, .55 + risk), tuple(reasons))
    return SpecialistDecision("rev26_native", .85, tuple(reasons or ["low_specialist_risk"]))
