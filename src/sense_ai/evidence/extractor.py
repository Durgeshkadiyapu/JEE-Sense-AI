from __future__ import annotations

from pathlib import Path
from typing import Any

import fitz

from sense_ai.evidence.models import (
    BBox,
    CharacterEvidence,
    DrawingEvidence,
    ImageEvidence,
    LineEvidence,
    PageEvidence,
    SpanEvidence,
    TextBlockEvidence,
)


def _bbox(value: Any) -> BBox:
    x0, y0, x1, y1 = value
    return BBox(float(x0), float(y0), float(x1), float(y1))


def _characters(span: dict[str, Any]) -> tuple[CharacterEvidence, ...]:
    chars = []
    for item in span.get("chars", []):
        origin = item.get("origin", (0.0, 0.0))
        chars.append(
            CharacterEvidence(
                origin=(float(origin[0]), float(origin[1])),
                bbox=_bbox(item["bbox"]),
                char=str(item.get("c", "")),
            )
        )
    return tuple(chars)


def _span(span: dict[str, Any]) -> SpanEvidence:
    origin = span.get("origin")
    return SpanEvidence(
        bbox=_bbox(span["bbox"]),
        origin=(float(origin[0]), float(origin[1])) if origin else None,
        font=str(span.get("font", "")),
        size=float(span.get("size", 0.0)),
        flags=int(span.get("flags", 0)),
        color=int(span.get("color", 0)),
        text=str(span.get("text", "")),
        characters=_characters(span),
    )


def _line(line: dict[str, Any]) -> LineEvidence:
    direction = line.get("dir", (1.0, 0.0))
    return LineEvidence(
        bbox=_bbox(line["bbox"]),
        wmode=int(line.get("wmode", 0)),
        dir=(float(direction[0]), float(direction[1])),
        spans=tuple(_span(s) for s in line.get("spans", [])),
    )


def _text_block(block: dict[str, Any]) -> TextBlockEvidence:
    return TextBlockEvidence(
        bbox=_bbox(block["bbox"]),
        block_no=int(block.get("number", -1)),
        block_type=int(block.get("type", 0)),
        lines=tuple(_line(line) for line in block.get("lines", [])),
    )


def _image_records(page: fitz.Page) -> tuple[ImageEvidence, ...]:
    records = []
    for item in page.get_image_info(xrefs=True):
        rects = page.get_image_rects(item["xref"]) if item.get("xref") else []
        bbox = rects[0] if rects else None
        transform = item.get("transform")
        records.append(
            ImageEvidence(
                bbox=BBox(*map(float, bbox)) if bbox else None,
                xref=int(item["xref"]) if item.get("xref") else None,
                width=int(item.get("width")) if item.get("width") is not None else None,
                height=int(item.get("height")) if item.get("height") is not None else None,
                transform=tuple(float(x) for x in transform) if transform else None,
            )
        )
    return tuple(records)


def _drawing_records(page: fitz.Page) -> tuple[DrawingEvidence, ...]:
    records = []
    for d in page.get_drawings():
        records.append(
            DrawingEvidence(
                bbox=_bbox(d["rect"]),
                type=d.get("type"),
                fill=d.get("fill"),
                color=d.get("color"),
                width=float(d["width"]) if d.get("width") is not None else None,
                items=tuple(d.get("items", [])),
            )
        )
    return tuple(records)


def extract_pdf(path: Path) -> list[PageEvidence]:
    pages: list[PageEvidence] = []

    with fitz.open(path) as document:
        for page_number, page in enumerate(document, start=1):
            raw = page.get_text("rawdict")
            blocks = tuple(
                _text_block(block)
                for block in raw.get("blocks", [])
                if block.get("type") == 0
            )
            pages.append(
                PageEvidence(
                    page_number=page_number,
                    width=float(page.rect.width),
                    height=float(page.rect.height),
                    rotation=int(page.rotation),
                    text_blocks=blocks,
                    images=_image_records(page),
                    drawings=_drawing_records(page),
                )
            )

    return pages
