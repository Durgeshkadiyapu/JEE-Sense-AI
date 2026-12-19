from sense_ai.evidence.models import BBox
from sense_ai.layout.models import (
    EvidenceRef,
    LayoutPage,
    LayoutRegion,
    RegionType,
    SpatialEdge,
    SpatialRelation,
)


def test_layout_region_serialization():
    region = LayoutRegion(
        region_id="p01-tb-000",
        page_number=1,
        region_type=RegionType.TEXT_BLOCK,
        bbox=BBox(10.0, 20.0, 100.0, 50.0),
        evidence_ref=EvidenceRef(
            evidence_type="text_block",
            evidence_index=0,
        ),
    )

    data = region.to_dict()

    assert data["region_id"] == "p01-tb-000"
    assert data["page_number"] == 1
    assert data["region_type"] == "text_block"
    assert data["bbox"] == [10.0, 20.0, 100.0, 50.0]
    assert data["evidence_ref"] == {
        "evidence_type": "text_block",
        "evidence_index": 0,
    }


def test_spatial_edge_serialization():
    edge = SpatialEdge(
        source_region_id="p01-tb-000",
        target_region_id="p01-tb-001",
        relation=SpatialRelation.BELOW,
    )

    assert edge.to_dict() == {
        "source_region_id": "p01-tb-000",
        "target_region_id": "p01-tb-001",
        "relation": "below",
    }


def test_layout_page_serialization():
    page = LayoutPage(
        page_number=1,
        width=595.0,
        height=842.0,
        rotation=0,
        regions=(),
        spatial_edges=(),
    )

    data = page.to_dict()

    assert data["page_number"] == 1
    assert data["width"] == 595.0
    assert data["height"] == 842.0
    assert data["rotation"] == 0
    assert data["regions"] == []
    assert data["spatial_edges"] == []