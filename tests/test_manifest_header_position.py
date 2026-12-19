import fitz

from sense_ai.manifest import build_manifest


def test_header_found_even_when_written_after_body(tmp_path):
    """PyMuPDF can emit a page header after the body in text order; identity must still be found."""
    d = fitz.open()
    pg = d.new_page()
    pg.insert_text((40, 300), "Q1. Body text first in the content stream.")
    pg.insert_text((40, 30), "JEE Main 2023 (25 Jan Shift 1)")  # written last, positioned at top
    d.save(tmp_path / "h.pdf")
    d.close()
    rec = build_manifest(tmp_path)[0]
    assert rec.identity.exam_id == "JEEMAIN-2023-01-25-S1"
    assert rec.identity.identity_source == "page1_header"
