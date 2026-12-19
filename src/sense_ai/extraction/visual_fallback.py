from __future__ import annotations

from pathlib import Path
from typing import Any


def run_tesseract_fallback(pdf_path: Path, page_number: int, bbox: list[float]) -> dict[str, Any]:
    """Run OCR only on a targeted crop; never mutate canonical PDF text.

    Tesseract is deliberately an observation provider, not the source of truth.
    It is useful for damaged/native-fragmented text, but mathematical OCR may be
    imperfect, so every result carries provenance and a REVIEW status.
    """
    import fitz
    import pytesseract
    from PIL import Image

    with fitz.open(pdf_path) as doc:
        page = doc[page_number - 1]
        rect = fitz.Rect(*bbox) & page.rect
        pix = page.get_pixmap(matrix=fitz.Matrix(3.0, 3.0), clip=rect, alpha=False)
        image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        text = pytesseract.image_to_string(image, config="--psm 6").strip()
    return {
        "provider": "tesseract-targeted",
        "status": "REVIEW",
        "page": page_number,
        "bbox": [float(v) for v in rect],
        "text": text,
        "source_preserved": True,
    }
