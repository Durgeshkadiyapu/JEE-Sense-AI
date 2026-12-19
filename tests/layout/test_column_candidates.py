from sense_ai.evidence.models import BBox
from sense_ai.layout.column_candidates import (
    find_layout_column_candidates,
    structural_intervals,
)
from sense_ai.layout.models import LayoutRegion, RegionType


def make_region(
    region_id: str,
    region_type: RegionType,
    x0: float,
    x1: float,
) -> LayoutRegion:
    return LayoutRegion(
        region_id=region_id,
        page_number=1,
        region_type=region_type,
        bbox=BBox(x0, 10.0, x1, 30.0),
        parent_region_id="p01",
        source_order=0,
    )


def test_structural_intervals_include_text_blocks():
    regions = (
        make_region(
            "a",
            RegionType.TEXT_BLOCK,
            10.0,
            100.0,
        ),
    )

    assert structural_intervals(regions) == [
        (10.0, 100.0),
    ]


def test_structural_intervals_include_images():
    regions = (
        make_region(
            "a",
            RegionType.IMAGE,
            10.0,
            100.0,
        ),
    )

    assert structural_intervals(regions) == [
        (10.0, 100.0),
    ]


def test_structural_intervals_include_drawings():
    regions = (
        make_region(
            "a",
            RegionType.DRAWING,
            10.0,
            100.0,
        ),
    )

    assert structural_intervals(regions) == [
        (10.0, 100.0),
    ]


def test_non_structural_regions_are_excluded():
    regions = (
        make_region(
            "line",
            RegionType.LINE,
            10.0,
            100.0,
        ),
        make_region(
            "span",
            RegionType.SPAN,
            200.0,
            300.0,
        ),
    )

    assert structural_intervals(regions) == []


def test_invalid_intervals_are_excluded():
    regions = (
        make_region(
            "valid",
            RegionType.TEXT_BLOCK,
            10.0,
            100.0,
        ),
        make_region(
            "invalid",
            RegionType.TEXT_BLOCK,
            100.0,
            50.0,
        ),
    )

    assert structural_intervals(regions) == [
        (10.0, 100.0),
    ]


def test_finds_layout_column_candidates():
    regions = (
        make_region(
            "left1",
            RegionType.TEXT_BLOCK,
            10.0,
            100.0,
        ),
        make_region(
            "left2",
            RegionType.TEXT_BLOCK,
            20.0,
            110.0,
        ),
        make_region(
            "right1",
            RegionType.TEXT_BLOCK,
            300.0,
            390.0,
        ),
        make_region(
            "right2",
            RegionType.TEXT_BLOCK,
            310.0,
            400.0,
        ),
    )

    candidates = find_layout_column_candidates(
        regions,
        min_gap=50.0,
        min_side_count=2,
    )

    assert candidates

    best = candidates[0]

    assert best.left_count == 2
    assert best.right_count == 2
    assert best.coverage == 1.0


def test_no_candidate_for_single_column():
    regions = (
        make_region(
            "a",
            RegionType.TEXT_BLOCK,
            10.0,
            200.0,
        ),
        make_region(
            "b",
            RegionType.TEXT_BLOCK,
            20.0,
            210.0,
        ),
        make_region(
            "c",
            RegionType.TEXT_BLOCK,
            30.0,
            220.0,
        ),
    )

    candidates = find_layout_column_candidates(
        regions,
        min_gap=50.0,
        min_side_count=2,
    )

    assert candidates == ()