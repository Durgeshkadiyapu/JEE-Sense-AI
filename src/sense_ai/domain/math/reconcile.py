from __future__ import annotations

from dataclasses import dataclass, field
import re
from difflib import SequenceMatcher
from typing import Any, Iterable

from .providers.base import FormulaObservation


_LATEX_COMMAND_MAP = {
    r"\\times": "×", r"\\cdot": "·", r"\\pm": "±", r"\\mp": "∓",
    r"\\le": "≤", r"\\leq": "≤", r"\\ge": "≥", r"\\geq": "≥",
    r"\\neq": "≠", r"\\approx": "≈", r"\\infty": "∞", r"\\sqrt": "√",
    r"\\pi": "π", r"\\alpha": "α", r"\\beta": "β", r"\\gamma": "γ",
    r"\\delta": "δ", r"\\theta": "θ", r"\\lambda": "λ", r"\\mu": "μ",
    r"\\rho": "ρ", r"\\sigma": "σ", r"\\omega": "ω",
}


@dataclass(frozen=True)
class FormulaCandidate:
    provider: str
    model: str
    latex: str
    confidence: float | None
    source_image: str
    status: str
    evidence_score: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_observation(cls, obs: FormulaObservation, evidence_score: float = 0.0) -> "FormulaCandidate | None":
        if obs.status != "OK" or not obs.latex:
            return None
        return cls(
            provider=obs.provider,
            model=obs.model,
            latex=obs.latex,
            confidence=obs.confidence,
            source_image=obs.source_image,
            status=obs.status,
            evidence_score=evidence_score,
            metadata=dict(obs.metadata),
        )


def _strip_latex(s: str) -> str:
    s = s or ""
    for k, v in _LATEX_COMMAND_MAP.items():
        s = s.replace(k, v)
    s = re.sub(r"\\(?:left|right|mathrm|mathbf|mathit|operatorname)\b", "", s)
    s = re.sub(r"\\[,;!: ]", "", s)
    s = s.replace("{", "").replace("}", "")
    s = s.replace("^", "").replace("_", "")
    s = s.replace("−", "-").replace("–", "-")
    s = re.sub(r"\\([()\[\]|.,:+\-=/])", r"\1", s)
    return "".join(ch for ch in s if not ch.isspace())


_SUPERSCRIPT_MAP = str.maketrans({"⁰":"^0", "¹":"^1", "²":"^2", "³":"^3", "⁴":"^4", "⁵":"^5", "⁶":"^6", "⁷":"^7", "⁸":"^8", "⁹":"^9", "⁻":"^-"})
_SUBSCRIPT_MAP = str.maketrans({"₀":"_0", "₁":"_1", "₂":"_2", "₃":"_3", "₄":"_4", "₅":"_5", "₆":"_6", "₇":"_7", "₈":"_8", "₉":"_9"})


def _structural_signature(s: str) -> str:
    """Normalize equivalent LaTeX/PDF math spellings without erasing structure."""
    s = (s or "").translate(_SUPERSCRIPT_MAP).translate(_SUBSCRIPT_MAP)
    for k, v in _LATEX_COMMAND_MAP.items():
        s = s.replace(k, v)
    s = re.sub(r"\\(?:left|right)\b", "", s)
    s = re.sub(r"\\(?:mathrm|mathbf|mathit|operatorname)\b", "", s)
    # Preserve the distinction between superscript/subscript and the base token.
    s = re.sub(r"\^\s*\{([^{}]*)\}", r"^(\1)", s)
    s = re.sub(r"_\s*\{([^{}]*)\}", r"_(\1)", s)
    # Convert simple LaTeX fractions and ordinary slash fractions to one form.
    s = re.sub(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"DIV(\1,\2)", s)
    s = re.sub(r"(?<![A-Za-z])\(?\s*([^(),\s]+)\s*/\s*([^(),\s]+)\s*\)?", r"DIV(\1,\2)", s)
    s = s.replace("{", "(").replace("}", ")")
    s = s.replace("−", "-").replace("–", "-")
    s = re.sub(r"\\([()\[\]|.,:+\-=/])", r"\1", s)
    return re.sub(r"\s+", "", s)


def _native_structural_signatures(math_evidence: Iterable[dict[str, Any]]) -> tuple[str, ...]:
    signatures: list[str] = []
    for region in math_evidence:
        hint = region.get("normalized_hint") or region.get("text")
        if hint:
            sig = _structural_signature(str(hint))
            if sig:
                signatures.append(sig)
    return tuple(signatures)


def native_signature(math_evidence: Iterable[dict[str, Any]]) -> str:
    chars: list[str] = []
    for region in math_evidence:
        for atom in region.get("atoms", []):
            ch = str(atom.get("char", ""))
            if ch.strip() and atom.get("role") != "delimiter":
                chars.append(ch)
    return _strip_latex("".join(chars))


def lexical_support(native: str, latex: str) -> float:
    a = _strip_latex(native)
    b = _strip_latex(latex)
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


_STRUCT_MARKERS = ("^", "_", "\\frac", "\\sqrt", "\\sum", "\\int", "\\lim", "\\binom", "\\begin")


def _has_structure(latex: str) -> bool:
    return any(m in (latex or "") for m in _STRUCT_MARKERS)


def _syntax_score(latex: str) -> float:
    if not latex or latex.count("{") != latex.count("}"):
        return 0.0
    if latex.count("(") != latex.count(")"):
        return 0.0
    if latex.count("[") != latex.count("]"):
        return 0.0
    # A formula recognizer should not emit control-word soup or a bare error token.
    if latex.strip().lower() in {"error", "none", "null"}:
        return 0.0
    return 1.0


@dataclass(frozen=True)
class ReconciliationResult:
    status: str
    canonical: FormulaCandidate | None
    candidates: tuple[FormulaCandidate, ...]
    reason: str
    native_signature: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "canonical": self.canonical.__dict__ if self.canonical else None,
            "candidates": [c.__dict__ for c in self.candidates],
            "reason": self.reason,
            "native_signature": self.native_signature,
        }


def reconcile(
    observations: Iterable[FormulaObservation],
    math_evidence: Iterable[dict[str, Any]],
) -> ReconciliationResult:
    native = native_signature(math_evidence)
    candidates: list[FormulaCandidate] = []
    for obs in observations:
        support = lexical_support(native, obs.latex or "")
        c = FormulaCandidate.from_observation(obs, support)
        if c is not None:
            candidates.append(c)

    if not candidates:
        return ReconciliationResult("NO_CANDIDATE", None, (), "No successful provider observation", native)

    scored: list[tuple[float, FormulaCandidate]] = []
    for c in candidates:
        confidence = c.confidence if c.confidence is not None else 0.5
        syntax = _syntax_score(c.latex)
        score = 0.45 * confidence + 0.30 * c.evidence_score + 0.25 * syntax
        scored.append((score, c))
    scored.sort(key=lambda x: x[0], reverse=True)

    # Agreement is stronger than a single high-confidence model. A canonical
    # candidate requires at least two independent providers and structural
    # agreement. Do not erase ^ vs _ or fraction structure during grouping.
    groups: dict[str, list[FormulaCandidate]] = {}
    for c in candidates:
        groups.setdefault(_structural_signature(c.latex), []).append(c)

    native_structures = _native_structural_signatures(math_evidence)
    if len(groups) == 1:
        winner = scored[0][1]
        provider_count = len({c.provider for c in candidates})
        winner_structure = _structural_signature(winner.latex)
        if native_structures:
            native_match = any(sig == winner_structure for sig in native_structures)
        elif _has_structure(winner.latex):
            # No native structure hint: superscript/subscript/fraction structure cannot be cross-checked.
            # Two providers agreeing is not evidence of correctness (both may share a mistake), so do not
            # promote structure-bearing LaTeX to a canonical candidate on lexical overlap alone.
            return ReconciliationResult("REVIEW", None, tuple(candidates), "No native structure hint: sup/sub/fraction structure cannot be verified", native)
        else:
            native_match = winner.evidence_score >= 0.60
        if provider_count >= 2 and native_match and _syntax_score(winner.latex) == 1.0:
            return ReconciliationResult("CANONICAL_CANDIDATE", winner, tuple(candidates), "Independent providers agree with native structure", native)
        if provider_count < 2:
            return ReconciliationResult("REVIEW_SINGLE_PROVIDER", None, tuple(candidates), "A single provider cannot establish canonical math", native)
        return ReconciliationResult("REVIEW", None, tuple(candidates), "Provider agreement lacks sufficient native-structure support", native)

    winner_score, winner = scored[0]
    if winner_score >= 0.88 and winner.evidence_score >= 0.90 and _syntax_score(winner.latex) == 1.0:
        return ReconciliationResult("REVIEW_SINGLE_STRONG", winner, tuple(candidates), "Providers disagree; strongest candidate retained as non-verified recommendation", native)
    return ReconciliationResult("REVIEW_DISAGREEMENT", None, tuple(candidates), "Providers disagree", native)
