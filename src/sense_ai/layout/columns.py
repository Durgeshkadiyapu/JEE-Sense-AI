from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class ColumnDetectionStatus(str, Enum):
    """Status of column-structure detection."""

    NOT_EVALUATED = "not_evaluated"
    NO_COLUMNS = "no_columns"
    DETECTED = "detected"
    AMBIGUOUS = "ambiguous"


@dataclass(frozen=True)
class ColumnRegion:
    """A candidate column region on a single page.

    Coordinates are page-local PDF coordinates.
    """

    column_id: str
    page_number: int
    x0: float
    x1: float
    region_ids: tuple[str, ...]

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def center_x(self) -> float:
        return (self.x0 + self.x1) / 2.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "column_id": self.column_id,
            "page_number": self.page_number,
            "x0": self.x0,
            "x1": self.x1,
            "width": self.width,
            "center_x": self.center_x,
            "region_ids": list(self.region_ids),
        }


@dataclass(frozen=True)
class ColumnLayout:
    """One column-layout hypothesis for a page.

    This is a structural hypothesis, not semantic truth.
    """

    page_number: int
    status: ColumnDetectionStatus
    columns: tuple[ColumnRegion, ...]
    confidence: float | None = None
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "page_number": self.page_number,
            "status": self.status.value,
            "columns": [
                column.to_dict()
                for column in self.columns
            ],
            "confidence": self.confidence,
            "reason": self.reason,
        }