import fitz

from sense_ai.crops import _page_limits, boundary_check, plan_regions, render_crop, write_crops


def make_pdf(path, with_tall_glyph=False):
    """Two pages: header band, Q1 and Q2 on page 1, Q3 starting at the bottom of page 1 and ending on page 2."""
    d = fitz.open()
    p1 = d.new_page()
    p1.insert_text((30, 30), "JEE Main 2023 (25 Jan Shift 1)")
    p1.insert_text((30, 100), "Q1. First question text goes here.")
    p1.insert_text((30, 300), "Q2. Second question text goes here.")
    p1.insert_text((30, 700), "Q3. Third question starts low on page one")
    p1.insert_text((30, 820), "Join the Most Relevant Test Series for JEE Main")
    p2 = d.new_page()
    p2.insert_text((30, 30), "JEE Main 2023 (25 Jan Shift 1)")
    p2.insert_text((30, 100), "(1) option one  (2) option two  (3) three  (4) four")
    p2.insert_text((30, 820), "Join the Most Relevant Test Series for JEE Main")
    d.save(path)
    d.close()


def extraction():
    def q(n, page, y, end):
        return {"question_number": n, "start_page": page, "end_page": end, "anchor": {"page": page, "x0": 30.0, "y0": y}}
    return {"source": {"sha256": "b" * 64}, "questions": [q(1, 1, 90.0, 1), q(2, 1, 290.0, 1), q(3, 1, 690.0, 2)]}


def test_regions_exclude_furniture_and_stop_at_next_anchor(tmp_path):
    make_pdf(tmp_path / "t.pdf")
    doc = fitz.open(tmp_path / "t.pdf")
    plan = plan_regions(doc, extraction()["questions"])
    r1 = plan[1][0][0]
    assert r1.page == 1 and r1.rect[1] >= 60 and r1.rect[3] <= 290  # starts below header, ends before Q2
    r3 = plan[3][0]
    assert [r.page for r in r3] == [1, 2]  # cross-page question gets a region on each page
    assert r3[0].rect[3] < 820  # promo footer excluded


def test_boundary_check_passes_and_detects_wrong_region(tmp_path):
    make_pdf(tmp_path / "t.pdf")
    doc = fitz.open(tmp_path / "t.pdf")
    plan = plan_regions(doc, extraction()["questions"])
    assert boundary_check(doc, plan[2][0], 2, 3) == []
    # use Q1's region but claim it is Q2 -> anchor missing
    assert boundary_check(doc, plan[1][0], 2, 3)


def test_cross_page_crop_is_stacked(tmp_path):
    make_pdf(tmp_path / "t.pdf")
    doc = fitz.open(tmp_path / "t.pdf")
    regs = plan_regions(doc, extraction()["questions"])[3][0]
    img = render_crop(doc, regs, zoom=1.0)
    assert img.height > max(int(r.rect[3] - r.rect[1]) for r in regs)


def test_degenerate_tall_glyph_block_does_not_break_header_detection(tmp_path):
    """Regression: a stretchy-bracket glyph block spanning y=-3887..2630 made the content top 2631."""
    make_pdf(tmp_path / "t.pdf")
    doc = fitz.open(tmp_path / "t.pdf")
    top, bottom = _page_limits(doc[0])
    assert 50 < top < 90 and 700 < bottom < 820
    page = doc[0]
    orig = page.get_text

    def patched(kind="text", *a, **k):
        out = orig(kind, *a, **k)
        if kind == "blocks":
            out = list(out) + [(300.9, -3887.5, 304.5, 2630.8, "\u2223\n", 99, 0)]
        return out

    page.get_text = patched  # type: ignore[method-assign]
    top2, _ = _page_limits(page)
    assert top2 < 90


def test_write_crops_creates_files_and_reports_no_boundary_problems(tmp_path):
    make_pdf(tmp_path / "t.pdf")
    res = write_crops(tmp_path / "t.pdf", extraction(), tmp_path / "crops")
    assert sorted(res) == [1, 2, 3]
    for n, r in res.items():
        assert r["boundary_problems"] == [] and r["crop_quality"] == "OK_SINGLE_COLUMN"
        assert (tmp_path / r["crop_files"][0]).exists()
