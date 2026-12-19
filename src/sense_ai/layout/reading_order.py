from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from sense_ai.layout.models import LayoutRegion


class ReadingOrderStrategy(str, Enum):
    """Deterministic ordering hypotheses for layout regions."""

    EVIDENCE_ORDER = "evidence_order"
    TOP_TO_BOTTOM = "top_to_bottom"
    COLUMN_MAJOR = "column_major"


@dataclass(frozen=True)
class ReadingOrderHypothesis:
    """One possible ordering of layout regions.

    A reading-order hypothesis is an inference, not ground truth.
    """

    strategy: ReadingOrderStrategy
    region_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "strategy": self.strategy.value,
            "region_ids": list(self.region_ids),
        }


def _top_to_bottom_key(
    region: LayoutRegion,
) -> tuple[float, float, str]:
    """Sort primarily by vertical position, then horizontal position."""

    return (
        region.bbox.y0,
        region.bbox.x0,
        region.region_id,
    )


def _column_major_key(
    region: LayoutRegion,
) -> tuple[float, float, str]:
    """Sort primarily by horizontal position, then vertical position."""

    return (
        region.bbox.x0,
        region.bbox.y0,
        region.region_id,
    )


def _evidence_order_key(
    region: LayoutRegion,
) -> tuple[int, int, str]:
    """Order regions according to their evidence collection order.

    IMPORTANT:
    This is NOT semantic or visual reading order.

    The evidence engine currently stores text blocks, images, and
    drawings as separate collections. Therefore there is no single
    cross-type source sequence available at this stage.

    We use an explicit deterministic collection precedence only:

        text_block -> image -> drawing

    Within each collection, ``source_order`` is used.
    """

    collection_order = {
        "text_block": 0,
        "image": 1,
        "drawing": 2,
    }

    return (
        collection_order.get(
            region.region_type.value,
            99,
        ),
        (
            region.source_order
            if region.source_order is not None
            else 2**31
        ),
        region.region_id,
    )


def _structural_regions(
    regions: tuple[LayoutRegion, ...],
) -> list[LayoutRegion]:
    """Return regions eligible for ordering hypotheses.

    Page, line, and span regions are intentionally excluded.

    At this stage, text blocks, images, and drawings are the
    structural peer regions.
    """

    return [
        region
        for region in regions
        if region.region_type.value
        in {
            "text_block",
            "image",
            "drawing",
        }
    ]


def build_reading_order_hypotheses(
    regions: tuple[LayoutRegion, ...],
) -> tuple[ReadingOrderHypothesis, ...]:
    """Build competing deterministic ordering hypotheses.

    The function deliberately does not select a winning hypothesis.

    Returned hypotheses:

    1. EVIDENCE_ORDER
       Evidence-native collection order.

    2. TOP_TO_BOTTOM
       Geometric top-to-bottom ordering.

    3. COLUMN_MAJOR
       Geometric left-to-right / top-to-bottom ordering.

    None of these is semantic truth.
    """

    candidates = _structural_regions(regions)

    evidence_order = tuple(
        region.region_id
        for region in sorted(
            candidates,
            key=_evidence_order_key,
        )
    )

    top_to_bottom = tuple(
        region.region_id
        for region in sorted(
            candidates,
            key=_top_to_bottom_key,
        )
    )

    column_major = tuple(
        region.region_id
        for region in sorted(
            candidates,
            key=_column_major_key,
        )
    )

    return (
        ReadingOrderHypothesis(
            strategy=ReadingOrderStrategy.EVIDENCE_ORDER,
            region_ids=evidence_order,
        ),
        ReadingOrderHypothesis(
            strategy=ReadingOrderStrategy.TOP_TO_BOTTOM,
            region_ids=top_to_bottom,
        ),
        ReadingOrderHypothesis(
            strategy=ReadingOrderStrategy.COLUMN_MAJOR,
            region_ids=column_major,
        ),
    )