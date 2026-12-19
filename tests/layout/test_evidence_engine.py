from pathlib import Path

import fitz

from sense_ai.evidence.extractor import extract_pdf
from sense_ai.evidence.persist import evidence_manifest


def _make_pdf(path: Path) -> None:
    document = fitz.open()
    page = document.new_page(width=300, height=400)
    page.insert_text((40, 60), "Q1. x² + y² = 25")
    page.insert_text((40, 90), "(1) 5")
    page.insert_text((40, 120), "(2) 10")
    document.save(path)
    document.close()


def test_rawdict_characters_are_preserved(tmp_path: Path) -> None:
    pdf = tmp_path / "sample.pdf"
    _make_pdf(pdf)

    pages = extract_pdf(pdf)

    chars = [
        char
        for block in pages[0].text_blocks
        for line in block.lines
        for span in line.spans
        for char in span.characters
    ]

    assert chars
    assert any(c.char == "Q" for c in chars)
    assert all(len(c.bbox.as_list()) == 4 for c in chars)


def test_page_geometry_is_preserved(tmp_path: Path) -> None:
    pdf = tmp_path / "sample.pdf"
    _make_pdf(pdf)

    pages = extract_pdf(pdf)

    assert len(pages) == 1
    assert pages[0].width == 300
    assert pages[0].height == 400
    assert pages[0].page_number == 1


def test_manifest_is_serializable(tmp_path: Path) -> None:
    pdf = tmp_path / "sample.pdf"
    _make_pdf(pdf)

    pages = extract_pdf(pdf)
    manifest = evidence_manifest("abc", pdf.name, pages)

    assert manifest["page_count"] == 1
    assert manifest["pages"][0]["text_blocks"][0]["lines"][0]["spans"][0]["characters"]
