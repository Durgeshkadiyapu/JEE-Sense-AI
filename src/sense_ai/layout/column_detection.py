from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ColumnSplitCandidate:
    """A possible vertical split between page columns."""

    x: float
    left_count: int
    right_count: int
    gap: float
    coverage: float

    def to_dict(self) -> dict[str, float | int]:
        return {
            "x": self.x,
            "left_count": self.left_count,
            "right_count": self.right_count,
            "gap": self.gap,
            "coverage": self.coverage,
        }


def _validate_intervals(
    intervals: list[tuple[float, float]],
) -> list[tuple[float, float]]:
    """Remove invalid horizontal intervals."""

    return [
        (x0, x1)
        for x0, x1 in intervals
        if x1 > x0
    ]


def _merge_intervals(
    intervals: list[tuple[float, float]],
) -> list[tuple[float, float]]:
    """Merge overlapping one-dimensional intervals."""

    if not intervals:
        return []

    ordered = sorted(intervals)

    merged: list[tuple[float, float]] = [
        ordered[0]
    ]

    for x0, x1 in ordered[1:]:
        previous_x0, previous_x1 = merged[-1]

        if x0 <= previous_x1:
            merged[-1] = (
                previous_x0,
                max(previous_x1, x1),
            )
        else:
            merged.append((x0, x1))

    return merged


def find_split_candidates(
    intervals: list[tuple[float, float]],
    *,
    min_gap: float = 20.0,
    min_side_count: int = 2,
) -> tuple[ColumnSplitCandidate, ...]:
    """Find meaningful horizontal gaps between region groups.

    A candidate is generated from gaps between merged horizontal
    occupancy intervals rather than every possible pair of region
    boundaries.

    This keeps candidate generation bounded and prevents the
    combinatorial explosion of the previous implementation.
    """

    if min_gap < 0:
        raise ValueError("min_gap must be >= 0")

    if min_side_count < 1:
        raise ValueError("min_side_count must be >= 1")

    valid = _validate_intervals(intervals)

    if len(valid) < min_side_count * 2:
        return ()

    merged = _merge_intervals(valid)

    if len(merged) < 2:
        return ()

    candidates: list[ColumnSplitCandidate] = []

    for index in range(len(merged) - 1):
        left_x0, left_x1 = merged[index]
        right_x0, right_x1 = merged[index + 1]

        gap = right_x0 - left_x1

        if gap < min_gap:
            continue

        left_count = sum(
            1
            for x0, x1 in valid
            if x1 <= left_x1
        )

        right_count = sum(
            1
            for x0, x1 in valid
            if x0 >= right_x0
        )

        if left_count < min_side_count:
            continue

        if right_count < min_side_count:
            continue

        coverage = (
            left_count + right_count
        ) / len(valid)

        split = (
            left_x1 + right_x0
        ) / 2.0

        candidates.append(
            ColumnSplitCandidate(
                x=split,
                left_count=left_count,
                right_count=right_count,
                gap=gap,
                coverage=coverage,
            )
        )

    candidates.sort(
        key=lambda candidate: (
            -candidate.coverage,
            -candidate.gap,
            candidate.x,
        )
    )

    return tuple(candidates)