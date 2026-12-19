"""Evidence crops: one PNG per question, cut from the original PDF page(s) by anchor intervals.

A crop is rendered straight from the source page (never regenerated from text), so it is the
safe thing to show when the machine-reconstructed text is unverified. Cross-page questions are
stacked top-to-bottom into one image. Page furniture (header band, promo footer) is excluded.

Method 'anchor_interval_v1': a question spans from its own anchor to the next question's anchor,
full page width. If anchors on a page sit in clearly different columns, the page is marked
COLUMN_RISK because full-width intervals are wrong for column layouts.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path

import fitz
from PIL import Image

METHOD = "anchor_interval_v1"
HEADER_BAND_PT = 70.0
PAD_PT = 3.0
COLUMN_SPREAD_PT = 120.0
_FOOTER = re.compile(r"Join the Most Relevant", re.I)


@dataclass
class Region:
    page: int  # 1-based
    rect: tuple[float, float, float, float]


def _page_limits(page: fitz.Page) -> tuple[float, float]:
    """(content_top, content_bottom) in points, excluding the header band and promo footer."""
    top, bottom = HEADER_BAND_PT - 8, page.rect.height - 20
    for b in page.get_text("blocks"):
        if b[6] != 0:
            continue
        # ignore degenerate blocks (e.g. stretchy-bracket glyphs whose bbox spans thousands of points)
        if b[1] < HEADER_BAND_PT and 0 < (b[3] - b[1]) < 30:
            top = max(top, b[3] + 1)
        if _FOOTER.search(b[4]):
            bottom = min(bottom, b[1] - 1)
    return min(top, HEADER_BAND_PT + 10), bottom


def plan_regions(doc: fitz.Document, questions: list[dict]) -> dict[int, tuple[list[Region], str]]:
    """question_number -> (regions, crop_quality)."""
    qs = sorted(questions, key=lambda q: (q["anchor"]["page"], q["anchor"]["y0"], q["anchor"]["x0"]))
    anchors_by_page: dict[int, list[dict]] = {}
    for q in qs:
        anchors_by_page.setdefault(q["anchor"]["page"], []).append(q["anchor"])
    limits = {p: _page_limits(doc[p - 1]) for p in range(1, len(doc) + 1)}
    out: dict[int, tuple[list[Region], str]] = {}
    for i, q in enumerate(qs):
        n, s, e = q["question_number"], q["start_page"], q["end_page"]
        nxt = qs[i + 1]["anchor"] if i + 1 < len(qs) else None
        regions: list[Region] = []
        quality = "OK_SINGLE_COLUMN"
        for p in range(s, e + 1):
            w = doc[p - 1].rect.width
            top, bottom = limits[p]
            y0 = max(top, q["anchor"]["y0"] - PAD_PT) if p == s else top
            y1 = bottom
            if nxt is not None and nxt["page"] == p and p >= s:
                y1 = max(y0 + 5, nxt["y0"] - PAD_PT)
            regions.append(Region(p, (0.0, y0, w, y1)))
            xs = [a["x0"] for a in anchors_by_page.get(p, [])]
            if xs and max(xs) - min(xs) > COLUMN_SPREAD_PT:
                quality = "COLUMN_RISK"
        out[n] = (regions, quality)
    return out


def render_crop(doc: fitz.Document, regions: list[Region], zoom: float = 2.0) -> Image.Image:
    parts = []
    for r in regions:
        pix = doc[r.page - 1].get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=fitz.Rect(*r.rect), alpha=False)
        parts.append(Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB"))
    if len(parts) == 1:
        return parts[0]
    w = max(p.width for p in parts)
    canvas = Image.new("RGB", (w, sum(p.height for p in parts)), "white")
    y = 0
    for p in parts:
        canvas.paste(p, (0, y))
        y += p.height
    return canvas


def region_text(doc: fitz.Document, regions: list[Region]) -> str:
    return "\n".join(doc[r.page - 1].get_text("text", clip=fitz.Rect(*r.rect)) for r in regions)


def boundary_check(doc: fitz.Document, regions: list[Region], n: int, total: int) -> list[str]:
    """Automated check: the crop starts at Q{n} and does not contain the next question's anchor."""
    txt = region_text(doc, regions)
    problems = []
    if not re.search(rf"(?m)^\s*Q\s*{n}\s*\.", txt):
        problems.append(f"crop does not contain anchor 'Q{n}.'")
    if n < total and re.search(rf"(?m)^\s*Q\s*{n + 1}\s*\.", txt):
        problems.append(f"crop contains next anchor 'Q{n + 1}.'")
    return problems


def write_crops(pdf_path: Path, extraction: dict, out_dir: Path, zoom: float = 2.0) -> dict[int, dict]:
    """Render every question; return per-question evidence info (paths relative to out_dir.parent)."""
    sha16 = extraction["source"]["sha256"][:16]
    folder = Path(out_dir) / sha16
    folder.mkdir(parents=True, exist_ok=True)
    result: dict[int, dict] = {}
    with fitz.open(pdf_path) as doc:
        plan = plan_regions(doc, extraction["questions"])
        total = len(extraction["questions"])
        for n, (regions, quality) in plan.items():
            img = render_crop(doc, regions, zoom)
            f = folder / f"Q{n:03d}.png"
            img.save(f, optimize=True)
            result[n] = {
                "crop_files": [f"{Path(out_dir).name}/{sha16}/{f.name}"],
                "crop_method": METHOD,
                "crop_quality": quality,
                "crop_regions": [{"page": r.page, "rect": [round(v, 1) for v in r.rect]} for r in regions],
                "crop_pixels": [img.width, img.height],
                "boundary_problems": boundary_check(doc, regions, n, total),
            }
    return result
