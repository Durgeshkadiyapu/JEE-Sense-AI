from __future__ import annotations

from sense_ai.layout.geometry import relation
from sense_ai.layout.models import (
    LayoutPage,
    LayoutRegion,
    SpatialEdge,
)


_PEER_TYPES = {
    "text_block",
    "image",
    "drawing",
}


def _same_parent(a: LayoutRegion, b: LayoutRegion) -> bool:
    return a.parent_region_id == b.parent_region_id


def _is_candidate_drawing(region: LayoutRegion) -> bool:
    """Return whether a drawing is worth considering for peer edges.

    Very small drawings are commonly decorative PDF artifacts.
    They remain in the layout graph, but are excluded from sparse
    peer-edge generation.
    """

    width = region.bbox.x1 - region.bbox.x0
    height = region.bbox.y1 - region.bbox.y0

    return width >= 2.0 and height >= 2.0


def _is_peer_candidate(
    a: LayoutRegion,
    b: LayoutRegion,
) -> bool:
    """Return whether two regions may be spatial peers."""

    if a.region_id == b.region_id:
        return False

    if a.region_type.value not in _PEER_TYPES:
        return False

    if b.region_type.value not in _PEER_TYPES:
        return False

    if not _same_parent(a, b):
        return False

    if a.region_type.value == "drawing":
        if not _is_candidate_drawing(a):
            return False

    if b.region_type.value == "drawing":
        if not _is_candidate_drawing(b):
            return False

    return True


def _center_y(region: LayoutRegion) -> float:
    return (region.bbox.y0 + region.bbox.y1) / 2.0


def _center_x(region: LayoutRegion) -> float:
    return (region.bbox.x0 + region.bbox.x1) / 2.0


def _distance_key(
    source: LayoutRegion,
    target: LayoutRegion,
) -> tuple[float, float, str]:
    """Return deterministic geometric distance ordering."""

    dx = _center_x(source) - _center_x(target)
    dy = _center_y(source) - _center_y(target)

    distance_squared = dx * dx + dy * dy

    return (
        distance_squared,
        _center_y(target),
        target.region_id,
    )


def build_spatial_edges(
    layout_page: LayoutPage,
    max_neighbors: int = 4,
) -> tuple[SpatialEdge, ...]:
    """Build a sparse deterministic spatial graph.

    Raw layout regions are preserved. Only suitable peer candidates
    participate in spatial-edge generation.
    """

    if max_neighbors < 1:
        raise ValueError("max_neighbors must be at least 1")

    regions = [
        region
        for region in layout_page.regions
        if region.region_type.value in _PEER_TYPES
    ]

    edges: list[SpatialEdge] = []

    for source in regions:
        candidates = [
            target
            for target in regions
            if _is_peer_candidate(source, target)
        ]

        candidates.sort(
            key=lambda target: _distance_key(source, target)
        )

        for target in candidates[:max_neighbors]:
            spatial_relation = relation(
                source.bbox,
                target.bbox,
            )

            if spatial_relation is None:
                continue

            edges.append(
                SpatialEdge(
                    source_region_id=source.region_id,
                    target_region_id=target.region_id,
                    relation=spatial_relation,
                )
            )

    return tuple(edges)