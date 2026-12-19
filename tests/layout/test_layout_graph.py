import pytest

from sense_ai.evidence.models import BBox
from sense_ai.layout.graph import build_spatial_edges
from sense_ai.layout.models import (
    LayoutPage,
    LayoutRegion,
    RegionType,
    SpatialRelation,
)


def make_region(
    region_id: str,
    region_type: RegionType,
    bbox: BBox,
    parent: str = "p01",
) -> LayoutRegion:
    return LayoutRegion(
        region_id=region_id,
        page_number=1,
        region_type=region_type,
        bbox=bbox,
        parent_region_id=parent,
    )


def make_page(*regions: LayoutRegion) -> LayoutPage:
    return LayoutPage(
        page_number=1,
        width=595,
        height=842,
        rotation=0,
        regions=regions,
        spatial_edges=(),
    )


def test_sparse_graph_limits_neighbors():
    regions = tuple(
        make_region(
            f"p01-tb-{i:04d}",
            RegionType.TEXT_BLOCK,
            BBox(10, 20 + i * 20, 100, 30 + i * 20),
        )
        for i in range(10)
    )

    page = make_page(*regions)

    edges = build_spatial_edges(
        page,
        max_neighbors=2,
    )

    assert len(edges) <= 20


def test_nearest_neighbor_is_selected():
    source = make_region(
        "p01-tb-0000",
        RegionType.TEXT_BLOCK,
        BBox(10, 10, 100, 20),
    )

    near = make_region(
        "p01-tb-0001",
        RegionType.TEXT_BLOCK,
        BBox(10, 30, 100, 40),
    )

    far = make_region(
        "p01-tb-0002",
        RegionType.TEXT_BLOCK,
        BBox(10, 500, 100, 510),
    )

    edges = build_spatial_edges(
        make_page(source, near, far),
        max_neighbors=1,
    )

    assert any(
        edge.source_region_id == "p01-tb-0000"
        and edge.target_region_id == "p01-tb-0001"
        for edge in edges
    )

    assert not any(
        edge.source_region_id == "p01-tb-0000"
        and edge.target_region_id == "p01-tb-0002"
        for edge in edges
    )


def test_different_parents_are_excluded():
    first = make_region(
        "p01-tb-0000",
        RegionType.TEXT_BLOCK,
        BBox(10, 10, 100, 20),
        parent="group-a",
    )

    second = make_region(
        "p01-tb-0001",
        RegionType.TEXT_BLOCK,
        BBox(10, 30, 100, 40),
        parent="group-b",
    )

    edges = build_spatial_edges(
        make_page(first, second)
    )

    assert edges == ()


def test_page_is_not_a_peer():
    page_region = make_region(
        "p01",
        RegionType.PAGE,
        BBox(0, 0, 595, 842),
        parent=None,
    )

    text = make_region(
        "p01-tb-0000",
        RegionType.TEXT_BLOCK,
        BBox(10, 10, 100, 20),
    )

    assert build_spatial_edges(
        make_page(page_region, text)
    ) == ()


def test_invalid_neighbor_limit():
    with pytest.raises(ValueError):
        build_spatial_edges(
            make_page(),
            max_neighbors=0,
        )


def test_spatial_direction_is_preserved():
    top = make_region(
        "p01-tb-0000",
        RegionType.TEXT_BLOCK,
        BBox(10, 10, 100, 20),
    )

    bottom = make_region(
        "p01-tb-0001",
        RegionType.TEXT_BLOCK,
        BBox(10, 40, 100, 50),
    )

    edges = build_spatial_edges(
        make_page(top, bottom),
        max_neighbors=1,
    )

    assert any(
        edge.source_region_id == "p01-tb-0000"
        and edge.target_region_id == "p01-tb-0001"
        and edge.relation == SpatialRelation.ABOVE
        for edge in edges
    )
def test_tiny_drawings_are_excluded_from_spatial_edges():
    text = make_region(
        "p01-tb-0000",
        RegionType.TEXT_BLOCK,
        BBox(10, 10, 100, 30),
    )

    tiny_drawing = make_region(
        "p01-drw-0000",
        RegionType.DRAWING,
        BBox(20, 40, 21, 41),
    )

    page = make_page(text, tiny_drawing)

    edges = build_spatial_edges(page)

    assert edges == ()