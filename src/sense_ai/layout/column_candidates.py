from __future__ import annotations

from sense_ai.layout.column_detection import (
    ColumnSplitCandidate,
    find_split_candidates,
)
from sense_ai.layout.models import LayoutRegion, RegionType


_STRUCTURAL_TYPES = {
    RegionType.TEXT_BLOCK,
    RegionType.IMAGE,
    RegionType.DRAWING,
}


def structural_intervals(
    regions: tuple[LayoutRegion, ...],
) -> list[tuple[float, float]]:
    """Extract horizontal intervals from structural regions.

    Page, line, and span regions are excluded.

    The returned intervals contain only geometric information.
    No semantic ownership or reading order is inferred.
    """

    intervals: list[tuple[float, float]] = []

    for region in regions:
        if region.region_type not in _STRUCTURAL_TYPES:
            continue

        x0 = region.bbox.x0
        x1 = region.bbox.x1

        if x1 <= x0:
            continue

        intervals.append((x0, x1))

    return intervals


def find_layout_column_candidates(
    regions: tuple[LayoutRegion, ...],
    *,
    min_gap: float = 20.0,
    min_side_count: int = 2,
) -> tuple[ColumnSplitCandidate, ...]:
    """Find geometric column split candidates from layout regions."""

    intervals = structural_intervals(regions)

    return find_split_candidates(
        intervals,
        min_gap=min_gap,
        min_side_count=min_side_count,
    )