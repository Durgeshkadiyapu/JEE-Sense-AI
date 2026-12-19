from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


def _json_safe(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if hasattr(value, "x") and hasattr(value, "y"):
        return [float(value.x), float(value.y)]
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    try:
        return float(value)
    except (TypeError, ValueError):
        return str(value)



@dataclass(frozen=True)
class BBox:
    x0: float
    y0: float
    x1: float
    y1: float

    def as_list(self) -> list[float]:
        return [self.x0, self.y0, self.x1, self.y1]


@dataclass(frozen=True)
class CharacterEvidence:
    origin: tuple[float, float]
    bbox: BBox
    char: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "origin": list(self.origin),
            "bbox": self.bbox.as_list(),
            "char": self.char,
        }


@dataclass(frozen=True)
class SpanEvidence:
    bbox: BBox
    origin: tuple[float, float] | None
    font: str
    size: float
    flags: int
    color: int
    text: str
    characters: tuple[CharacterEvidence, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "bbox": self.bbox.as_list(),
            "origin": list(self.origin) if self.origin else None,
            "font": self.font,
            "size": self.size,
            "flags": self.flags,
            "color": self.color,
            "text": self.text,
            "characters": [c.to_dict() for c in self.characters],
        }


@dataclass(frozen=True)
class LineEvidence:
    bbox: BBox
    wmode: int
    dir: tuple[float, float]
    spans: tuple[SpanEvidence, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "bbox": self.bbox.as_list(),
            "wmode": self.wmode,
            "dir": list(self.dir),
            "spans": [s.to_dict() for s in self.spans],
        }


@dataclass(frozen=True)
class TextBlockEvidence:
    bbox: BBox
    block_no: int
    block_type: int
    lines: tuple[LineEvidence, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "bbox": self.bbox.as_list(),
            "block_no": self.block_no,
            "block_type": self.block_type,
            "lines": [l.to_dict() for l in self.lines],
        }


@dataclass(frozen=True)
class ImageEvidence:
    bbox: BBox | None
    xref: int | None
    width: int | None
    height: int | None
    transform: tuple[float, ...] | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "bbox": self.bbox.as_list() if self.bbox else None,
            "xref": self.xref,
            "width": self.width,
            "height": self.height,
            "transform": list(self.transform) if self.transform else None,
        }


@dataclass(frozen=True)
class DrawingEvidence:
    bbox: BBox
    type: str | None
    fill: Any
    color: Any
    width: float | None
    items: tuple[Any, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "bbox": self.bbox.as_list(),
            "type": self.type,
            "fill": self.fill,
            "color": self.color,
            "width": self.width,
            "items": _json_safe(list(self.items)),
        }


@dataclass(frozen=True)
class PageEvidence:
    page_number: int
    width: float
    height: float
    rotation: int
    text_blocks: tuple[TextBlockEvidence, ...]
    images: tuple[ImageEvidence, ...]
    drawings: tuple[DrawingEvidence, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "page_number": self.page_number,
            "width": self.width,
            "height": self.height,
            "rotation": self.rotation,
            "text_blocks": [b.to_dict() for b in self.text_blocks],
            "images": [i.to_dict() for i in self.images],
            "drawings": [d.to_dict() for d in self.drawings],
        }
