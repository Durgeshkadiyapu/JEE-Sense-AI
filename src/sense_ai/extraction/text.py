from __future__ import annotations

import re
from typing import Any

import fitz

from .models import SourceCharacter, SourceLine

_SPACE_RE = re.compile(r"[ \t\r\f\v]+")
_URL_RE = re.compile(r"https?://\S+")


def normalize_line_text(text: str) -> str:
    text = text.replace("\u00a0", " ").replace("\u200b", "")
    return _SPACE_RE.sub(" ", text).strip()


def _is_obvious_text_artifact(text: str) -> bool:
    """Reject a tiny class of known non-visible PDF text artifacts.

    The forensic corpus contains exactly two occurrences of the Type3 string
    ``) ≡(``, which is emitted by the PDF text layer but is not visibly printed
    on the page. We do not apply a broad Type3 filter because Type3 fonts are
    also legitimately used for mathematical glyphs in these papers.
    """
    return normalize_line_text(text) == ") ≡("


def _is_repeated_page_chrome(text: str, y0: float, y1: float, height: float) -> bool:
    """Remove only highly characteristic MathonGo header/footer chrome.

    This is text-pattern based, not coordinate based, so page size and margins
    may vary across papers.
    """
    t = normalize_line_text(text)
    if not t:
        return False
    top = y0 < min(70.0, height * 0.09)
    bottom = y1 > max(height - 85.0, height * 0.88)
    if not (top or bottom):
        return False
    if re.fullmatch(r"\d{4} \(.+? Shift \d\)", t):
        return True
    if t in {
        "JEE Main Previous Year Paper",
        "Question Paper",
        "MathonGo",
        "JEE Main 2023 January",
        "JEE Main 2023 April",
        "JEE Main 2024 January",
        "JEE Main 2024 April",
        "JEE Main 2025 January",
        "JEE Main 2025 April",
    }:
        return True
    if "Join the Most Relevant Test Series for JEE Main" in t:
        return True
    if _URL_RE.fullmatch(t):
        return True
    return False


def extract_lines(page: fitz.Page, *, filter_chrome: bool = True) -> list[SourceLine]:
    data: dict[str, Any] = page.get_text("rawdict")
    lines: list[SourceLine] = []
    native_index = 0
    for block in data.get("blocks", []):
        if block.get("type") != 0:
            continue
        block_no = int(block.get("number", -1))
        for line_no, line in enumerate(block.get("lines", [])):
            bbox = line.get("bbox")
            if not bbox:
                continue
            raw_chars = [
                c
                for span in line.get("spans", [])
                for c in span.get("chars", [])
            ]
            type3_char_count = sum(
                len(span.get("chars", []))
                for span in line.get("spans", [])
                if "T3" in str(span.get("font", "")).upper()
            )
            raw_text = "".join(str(c.get("c", "")) for c in raw_chars)
            text = normalize_line_text(raw_text)
            if not text:
                continue
            x0, y0, x1, y1 = map(float, bbox)
            if _is_obvious_text_artifact(text):
                continue
            # Forensic corpus contains one fully-Type3 header glyph artifact
            # rendered as `cList −II`; the leading `c` is not visible in the
            # source raster. Restrict the repair to an all-Type3 List-II header
            # so legitimate prose containing the same letters is untouched.
            if type3_char_count == len(raw_chars) and re.fullmatch(r"cList\s*[−-]\s*II", text):
                # Keep raw characters in forensic evidence, but canonical text
                # drops the non-visible leading Type3 glyph.
                text = text[1:]
            if filter_chrome and _is_repeated_page_chrome(text, y0, y1, float(page.rect.height)):
                continue
            # Some MathonGo PDFs contain pathological Type3 text geometry: a
            # single invisible glyph can have a bbox spanning far beyond the
            # page (for example x=-744..1224). Treat that glyph as non-canonical
            # extraction evidence rather than allowing it to reorder or corrupt
            # the question text. The raw PDF evidence remains available through
            # the separate evidence engine.
            page_w, page_h = float(page.rect.width), float(page.rect.height)
            valid_chars = []
            for c in raw_chars:
                bbox = c.get("bbox")
                if not bbox or len(bbox) != 4:
                    continue
                cx0, cy0, cx1, cy1 = map(float, bbox)
                cw, ch = cx1 - cx0, cy1 - cy0
                if cw <= 0 or ch <= 0:
                    continue
                if cx1 < -5.0 or cx0 > page_w + 5.0 or cy1 < -5.0 or cy0 > page_h + 5.0:
                    continue
                if cw > max(60.0, page_w * 0.20) or ch > max(40.0, page_h * 0.20):
                    continue
                valid_chars.append(c)

            if not valid_chars:
                continue
            raw_text = "".join(str(c.get("c", "")) for c in valid_chars)
            text = normalize_line_text(raw_text)
            if type3_char_count == len(valid_chars) and re.fullmatch(r"cList\s*[−-]\s*II", text):
                text = text[1:]
            if not text:
                continue
            x0 = min(float(c["bbox"][0]) for c in valid_chars)
            y0 = min(float(c["bbox"][1]) for c in valid_chars)
            x1 = max(float(c["bbox"][2]) for c in valid_chars)
            y1 = max(float(c["bbox"][3]) for c in valid_chars)
            characters = tuple(
                SourceCharacter(
                    char=str(c.get("c", "")),
                    x0=float(c["bbox"][0]),
                    y0=float(c["bbox"][1]),
                    x1=float(c["bbox"][2]),
                    y1=float(c["bbox"][3]),
                )
                for c in valid_chars
            )
            lines.append(
                SourceLine(
                    page.number + 1, block_no, line_no, x0, y0, x1, y1, text, native_index, characters, type3_char_count
                )
            )
            native_index += 1
    return lines


def visual_order(lines: list[SourceLine]) -> list[SourceLine]:
    """Return stable local visual reading order with targeted baseline repair.

    Rev27-3 is deliberately conservative. Ordinary text keeps the Rev26
    centre-based row clustering. Only unusually tall text-line objects are
    projected onto their lower baseline before row assignment. This targets
    detached inline-math objects (vectors, accents, stacked numerators) without
    changing the ordering model for normal prose or two-column layouts.
    """
    by_page: dict[int, list[SourceLine]] = {}
    for line in lines:
        by_page.setdefault(line.page, []).append(line)

    out: list[SourceLine] = []
    for page in sorted(by_page):
        page_lines = by_page[page]
        heights = sorted(max(0.0, x.y1 - x.y0) for x in page_lines)
        median_h = heights[len(heights) // 2] if heights else 12.0
        tall_threshold = max(18.0, median_h * 1.8)

        def row_coord(line: SourceLine) -> float:
            h = max(0.0, line.y1 - line.y0)
            center = (line.y0 + line.y1) / 2.0
            if h >= tall_threshold:
                # Estimate where the lower baseline would place this tall
                # object relative to ordinary ~median-height text.
                return line.y1 - median_h / 2.0
            return center

        page_lines = sorted(
            page_lines,
            key=lambda x: (row_coord(x), x.x0, x.native_index),
        )
        rows: list[list[SourceLine]] = []
        row_coords: list[float] = []
        for line in page_lines:
            coord = row_coord(line)
            candidates = [
                (abs(coord - c), idx)
                for idx, c in enumerate(row_coords)
                if abs(coord - c) <= 1.5
            ]
            if candidates:
                _, idx = min(candidates)
                rows[idx].append(line)
                row_coords[idx] = sum(row_coord(x) for x in rows[idx]) / len(rows[idx])
            else:
                rows.append([line])
                row_coords.append(coord)

        for idx in sorted(
            range(len(rows)),
            key=lambda i: (row_coords[i], min(x.x0 for x in rows[i]), min(x.native_index for x in rows[i])),
        ):
            out.extend(sorted(rows[idx], key=lambda x: (x.x0, x.y0, x.native_index)))

    return out
