from __future__ import annotations

from dataclasses import dataclass

from sense_ai.evidence.models import BBox
from sense_ai.layout.models import SpatialRelation


@dataclass(frozen=True)
class Intersection:
    bbox: BBox
    area: float


def area(bbox: BBox) -> float:
    """Return the area of a bounding box."""
    width = max(0.0, bbox.x1 - bbox.x0)
    height = max(0.0, bbox.y1 - bbox.y0)
    return width * height


def intersection(a: BBox, b: BBox) -> Intersection | None:
    """Return the geometric intersection of two bounding boxes."""
    x0 = max(a.x0, b.x0)
    y0 = max(a.y0, b.y0)
    x1 = min(a.x1, b.x1)
    y1 = min(a.y1, b.y1)

    if x1 <= x0 or y1 <= y0:
        return None

    bbox = BBox(x0, y0, x1, y1)

    return Intersection(
        bbox=bbox,
        area=area(bbox),
    )


def overlap_ratio(a: BBox, b: BBox) -> float:
    """Intersection area divided by the smaller region's area."""
    common = intersection(a, b)

    if common is None:
        return 0.0

    smaller_area = min(area(a), area(b))

    if smaller_area == 0.0:
        return 0.0

    return common.area / smaller_area


def contains(outer: BBox, inner: BBox) -> bool:
    """Return True when outer completely contains inner."""
    return (
        outer.x0 <= inner.x0
        and outer.y0 <= inner.y0
        and outer.x1 >= inner.x1
        and outer.y1 >= inner.y1
    )


def touches(a: BBox, b: BBox) -> bool:
    """Return True when boundaries touch without positive-area overlap."""
    horizontal_touch = (
        (a.x1 == b.x0 or b.x1 == a.x0)
        and max(a.y0, b.y0) <= min(a.y1, b.y1)
    )

    vertical_touch = (
        (a.y1 == b.y0 or b.y1 == a.y0)
        and max(a.x0, b.x0) <= min(a.x1, b.x1)
    )

    return horizontal_touch or vertical_touch


def relation(a: BBox, b: BBox) -> SpatialRelation | None:
    """Determine a deterministic geometric relation between two boxes.

    This function reports geometry only. It does not infer semantic
    ownership or reading order.
    """

    if contains(a, b) and a != b:
        return SpatialRelation.CONTAINS

    if contains(b, a) and a != b:
        return SpatialRelation.INSIDE

    if intersection(a, b) is not None:
        return SpatialRelation.OVERLAPS

    if touches(a, b):
        return SpatialRelation.TOUCHES

    if a.y1 <= b.y0:
        return SpatialRelation.ABOVE

    if a.y0 >= b.y1:
        return SpatialRelation.BELOW

    if a.x1 <= b.x0:
        return SpatialRelation.LEFT_OF

    if a.x0 >= b.x1:
        return SpatialRelation.RIGHT_OF

    return None