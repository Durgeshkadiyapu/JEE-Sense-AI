from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence
import hashlib
import json
import re
import unicodedata

import fitz


MATH_SYMBOLS = set("=+-−–—×÷·⋅√∛∜∞≤≥≠≈∼∝∑∏∫∮∂∇∈∉⊂⊃⊆⊇∪∩∧∨¬→↔⇌±∓%°′″")
GREEK = set("πθφαβγδλμρσΩω")
FUNCTIONS = {"sin", "cos", "tan", "sec", "cosec", "csc", "cot", "asin", "acos", "atan", "log", "ln", "exp", "lim", "max", "min", "det", "tr"}
UNITS = {"m", "s", "kg", "g", "N", "J", "W", "Pa", "C", "V", "A", "K", "Hz", "mol", "eV", "MeV", "GeV", "cm", "mm", "nm", "km"}


@dataclass(frozen=True)
class FormulaRegion:
    page: int
    bbox: tuple[float, float, float, float]
    source: str
    evidence_ids: tuple[str, ...]
    text: str
    score: float
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {"page": self.page, "bbox": list(self.bbox), "source": self.source,
                "evidence_ids": list(self.evidence_ids), "text": self.text,
                "score": self.score, "reasons": list(self.reasons)}


@dataclass(frozen=True)
class CropValidation:
    valid: bool
    bbox: tuple[float, float, float, float]
    padded_bbox: tuple[float, float, float, float]
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {"valid": self.valid, "bbox": list(self.bbox),
                "padded_bbox": list(self.padded_bbox), "reasons": list(self.reasons)}


def _area(b: Sequence[float]) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _intersection(a: Sequence[float], b: Sequence[float]) -> float:
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def _iou(a: Sequence[float], b: Sequence[float]) -> float:
    inter = _intersection(a, b)
    union = _area(a) + _area(b) - inter
    return inter / union if union else 0.0


def _is_math_symbol(ch: str) -> bool:
    if not ch:
        return False
    if len(ch) != 1:
        return any(_is_math_symbol(c) for c in ch)
    cp = ord(ch)
    return ch in MATH_SYMBOLS or ch in GREEK or 0x1D400 <= cp <= 0x1D7FF or unicodedata.category(ch) in {"Sm", "Sk"}


def _token_mathish(token: str) -> bool:
    t = token.strip(".,;:!?\"'")
    if not t:
        return False
    if re.fullmatch(r"Q\d+", t, flags=re.I):
        return False
    if re.fullmatch(r"\(\d\)", t):
        return False
    letters = re.findall(r"[A-Za-z]", t)
    strong = any(_is_math_symbol(c) for c in t if c not in "-–—") or any(c in GREEK for c in t) or any(0x1D400 <= ord(c) <= 0x1D7FF for c in t)
    if "-" in t or "–" in t or "—" in t:
        if len(letters) > 2 and t not in UNITS and not any(t.lower().startswith(fn) for fn in FUNCTIONS):
            return False
    if strong:
        if len(letters) >= 5 and not any(t.lower().startswith(fn) for fn in FUNCTIONS) and t not in UNITS:
            return False
        return True
    if any(c.isdigit() for c in t):
        if len(letters) >= 5 and t not in UNITS and not any(t.lower().startswith(fn) for fn in FUNCTIONS):
            return False
        return True
    if t in FUNCTIONS or t in UNITS:
        return True
    if len(t) == 1 and (t.isalpha() or t in GREEK):
        return True
    return False


def _tokenize_chars(chars: Sequence[Any]) -> list[tuple[int, int, str, tuple[float, float, float, float]]]:
    tokens: list[tuple[int, int, str, tuple[float, float, float, float]]] = []
    start = None
    buf: list[str] = []
    x0 = y0 = x1 = y1 = 0.0
    for i, c in enumerate(chars):
        if not c.char.strip():
            if start is not None:
                tokens.append((start, i - 1, "".join(buf), (x0, y0, x1, y1)))
                start = None; buf = []
            continue
        if start is None:
            start = i; x0, y0, x1, y1 = c.x0, c.y0, c.x1, c.y1
        else:
            x0, y0, x1, y1 = min(x0, c.x0), min(y0, c.y0), max(x1, c.x1), max(y1, c.y1)
        buf.append(c.char)
    if start is not None:
        tokens.append((start, len(chars) - 1, "".join(buf), (x0, y0, x1, y1)))
    return tokens


def _relation_seed_indices(line: Any) -> set[int]:
    chars = line.characters
    if not chars:
        return set()
    heights = [c.y1 - c.y0 for c in chars if c.char.strip() and c.y1 > c.y0]
    if not heights:
        return set()
    base_h = sorted(heights)[len(heights) // 2]
    centers = [(c.y0 + c.y1) / 2 for c in chars if c.char.strip()]
    base_y = sorted(centers)[len(centers) // 2]
    return {i for i, c in enumerate(chars) if c.char.strip() and (c.y1 - c.y0) < base_h * .9 and abs(((c.y0+c.y1)/2)-base_y) > base_h*.08}


def detect_line_formula_regions(line: Any, page: int, line_index: int) -> list[FormulaRegion]:
    chars = line.characters
    if not chars:
        return []
    tokens = _tokenize_chars(chars)
    if not tokens:
        return []
    seeds: set[int] = set()
    for ti, (a, b, text, bbox) in enumerate(tokens):
        cleaned = text.strip(".,;:!?\"'")
        # Question anchors such as `Q54.` can be glued to the first token
        # (`Q54.FeO4`) in native PDF text. They are structural prose, not a
        # formula seed. Never let the anchor itself create a formula crop;
        # otherwise the crop validator correctly rejects it as contaminated.
        if re.match(r"^Q\s*\d{1,3}\.", cleaned, flags=re.I):
            continue
        strong = any(_is_math_symbol(c) for c in cleaned if c not in "-–—") or any(c in GREEK for c in cleaned) or any(0x1D400 <= ord(c) <= 0x1D7FF for c in cleaned)
        numeric = any(c.isdigit() for c in cleaned)
        if strong or (numeric and any(c in "=×÷√±%" for c in cleaned)) or cleaned in FUNCTIONS:
            if not re.fullmatch(r"\(\d\)", cleaned) and not re.fullmatch(r"Q\d+", cleaned, flags=re.I):
                seeds.add(ti)
    for ci in _relation_seed_indices(line):
        for ti, (a, b, *_rest) in enumerate(tokens):
            if a <= ci <= b:
                seeds.add(ti)
    # Geometry-based seed discovery can also select the first token of a
    # question anchor (for example `Q54.FeO4`). Apply the same structural
    # exclusion after relation seeding so the anchor cannot become a formula
    # crop through a secondary path.
    seeds = {
        ti for ti in seeds
        if not re.match(r"^Q\s*\d{1,3}\.", tokens[ti][2].strip(".,;:!?\"'"), flags=re.I)
    }
    if not seeds:
        return []

    candidates: list[tuple[int, int]] = []
    for seed in sorted(seeds):
        left = seed; right = seed
        # Grow through mathish tokens; permit punctuation/bracket tokens, but
        # stop at ordinary prose words. This avoids cropping an entire sentence
        # merely because it contains '=' or '-'.
        while left > 0:
            t = tokens[left - 1][2]
            if _token_mathish(t) or t in {"(", ")", "[", "]", "{", "}", ",", ";"}:
                left -= 1
            else:
                break
        while right + 1 < len(tokens):
            t = tokens[right + 1][2]
            if _token_mathish(t) or t in {"(", ")", "[", "]", "{", "}", ",", ";"}:
                right += 1
            else:
                break
        candidates.append((left, right))

    merged: list[tuple[int, int]] = []
    for a, b in candidates:
        if merged and a <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))

    out: list[FormulaRegion] = []
    for left, right in merged:
        selected = tokens[left:right + 1]
        while selected and re.fullmatch(r"\(\d\)", selected[0][2].strip(".,;:!?")):
            selected = selected[1:]
        if not selected:
            continue
        text = " ".join(t[2] for t in selected)
        bbox = (min(t[3][0] for t in selected), min(t[3][1] for t in selected),
                max(t[3][2] for t in selected), max(t[3][3] for t in selected))
        if len(text.strip()) < 2:
            continue
        symbol_count = sum(1 for c in text if _is_math_symbol(c))
        digit_count = sum(c.isdigit() for c in text)
        math_density = (symbol_count + min(digit_count, 4) * .25) / max(1, len(text.replace(" ", "")))
        relation_seed = any(_token_mathish(t[2]) for t in selected)
        score = min(1.0, .30 + .45 * min(1.0, symbol_count / 2) + .15 * min(1.0, digit_count / 2) + (.20 if relation_seed else 0.0))
        reasons = ["local_token_window"]
        if symbol_count: reasons.append("math_symbol")
        if digit_count: reasons.append("numeric_operand")
        if _relation_seed_indices(line): reasons.append("vertical_geometry")
        if math_density < .08 and symbol_count == 0:
            continue
        eid = hashlib.sha256(f"{page}:{line_index}:{left}:{right}:{bbox}".encode()).hexdigest()[:16]
        out.append(FormulaRegion(page, bbox, "native_character_geometry_local_window", (eid,), text, score, tuple(reasons)))
    return out


def detect_native_formula_regions(math_evidence: Iterable[dict[str, Any]], page: int) -> list[FormulaRegion]:
    """Compatibility detector for serialized evidence.

    The primary production path now uses `detect_line_formula_regions` before
    math evidence is flattened. This fallback remains conservative and only
    accepts already-local evidence regions.
    """
    regions: list[FormulaRegion] = []
    for idx, item in enumerate(math_evidence):
        text = str(item.get("text", ""))
        atoms = item.get("atoms", [])
        symbols = sum(1 for a in atoms if _is_math_symbol(str(a.get("char", ""))))
        relations = item.get("relations", [])
        if symbols == 0 and not relations:
            continue
        bbox = tuple(float(x) for x in item["bbox"])
        score = min(1.0, .35 + .25 * min(symbols, 2) + .20 * min(len(relations), 2))
        reasons = ["math_evidence"]
        if symbols:
            reasons.append("math_symbol")
        if any(r.get("type") == "superscript" for r in relations):
            reasons.append("superscript_geometry")
        if any(r.get("type") == "subscript" for r in relations):
            reasons.append("subscript_geometry")
        if any(r.get("type") == "vertical_stack" for r in relations):
            reasons.append("vertical_stack_geometry")
        eid = hashlib.sha256(f"{page}:{idx}:{bbox}:{text}".encode()).hexdigest()[:16]
        regions.append(FormulaRegion(page, bbox, "native_character_geometry_evidence", (eid,), text, score, tuple(reasons)))
    return _merge_regions(regions)


def _merge_regions(regions: list[FormulaRegion]) -> list[FormulaRegion]:
    out: list[FormulaRegion] = []
    for r in sorted(regions, key=lambda x: (x.page, x.bbox[1], x.bbox[0])):
        merged = False
        for i, prev in enumerate(out):
            if prev.page == r.page and (_iou(prev.bbox, r.bbox) >= .35 or (_intersection(prev.bbox, r.bbox) > 0 and abs(prev.bbox[1]-r.bbox[1]) <= 2)):
                bbox = (min(prev.bbox[0], r.bbox[0]), min(prev.bbox[1], r.bbox[1]), max(prev.bbox[2], r.bbox[2]), max(prev.bbox[3], r.bbox[3]))
                out[i] = FormulaRegion(prev.page, bbox, prev.source, prev.evidence_ids+r.evidence_ids, (prev.text+" "+r.text).strip(), max(prev.score,r.score), tuple(dict.fromkeys(prev.reasons+r.reasons)))
                merged = True; break
        if not merged:
            out.append(r)
    return out


def validate_crop(page: fitz.Page, bbox: Iterable[float], *, pad_x: float = 3.0, pad_y: float = 3.0) -> CropValidation:
    raw = tuple(float(x) for x in bbox)
    if len(raw) != 4 or raw[2] <= raw[0] or raw[3] <= raw[1]:
        return CropValidation(False, raw, raw, ("invalid_bbox",))
    clipped = fitz.Rect(*raw) & page.rect
    if clipped.is_empty:
        return CropValidation(False, raw, raw, ("outside_page",))
    padded = fitz.Rect(raw[0]-pad_x, raw[1]-pad_y, raw[2]+pad_x, raw[3]+pad_y) & page.rect
    w, h = padded.width, padded.height
    reasons: list[str] = []
    if w < 4 or h < 4: reasons.append("too_small")
    if w > page.rect.width*.95 or h > page.rect.height*.50: reasons.append("oversized_crop")
    if w/h > 25: reasons.append("too_wide")
    if h/w > 12: reasons.append("too_tall")
    clip_text = page.get_text("text", clip=padded) or ""
    if re.search(r"\bQ\s*\d{1,3}\s*\.", clip_text, re.I):
        reasons.append("question_anchor_in_crop")
    if len(re.findall(r"\([1-4]\)", clip_text)) >= 2:
        reasons.append("multiple_option_markers_in_crop")
    if re.search(r"MathonGo|Question Paper|JEE Main Previous Year Paper", clip_text, re.I):
        reasons.append("document_chrome_in_crop")
    if not reasons: reasons.append("geometry_valid")
    invalid = {"too_small", "oversized_crop", "too_wide", "too_tall", "question_anchor_in_crop", "multiple_option_markers_in_crop", "document_chrome_in_crop"}
    return CropValidation(not any(r in invalid for r in reasons), raw, (padded.x0,padded.y0,padded.x1,padded.y1), tuple(reasons))


def render_formula_crop(pdf_path: Path, page_no: int, bbox: Iterable[float], out: Path, *, scale: float = 4.0, pad_x: float = 3.0, pad_y: float = 3.0) -> CropValidation:
    with fitz.open(pdf_path) as doc:
        page = doc[page_no-1]
        validation = validate_crop(page, bbox, pad_x=pad_x, pad_y=pad_y)
        if not validation.valid: return validation
        pix = page.get_pixmap(matrix=fitz.Matrix(scale,scale), clip=fitz.Rect(*validation.padded_bbox), alpha=False)
        out.parent.mkdir(parents=True, exist_ok=True); pix.save(str(out))
        return validation
