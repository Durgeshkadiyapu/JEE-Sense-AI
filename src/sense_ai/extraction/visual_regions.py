from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import re


_VISUAL_CUE_RE = re.compile(
    r"\b(figure|fig\.?|diagram|graph|circuit|shown|shown below|given below|as shown|following figure|scheme|structure)\b",
    re.I,
)


def _bbox(items: list[dict[str, Any]]) -> list[float]:
    return [
        min(float(x["bbox"][0]) for x in items),
        min(float(x["bbox"][1]) for x in items),
        max(float(x["bbox"][2]) for x in items),
        max(float(x["bbox"][3]) for x in items),
    ]


def _gap(a: list[float], b: list[float]) -> tuple[float, float]:
    gx = max(0.0, max(a[0], b[0]) - min(a[2], b[2]))
    gy = max(0.0, max(a[1], b[1]) - min(a[3], b[3]))
    return gx, gy


def _union(a: list[float], b: list[float]) -> list[float]:
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]


def _area(b: list[float]) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _iou(a: list[float], b: list[float]) -> float:
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    den = _area(a) + _area(b) - inter
    return inter / den if den else 0.0


def detect_type3_visual_regions(page: Any) -> list[dict[str, Any]]:
    """Detect rendered-only Type3 visual blocks that disappear from text lines."""
    raw = page.get_text("rawdict")
    seeds: list[dict[str, Any]] = []
    for block in raw.get("blocks", []):
        if block.get("type") != 0:
            continue
        t3_chars: list[dict[str, Any]] = []
        all_chars: list[dict[str, Any]] = []
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                chars = span.get("chars", [])
                all_chars.extend(chars)
                if "T3" in str(span.get("font", "")).upper():
                    t3_chars.extend(chars)
        if len(t3_chars) < 8:
            continue
        if all_chars and len(t3_chars) / len(all_chars) < 0.65:
            continue
        valid = [c for c in t3_chars if c.get("bbox") and len(c["bbox"]) == 4]
        if not valid:
            continue
        b = [
            min(float(c["bbox"][0]) for c in valid),
            min(float(c["bbox"][1]) for c in valid),
            max(float(c["bbox"][2]) for c in valid),
            max(float(c["bbox"][3]) for c in valid),
        ]
        if _area(b) < 1800.0 or (b[2] - b[0]) < 55.0 or (b[3] - b[1]) < 18.0:
            continue
        seeds.append({"bbox": b, "char_count": len(valid)})

    # Merge adjacent blocks belonging to one diagram.
    clusters: list[dict[str, Any]] = []
    for seed in sorted(seeds, key=lambda s: (s["bbox"][1], s["bbox"][0])):
        placed = False
        for c in clusters:
            gx, gy = _gap(c["bbox"], seed["bbox"])
            if gy <= 16.0 and gx <= 30.0:
                c["bbox"] = _union(c["bbox"], seed["bbox"])
                c["char_count"] += seed["char_count"]
                c["span_count"] += 1
                placed = True
                break
        if not placed:
            clusters.append({"bbox": seed["bbox"], "char_count": seed["char_count"], "span_count": 1})

    clusters = [c for c in clusters if (c["span_count"] >= 2 and (c["bbox"][3]-c["bbox"][1]) >= 40.0) or (c["char_count"] >= 40 and (c["bbox"][3]-c["bbox"][1]) >= 30.0)]
    return [
        {
            "kind": "type3_visual_candidate",
            "bbox": c["bbox"],
            "char_count": c["char_count"],
            "span_count": c["span_count"],
            "source": "native_pdf_type3_geometry",
            "semantic_status": "UNINTERPRETED",
        }
        for c in clusters
    ]


def should_keep_region(region: dict[str, Any], question_text: str, option_bboxes: list[list[float]] | None = None, allow_option_visual: bool = False) -> bool:
    cue = bool(_VISUAL_CUE_RE.search(question_text))
    if cue:
        return True
    if allow_option_visual and option_bboxes:
        return any(_iou(region["bbox"], b) >= 0.08 for b in option_bboxes)
    return False
