from __future__ import annotations

from sense_ai.evidence.models import BBox
from sense_ai.layout.models import LayoutRegion, RegionType
from sense_ai.layout.reading_order import (
    ReadingOrderStrategy,
    build_reading_order_hypotheses,
)


def make_region(
    region_id: str,
    x0: float,
    y0: float,
    region_type: RegionType = RegionType.TEXT_BLOCK,
    source_order: int | None = None,
) -> LayoutRegion:
    return LayoutRegion(
        region_id=region_id,
        page_number=1,
        region_type=region_type,
        bbox=BBox(
            x0,
            y0,
            x0 + 50,
            y0 + 20,
        ),
        parent_region_id="p01",
        source_order=source_order,
    )


def test_returns_three_hypotheses():
    regions = (
        make_region("a", 10, 10, source_order=0),
        make_region("b", 10, 100, source_order=1),
    )

    hypotheses = build_reading_order_hypotheses(regions)

    assert len(hypotheses) == 3


def test_all_hypotheses_have_same_membership():
    regions = (
        make_region("a", 10, 10, source_order=0),
        make_region("b", 10, 100, source_order=1),
        make_region("c", 100, 10, source_order=2),
    )

    hypotheses = build_reading_order_hypotheses(regions)

    expected = {"a", "b", "c"}

    for hypothesis in hypotheses:
        assert set(hypothesis.region_ids) == expected
        assert len(hypothesis.region_ids) == len(expected)


def test_top_to_bottom_orders_by_y_then_x():
    regions = (
        make_region("b", 100, 100, source_order=0),
        make_region("a", 10, 10, source_order=1),
        make_region("c", 100, 10, source_order=2),
    )

    hypotheses = build_reading_order_hypotheses(regions)

    top_to_bottom = next(
        hypothesis
        for hypothesis in hypotheses
        if hypothesis.strategy == ReadingOrderStrategy.TOP_TO_BOTTOM
    )

    assert top_to_bottom.region_ids == (
        "a",
        "c",
        "b",
    )


def test_column_major_orders_by_x_then_y():
    regions = (
        make_region("b", 100, 10, source_order=0),
        make_region("a", 10, 100, source_order=1),
        make_region("c", 10, 10, source_order=2),
    )

    hypotheses = build_reading_order_hypotheses(regions)

    column_major = next(
        hypothesis
        for hypothesis in hypotheses
        if hypothesis.strategy == ReadingOrderStrategy.COLUMN_MAJOR
    )

    assert column_major.region_ids == (
        "c",
        "a",
        "b",
    )


def test_evidence_order_uses_source_order():
    regions = (
        make_region(
            "b",
            10,
            100,
            source_order=1,
        ),
        make_region(
            "a",
            10,
            10,
            source_order=0,
        ),
    )

    hypotheses = build_reading_order_hypotheses(regions)

    evidence_order = next(
        hypothesis
        for hypothesis in hypotheses
        if hypothesis.strategy == ReadingOrderStrategy.EVIDENCE_ORDER
    )

    assert evidence_order.region_ids == (
        "a",
        "b",
    )


def test_evidence_order_does_not_use_input_tuple_order():
    regions = (
        make_region(
            "b",
            10,
            100,
            source_order=1,
        ),
        make_region(
            "a",
            10,
            10,
            source_order=0,
        ),
    )

    hypotheses = build_reading_order_hypotheses(regions)

    evidence_order = next(
        hypothesis
        for hypothesis in hypotheses
        if hypothesis.strategy == ReadingOrderStrategy.EVIDENCE_ORDER
    )

    assert evidence_order.region_ids != (
        "b",
        "a",
    )


def test_non_structural_regions_are_excluded():
    regions = (
        make_region(
            "text",
            10,
            10,
            RegionType.TEXT_BLOCK,
            source_order=0,
        ),
        make_region(
            "line",
            10,
            30,
            RegionType.LINE,
            source_order=0,
        ),
        make_region(
            "span",
            10,
            50,
            RegionType.SPAN,
            source_order=0,
        ),
    )

    hypotheses = build_reading_order_hypotheses(regions)

    for hypothesis in hypotheses:
        assert hypothesis.region_ids == ("text",)


def test_to_dict():
    regions = (
        make_region(
            "a",
            10,
            10,
            source_order=0,
        ),
    )

    hypotheses = build_reading_order_hypotheses(regions)

    evidence_order = next(
        hypothesis
        for hypothesis in hypotheses
        if hypothesis.strategy == ReadingOrderStrategy.EVIDENCE_ORDER
    )

    result = evidence_order.to_dict()

    assert result == {
        "strategy": "evidence_order",
        "region_ids": ["a"],
    }