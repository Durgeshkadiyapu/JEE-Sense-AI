from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from sense_ai.evidence.models import BBox


class RegionType(str, Enum):
    """Structural region categories only."""

    PAGE = "page"
    TEXT_BLOCK = "text_block"
    LINE = "line"
    SPAN = "span"
    IMAGE = "image"
    DRAWING = "drawing"


class SpatialRelation(str, Enum):
    """Purely geometric relationships between regions."""

    ABOVE = "above"
    BELOW = "below"
    LEFT_OF = "left_of"
    RIGHT_OF = "right_of"
    OVERLAPS = "overlaps"
    CONTAINS = "contains"
    INSIDE = "inside"
    TOUCHES = "touches"


@dataclass(frozen=True)
class EvidenceRef:
    """Reference to an existing evidence object.

    Layout does not copy the evidence. It points back to the
    immutable evidence layer.
    """

    evidence_type: str
    evidence_index: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "evidence_type": self.evidence_type,
            "evidence_index": self.evidence_index,
        }


@dataclass(frozen=True)
class LayoutRegion:
    """A structural region on a PDF page.

    This class describes WHERE evidence exists and preserves the
    evidence-native ordering information. It does not describe
    semantic ownership.
    """

    region_id: str
    page_number: int
    region_type: RegionType
    bbox: BBox
    evidence_ref: EvidenceRef | None = None
    parent_region_id: str | None = None
    source_order: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "region_id": self.region_id,
            "page_number": self.page_number,
            "region_type": self.region_type.value,
            "bbox": self.bbox.as_list(),
            "evidence_ref": (
                self.evidence_ref.to_dict()
                if self.evidence_ref is not None
                else None
            ),
            "parent_region_id": self.parent_region_id,
            "source_order": self.source_order,
        }
@dataclass(frozen=True)
class SpatialEdge:
    """A geometric relationship between two layout regions."""

    source_region_id: str
    target_region_id: str
    relation: SpatialRelation

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_region_id": self.source_region_id,
            "target_region_id": self.target_region_id,
            "relation": self.relation.value,
        }


@dataclass(frozen=True)
class LayoutPage:
    """Structural layout representation of one PDF page."""

    page_number: int
    width: float
    height: float
    rotation: int
    regions: tuple[LayoutRegion, ...]
    spatial_edges: tuple[SpatialEdge, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "page_number": self.page_number,
            "width": self.width,
            "height": self.height,
            "rotation": self.rotation,
            "regions": [r.to_dict() for r in self.regions],
            "spatial_edges": [e.to_dict() for e in self.spatial_edges],
        }