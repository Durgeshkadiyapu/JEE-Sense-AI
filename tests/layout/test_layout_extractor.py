from sense_ai.evidence.models import (
    BBox,
    CharacterEvidence,
    LineEvidence,
    PageEvidence,
    SpanEvidence,
    TextBlockEvidence,
)
from sense_ai.layout.extractor import build_layout_page
from sense_ai.layout.models import RegionType


def test_build_layout_page_creates_structural_regions():
    span = SpanEvidence(
        bbox=BBox(10.0, 20.0, 50.0, 30.0),
        origin=(10.0, 30.0),
        font="TestFont",
        size=10.0,
        flags=0,
        color=0,
        text="Hello",
        characters=(
            CharacterEvidence(
                origin=(10.0, 30.0),
                bbox=BBox(10.0, 20.0, 15.0, 30.0),
                char="H",
            ),
        ),
    )

    line = LineEvidence(
        bbox=BBox(10.0, 20.0, 50.0, 30.0),
        wmode=0,
        dir=(1.0, 0.0),
        spans=(span,),
    )

    block = TextBlockEvidence(
        bbox=BBox(10.0, 20.0, 50.0, 30.0),
        block_no=0,
        block_type=0,
        lines=(line,),
    )

    page = PageEvidence(
        page_number=1,
        width=595.0,
        height=842.0,
        rotation=0,
        text_blocks=(block,),
        images=(),
        drawings=(),
    )

    layout = build_layout_page(page)

    assert layout.page_number == 1
    assert layout.width == 595.0
    assert layout.height == 842.0

    region_types = [region.region_type for region in layout.regions]

    assert RegionType.PAGE in region_types
    assert RegionType.TEXT_BLOCK in region_types
    assert RegionType.LINE in region_types
    assert RegionType.SPAN in region_types

    assert len(layout.spatial_edges) == 0


def test_layout_region_hierarchy():
    span = SpanEvidence(
        bbox=BBox(10.0, 20.0, 50.0, 30.0),
        origin=(10.0, 30.0),
        font="TestFont",
        size=10.0,
        flags=0,
        color=0,
        text="Hello",
        characters=(),
    )

    line = LineEvidence(
        bbox=BBox(10.0, 20.0, 50.0, 30.0),
        wmode=0,
        dir=(1.0, 0.0),
        spans=(span,),
    )

    block = TextBlockEvidence(
        bbox=BBox(10.0, 20.0, 50.0, 30.0),
        block_no=0,
        block_type=0,
        lines=(line,),
    )

    page = PageEvidence(
        page_number=1,
        width=595.0,
        height=842.0,
        rotation=0,
        text_blocks=(block,),
        images=(),
        drawings=(),
    )

    layout = build_layout_page(page)

    page_region = next(
        r for r in layout.regions
        if r.region_type == RegionType.PAGE
    )

    block_region = next(
        r for r in layout.regions
        if r.region_type == RegionType.TEXT_BLOCK
    )

    line_region = next(
        r for r in layout.regions
        if r.region_type == RegionType.LINE
    )

    span_region = next(
        r for r in layout.regions
        if r.region_type == RegionType.SPAN
    )

    assert block_region.parent_region_id == page_region.region_id
    assert line_region.parent_region_id == block_region.region_id
    assert span_region.parent_region_id == line_region.region_id
def test_structural_regions_preserve_source_order():
    from sense_ai.evidence.models import (
        BBox,
        PageEvidence,
        TextBlockEvidence,
    )

    block_a = TextBlockEvidence(
        bbox=BBox(10, 10, 100, 30),
        block_no=10,
        block_type=0,
        lines=(),
    )

    block_b = TextBlockEvidence(
        bbox=BBox(10, 50, 100, 70),
        block_no=20,
        block_type=0,
        lines=(),
    )

    page = PageEvidence(
        page_number=1,
        width=595,
        height=842,
        rotation=0,
        text_blocks=(block_a, block_b),
        images=(),
        drawings=(),
    )

    from sense_ai.layout.extractor import build_layout_page
    from sense_ai.layout.models import RegionType

    layout = build_layout_page(page)

    blocks = [
        region
        for region in layout.regions
        if region.region_type == RegionType.TEXT_BLOCK
    ]

    assert [block.source_order for block in blocks] == [0, 1]