import fitz
from sense_ai.manifest import build_manifest, parse_identity


def _pdf(path, text):
    d = fitz.open(); d.new_page().insert_text((40, 40), text); d.save(path); d.close()


def test_header_parse_full_identity():
    i = parse_identity("JEE Main 2023 (25 Jan Shift 1)\nQuestion Paper", "x.pdf")
    assert (i.year, i.month, i.day, i.shift, i.exam_id, i.identity_status) == (2023, 1, 25, 1, "JEEMAIN-2023-01-25-S1", "FULL")
    assert i.identity_source == "page1_header"


def test_short_header_form_2025():
    assert parse_identity("2025 (22 Jan Shift 2)\nJEE Main 2025 January", "x.pdf").exam_id == "JEEMAIN-2025-01-22-S2"


def test_filename_fallback_and_year_only():
    assert parse_identity("", "JEE Main 2024 (30 Jan Shift 2) Previous Year Paper.pdf").identity_source == "filename"
    y = parse_identity("no header here", "JEE_Main_2008_paper.pdf")
    assert (y.year, y.identity_status) == (2008, "YEAR_ONLY")


def test_unknown_identity_is_marked_unknown():
    i = parse_identity("nothing", "mystery.pdf")
    assert i.identity_status == "UNKNOWN" and i.exam_id is None


def test_header_wins_over_conflicting_filename():
    i = parse_identity("JEE Main 2023 (25 Jan Shift 1)", "JEE Main 2024 (30 Jan Shift 2).pdf")
    assert i.exam_id == "JEEMAIN-2023-01-25-S1"


def test_duplicate_bytes_are_merged(tmp_path):
    _pdf(tmp_path / "a.pdf", "JEE Main 2023 (25 Jan Shift 1)")
    (tmp_path / "b.pdf").write_bytes((tmp_path / "a.pdf").read_bytes())
    recs = build_manifest(tmp_path)
    assert len(recs) == 1 and sorted(recs[0].filenames) == ["a.pdf", "b.pdf"]


def test_unconfirmed_identity_is_noted(tmp_path):
    _pdf(tmp_path / "old.pdf", "AIEEE paper")
    r = build_manifest(tmp_path)[0]
    assert r.identity.identity_status != "FULL" and any("manual confirmation" in n for n in r.notes)
