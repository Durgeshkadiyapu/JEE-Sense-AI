from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Iterable


@dataclass(frozen=True)
class GeometryRepair:
    page: int
    source_kind: str
    source_id: str
    raw_geometry: list[float]
    repaired_geometry: list[float]
    repair_reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _finite(v: Any) -> bool:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return False
    return x == x and abs(x) != float("inf")


def bbox_is_sane(
    bbox: Iterable[float], page_width: float, page_height: float,
    margin_ratio: float = 0.25,
) -> bool:
    vals = list(bbox)
    if len(vals) != 4 or not all(_finite(v) for v in vals):
        return False
    x0, y0, x1, y1 = map(float, vals)
    if x1 < x0 or y1 < y0:
        return False
    mx = max(50.0, float(page_width) * margin_ratio)
    my = max(50.0, float(page_height) * margin_ratio)
    if x0 < -mx or x1 > float(page_width) + mx:
        return False
    if y0 < -my or y1 > float(page_height) + my:
        return False
    if (x1 - x0) > float(page_width) * 1.5:
        return False
    if (y1 - y0) > float(page_height) * 1.5:
        return False
    return True


def _clamp_bbox(bbox: Iterable[float], page_width: float, page_height: float) -> list[float]:
    x0, y0, x1, y1 = map(float, bbox)
    x0 = min(max(x0, 0.0), float(page_width))
    y0 = min(max(y0, 0.0), float(page_height))
    x1 = min(max(x1, x0), float(page_width))
    y1 = min(max(y1, y0), float(page_height))
    if x1 == x0:
        x1 = min(float(page_width), x0 + 1.0)
    if y1 == y0:
        y1 = min(float(page_height), y0 + 1.0)
    return [x0, y0, x1, y1]


def repair_bbox(
    raw_bbox: Iterable[float],
    page_width: float,
    page_height: float,
    *,
    before: Iterable[float] | None = None,
    after: Iterable[float] | None = None,
) -> tuple[list[float], str]:
    """Return a non-destructive repaired geometry candidate.

    The caller keeps raw_bbox separately. Neighbour interpolation is preferred;
    otherwise the raw box is clamped. This function never mutates its input.
    """
    if before is not None and after is not None:
        b = list(map(float, before))
        a = list(map(float, after))
        y = (b[3] + a[1]) / 2.0
        repaired = _clamp_bbox([min(b[0], a[0]), y - 1.0, max(b[2], a[2]), y + 1.0], page_width, page_height)
        return repaired, "interpolated_between_nearest_sane_neighbours"
    if before is not None:
        b = list(map(float, before))
        return _clamp_bbox([b[0], b[3], b[2], b[3] + 8.0], page_width, page_height), "placed_after_nearest_sane_neighbour"
    if after is not None:
        a = list(map(float, after))
        return _clamp_bbox([a[0], a[1] - 8.0, a[2], a[1]], page_width, page_height), "placed_before_nearest_sane_neighbour"
    return _clamp_bbox(raw_bbox, page_width, page_height), "clamped_to_page_bounds"


def _iter_raw_text_geometries(page_raw: dict[str, Any]):
    for bi, block in enumerate(page_raw.get("blocks", [])):
        if block.get("type") != 0:
            continue
        if "bbox" in block:
            yield f"block:{bi}", list(block["bbox"]), "text_block"
        for li, line in enumerate(block.get("lines", [])):
            if "bbox" in line:
                yield f"line:{bi}:{li}", list(line["bbox"]), "text_line"
            for si, span in enumerate(line.get("spans", [])):
                if "bbox" in span:
                    yield f"span:{bi}:{li}:{si}", list(span["bbox"]), "text_span"
                for ci, char in enumerate(span.get("chars", [])):
                    if "bbox" in char:
                        yield f"char:{bi}:{li}:{si}:{ci}", list(char["bbox"]), "character"


def analyze_page_geometry(page_raw: dict[str, Any], page_width: float, page_height: float, page_no: int) -> dict[str, Any]:
    """Analyze raw PyMuPDF geometry without changing extraction evidence."""
    records = list(_iter_raw_text_geometries(page_raw))
    sane = [bbox for _, bbox, _ in records if bbox_is_sane(bbox, page_width, page_height)]
    repairs: list[GeometryRepair] = []
    invalid: list[dict[str, Any]] = []

    for idx, (source_id, raw, kind) in enumerate(records):
        if bbox_is_sane(raw, page_width, page_height):
            continue
        before = None
        after = None
        for j in range(idx - 1, -1, -1):
            candidate = records[j][1]
            if bbox_is_sane(candidate, page_width, page_height):
                before = candidate
                break
        for j in range(idx + 1, len(records)):
            candidate = records[j][1]
            if bbox_is_sane(candidate, page_width, page_height):
                after = candidate
                break
        repaired, reason = repair_bbox(raw, page_width, page_height, before=before, after=after)
        rec = GeometryRepair(page_no, kind, source_id, [float(x) for x in raw], repaired, reason)
        repairs.append(rec)
        invalid.append({"source_id": source_id, "source_kind": kind, "raw_geometry": [float(x) for x in raw]})

    return {
        "page": page_no,
        "page_width": float(page_width),
        "page_height": float(page_height),
        "geometry_count": len(records),
        "sane_count": len(records) - len(repairs),
        "invalid_count": len(repairs),
        "invalid": invalid,
        "repairs": [r.to_dict() for r in repairs],
    }
