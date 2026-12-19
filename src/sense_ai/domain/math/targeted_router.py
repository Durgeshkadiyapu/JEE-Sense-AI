from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable


@dataclass(frozen=True)
class FormulaRoute:
    page: int
    bbox: tuple[float, float, float, float]
    score: float
    reasons: tuple[str, ...]
    evidence_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "page": self.page,
            "bbox": list(self.bbox),
            "score": self.score,
            "reasons": list(self.reasons),
            "evidence_ids": list(self.evidence_ids),
        }


def _route_score(region: dict[str, Any]) -> tuple[float, list[str]]:
    reasons: list[str] = []
    score = float(region.get("score", 0.0) or 0.0)
    source = str(region.get("source", ""))
    text = str(region.get("text", ""))
    normalized = str(region.get("normalized_hint", "") or "")

    if "pdf_radical_vinculum" in source:
        score += 0.45
        reasons.append("radical_vinculum")
    if "pdf_fraction_bar" in source:
        score += 0.40
        reasons.append("explicit_fraction_bar")
    for relation in region.get("relations", []) or []:
        typ = relation.get("type")
        if typ == "vertical_stack":
            score += 0.30
            reasons.append("vertical_stack")
        elif typ in {"superscript", "subscript"}:
            score += 0.18
            reasons.append(typ)
        elif typ == "radical_vinculum":
            score += 0.40
            reasons.append("radical_vinculum_relation")
    if normalized.startswith("sqrt(") and "/" in normalized:
        score += 0.20
        reasons.append("radical_fraction_ambiguity")
    if "/" in text and any(ch.isdigit() for ch in text):
        score += 0.12
        reasons.append("linear_fraction_like_text")
    if len(text) >= 10 and any(ch in text for ch in "=√∫∑∏±≤≥"):
        score += 0.08
        reasons.append("complex_math")
    return min(1.0, score), reasons


def build_targeted_routes(formula_regions: Iterable[dict[str, Any]], *, threshold: float = 0.72) -> tuple[FormulaRoute, ...]:
    routes: list[FormulaRoute] = []
    for idx, region in enumerate(formula_regions):
        score, reasons = _route_score(region)
        priority = {"radical_vinculum", "radical_vinculum_relation", "explicit_fraction_bar", "vertical_stack", "superscript", "subscript", "radical_fraction_ambiguity", "linear_fraction_like_text"}
        if score < threshold or not (set(reasons) & priority):
            continue
        bbox = tuple(float(v) for v in region.get("bbox", []))
        if len(bbox) != 4 or bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
            continue
        evidence_ids = tuple(str(x) for x in region.get("evidence_ids", []) or [])
        if not evidence_ids:
            evidence_ids = (f"formula-region:{idx}",)
        routes.append(FormulaRoute(int(region.get("page", 0)), bbox, score, tuple(dict.fromkeys(reasons)), evidence_ids))
    # Stable de-duplication: overlapping detector hypotheses should not create
    # repeated provider calls. Preserve the highest score/reason union.
    dedup: dict[tuple[int, tuple[float, float, float, float]], FormulaRoute] = {}
    for route in routes:
        key = (route.page, tuple(round(x, 2) for x in route.bbox))
        old = dedup.get(key)
        if old is None or route.score > old.score:
            dedup[key] = route
    return tuple(sorted(dedup.values(), key=lambda r: (r.page, r.bbox[1], r.bbox[0])))
