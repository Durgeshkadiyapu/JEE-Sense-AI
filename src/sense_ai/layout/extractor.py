from __future__ import annotations

from sense_ai.evidence.models import BBox, PageEvidence
from sense_ai.layout.models import (
    EvidenceRef,
    LayoutPage,
    LayoutRegion,
    RegionType,
)


def build_layout_page(page: PageEvidence) -> LayoutPage:
    """Convert immutable evidence into structural layout regions.

    This function performs no semantic ownership inference.

    ``source_order`` preserves the ordering of evidence objects within
    their respective source collections. It must not be interpreted
    as semantic reading order.
    """

    regions: list[LayoutRegion] = []

    page_region_id = f"p{page.page_number:02d}"

    regions.append(
        LayoutRegion(
            region_id=page_region_id,
            page_number=page.page_number,
            region_type=RegionType.PAGE,
            bbox=BBox(
                0.0,
                0.0,
                page.width,
                page.height,
            ),
            source_order=0,
        )
    )

    for block_index, block in enumerate(page.text_blocks):
        block_region_id = (
            f"p{page.page_number:02d}-tb-{block_index:04d}"
        )

        regions.append(
            LayoutRegion(
                region_id=block_region_id,
                page_number=page.page_number,
                region_type=RegionType.TEXT_BLOCK,
                bbox=block.bbox,
                evidence_ref=EvidenceRef(
                    evidence_type="text_block",
                    evidence_index=block_index,
                ),
                parent_region_id=page_region_id,
                source_order=block_index,
            )
        )

        for line_index, line in enumerate(block.lines):
            line_region_id = (
                f"{block_region_id}-l-{line_index:04d}"
            )

            regions.append(
                LayoutRegion(
                    region_id=line_region_id,
                    page_number=page.page_number,
                    region_type=RegionType.LINE,
                    bbox=line.bbox,
                    evidence_ref=EvidenceRef(
                        evidence_type="line",
                        evidence_index=line_index,
                    ),
                    parent_region_id=block_region_id,
                    source_order=line_index,
                )
            )

            for span_index, span in enumerate(line.spans):
                span_region_id = (
                    f"{line_region_id}-s-{span_index:04d}"
                )

                regions.append(
                    LayoutRegion(
                        region_id=span_region_id,
                        page_number=page.page_number,
                        region_type=RegionType.SPAN,
                        bbox=span.bbox,
                        evidence_ref=EvidenceRef(
                            evidence_type="span",
                            evidence_index=span_index,
                        ),
                    parent_region_id=line_region_id,
                    source_order=span_index,
                )
            )

    for image_index, image in enumerate(page.images):
        if image.bbox is None:
            continue

        regions.append(
            LayoutRegion(
                region_id=(
                    f"p{page.page_number:02d}-img-{image_index:04d}"
                ),
                page_number=page.page_number,
                region_type=RegionType.IMAGE,
                bbox=image.bbox,
                evidence_ref=EvidenceRef(
                    evidence_type="image",
                    evidence_index=image_index,
                ),
                parent_region_id=page_region_id,
                source_order=image_index,
            )
        )

    for drawing_index, drawing in enumerate(page.drawings):
        regions.append(
            LayoutRegion(
                region_id=(
                    f"p{page.page_number:02d}-drw-{drawing_index:04d}"
                ),
                page_number=page.page_number,
                region_type=RegionType.DRAWING,
                bbox=drawing.bbox,
                evidence_ref=EvidenceRef(
                    evidence_type="drawing",
                    evidence_index=drawing_index,
                ),
                parent_region_id=page_region_id,
                source_order=drawing_index,
            )
        )

    return LayoutPage(
        page_number=page.page_number,
        width=page.width,
        height=page.height,
        rotation=page.rotation,
        regions=tuple(regions),
        spatial_edges=(),
    )