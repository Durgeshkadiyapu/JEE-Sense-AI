from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Sequence

from .models import SourceLine

_MARKER_RE = re.compile(r"\((1|2|3|4)\)")


@dataclass(frozen=True)
class Option:
    label: str
    text: str
    pages: tuple[int, ...]
    line_indices: tuple[int, ...]
    visual_only: bool = False
    # PDF-embedded image assets explicitly owned by this option when the option
    # has no native text. These are evidence references, not OCR guesses.
    visual_assets: tuple[dict, ...] = ()
    # Exact character ownership for marker-bearing/shared PDF lines. Each span is
    # (line_index, start_char, end_char) and excludes the marker itself. This
    # prevents one physical PDF line containing (1) ... (2) from being assigned
    # wholesale to both options.
    char_spans: tuple[tuple[int, int, int], ...] = ()

    def to_dict(self) -> dict:
        data = {
            "label": self.label,
            "text": self.text,
            "pages": list(self.pages),
            "line_indices": list(self.line_indices),
            "visual_only": self.visual_only,
            "char_spans": [list(x) for x in self.char_spans],
        }
        if self.visual_assets:
            data["visual_assets"] = [dict(x) for x in self.visual_assets]
        return data


@dataclass(frozen=True)
class _Marker:
    label: str
    line_index: int
    char_index: int
    x0: float
    y0: float
    y1: float
    occurrence: int


def _marker_candidates(lines: Sequence[SourceLine]) -> list[_Marker]:
    markers: list[_Marker] = []
    for i, line in enumerate(lines):
        raw = "".join(c.char for c in line.characters) if line.characters else line.text
        matches = list(_MARKER_RE.finditer(raw))
        for occurrence, m in enumerate(matches):
            x0 = line.x0
            y0, y1 = line.y0, line.y1
            if line.characters and m.start() < len(line.characters):
                ch = line.characters[m.start()]
                x0, y0, y1 = ch.x0, ch.y0, ch.y1
            markers.append(_Marker(m.group(1), i, m.start(), x0, y0, y1, occurrence))
    return markers


def _prefix_markers(lines: Sequence[SourceLine]) -> list[_Marker]:
    return [m for m in _marker_candidates(lines) if m.char_index == 0]


def infer_option_columns(lines: Sequence[SourceLine]) -> tuple[float, float] | None:
    markers = _prefix_markers(lines)
    xs = sorted(m.x0 for m in markers)
    if len(xs) < 4:
        return None
    left = xs[len(xs) // 3]
    right = xs[(2 * len(xs)) // 3]
    for _ in range(12):
        left_group = [x for x in xs if abs(x - left) <= abs(x - right)]
        right_group = [x for x in xs if abs(x - right) < abs(x - left)]
        if not left_group or not right_group:
            break
        new_left = sum(left_group) / len(left_group)
        new_right = sum(right_group) / len(right_group)
        if abs(new_left - left) + abs(new_right - right) < 0.01:
            break
        left, right = new_left, new_right
    return (min(left, right), max(left, right))


def _last_markers(
    lines: Sequence[SourceLine],
    option_columns: tuple[float, float] | None = None,
) -> dict[str, _Marker]:
    result: dict[str, _Marker] = {}
    for marker in _marker_candidates(lines):
        if marker.char_index != 0 and option_columns is not None:
            if min(abs(marker.x0 - c) for c in option_columns) > 18.0:
                continue
        result[marker.label] = marker
    return result

def _clusters(markers: list[_Marker]) -> list[list[_Marker]]:
    if not markers:
        return []
    ordered = sorted(markers, key=lambda m: m.x0)
    spread = ordered[-1].x0 - ordered[0].x0
    gap_limit = max(22.0, spread * 0.18)
    groups: list[list[_Marker]] = [[ordered[0]]]
    for m in ordered[1:]:
        if m.x0 - groups[-1][-1].x0 > gap_limit:
            groups.append([m])
        else:
            groups[-1].append(m)
    return groups


def _line_fragments_for_markers(line: SourceLine, markers: list[_Marker]) -> dict[str, list[tuple[float, str]]]:
    """Split a source line into character-level fragments around option markers.

    A PDF line can contain two options on the same visual line, especially when
    short choices are printed in a two-column layout. Line-level ownership cannot
    represent that case, so characters are assigned to the nearest marker region.
    """
    if not line.characters:
        return {}
    chars = line.characters
    raw = "".join(c.char for c in chars)
    out: dict[str, list[tuple[float, str]]] = {}
    for idx, marker in enumerate(markers):
        # marker.char_index points to the opening parenthesis in raw text.
        start = marker.char_index + 3
        end = markers[idx + 1].char_index if idx + 1 < len(markers) else len(chars)
        if end <= start:
            out[marker.label] = []
            continue
        pieces = []
        for c in chars[start:end]:
            pieces.append((c.x0, c.char))
        out.setdefault(marker.label, []).extend(pieces)
    return out


def _option_region_bounds(
    marker: _Marker,
    same_group: list[_Marker],
) -> tuple[float, float, float, float]:
    center = (marker.y0 + marker.y1) / 2.0
    pos = next(i for i, x in enumerate(same_group) if x.label == marker.label)
    prev_marker = same_group[pos - 1] if pos > 0 else None
    next_marker = same_group[pos + 1] if pos + 1 < len(same_group) else None
    lower = ((prev_marker.y0 + prev_marker.y1) / 2.0 + center) / 2.0 if prev_marker else center - 4.0
    upper = ((center + (next_marker.y0 + next_marker.y1) / 2.0) / 2.0) if next_marker else center + 40.0
    xmin = min(x.x0 for x in same_group) - 55.0
    xmax = max(x.x0 for x in same_group) + 95.0
    return lower, upper, xmin, xmax


def extract_options(
    lines: Sequence[SourceLine],
    option_columns: tuple[float, float] | None = None,
) -> tuple[list[Option], int | None]:
    """Extract four answer choices using 2-D marker rows plus character fragments.

    PDF answer choices are not reliably represented as one line per option. A
    single visual row can contain two choices, while a fraction/radical can
    place a small math fragment immediately above/below its option marker.
    We therefore treat markers as 2-D seeds, split marker-bearing lines at the
    character level, and assign unmarked continuation lines to the nearest
    marker row/column. Ambiguous fragments are left unassigned rather than
    silently duplicated.
    """
    markers = _last_markers(lines, option_columns)
    if len(markers) != 4:
        return [], None

    by_label = {m.label: m for m in markers.values()}
    marker_list = list(by_label.values())
    marker_centers = {m.label: ((m.y0 + m.y1) / 2.0, m.x0) for m in marker_list}

    # Cluster marker centres into visual rows.  Choices printed as (1) ... (2)
    # on the same line must share a row even when their x positions are far
    # apart. A small tolerance is sufficient for the MathonGo layouts.
    rows: list[list[_Marker]] = []
    for m in sorted(marker_list, key=lambda z: ((z.y0 + z.y1) / 2.0, z.x0)):
        cy = (m.y0 + m.y1) / 2.0
        if not rows or abs(cy - sum((x.y0 + x.y1) / 2.0 for x in rows[-1]) / len(rows[-1])) > 6.0:
            rows.append([m])
        else:
            rows[-1].append(m)
    rows = [sorted(r, key=lambda z: z.x0) for r in rows]

    label_row: dict[str, int] = {}
    for ri, row in enumerate(rows):
        for m in row:
            label_row[m.label] = ri

    # The marker row is the primary vertical ownership signal. For a line
    # without a marker, choose the nearest row by y; within that row choose the
    # nearest marker by x. A small, math-only line immediately preceding a
    # marker is allowed to belong to that marker (fraction numerator/denominator
    # fragments are emitted this way by several JEE PDFs).
    def line_center(line: SourceLine) -> tuple[float, float]:
        return ((line.y0 + line.y1) / 2.0, (line.x0 + line.x1) / 2.0)

    def is_mathish_line(line: SourceLine) -> bool:
        text = line.text.strip()
        if not text:
            return False
        if len(text) <= 6 and re.fullmatch(r"[-−+]?[\d\w√π\.]+", text):
            return True
        symbols = set("=+-−×÷√∫∑πλμΩγβα≤≥≠%^/")
        return any(ch in symbols for ch in text) or any(
            c.y0 < line.y0 - 0.8 for c in line.characters if c.char.strip()
        )

    assigned: dict[str, list[int]] = {label: [] for label in ("1", "2", "3", "4")}
    chunks: dict[str, list[str]] = {label: [] for label in ("1", "2", "3", "4")}
    pages: dict[str, set[int]] = {label: set() for label in ("1", "2", "3", "4")}
    x_extents: dict[str, tuple[float, float] | None] = {label: None for label in ("1", "2", "3", "4")}
    char_spans: dict[str, list[tuple[int, int, int]]] = {label: [] for label in ("1", "2", "3", "4")}

    # First pass: lines that explicitly contain option markers. This prevents
    # (3) ... (4) lines from being duplicated between the two choices.
    explicit_lines: set[int] = set()
    selected_positions = {(m.line_index, m.char_index, m.label) for m in marker_list}
    for i, line in enumerate(lines):
        lm = [m for m in _marker_candidates([line]) if (i, m.char_index, m.label) in selected_positions]
        if not lm:
            continue
        explicit_lines.add(i)
        # Only the selected option markers are structural. Other occurrences
        # such as "point (1)" in a question stem must remain ordinary text.
        fragments = _line_fragments_for_markers(line, lm)
        for label, chars in fragments.items():
            value = re.sub(r"\s+", " ", "".join(c for _, c in chars)).strip()
            if value:
                chunks[label].append(value)
            assigned[label].append(i)
            pages[label].add(line.page)
            # Record exact character interval. Re-find the selected marker and
            # next marker boundary because _line_fragments_for_markers returns
            # only character geometry/text, not indices.
            marker = next(m for m in lm if m.label == label)
            next_same = [m for m in lm if m.char_index > marker.char_index]
            end = min((m.char_index for m in next_same), default=len(line.characters))
            start = marker.char_index + 3
            char_spans[label].append((i, start, end))
            if chars:
                xs = [x for x, _ in chars]
                current = x_extents[label]
                extent = (min(xs), max(xs))
                x_extents[label] = extent if current is None else (min(current[0], extent[0]), max(current[1], extent[1]))

    # Determine a robust vertical scale from marker rows.
    row_y = [sum((m.y0 + m.y1) / 2.0 for m in row) / len(row) for row in rows]

    # Marker row intervals and x boundaries. For a row containing two choices,
    # the midpoint between their markers is a hard first-pass column boundary.
    row_bounds: dict[int, list[tuple[float, str]]] = {
        ri: [(m.x0, m.label) for m in row] for ri, row in enumerate(rows)
    }

    def nearest_row(cy: float) -> int:
        return min(range(len(row_y)), key=lambda ri: abs(cy - row_y[ri]))

    def assign_by_row_x(line: SourceLine) -> str | None:
        cy, cx = line_center(line)
        ri = nearest_row(cy)
        row = rows[ri]
        if len(row) == 1:
            return row[0].label
        # For two-column rows, use the midpoint between marker x positions.
        # This fixes continuation lines such as Q65 where option (1) and (2)
        # share the same y coordinate but their wrapped text remains in their
        # respective columns.
        ordered = sorted(row, key=lambda m: m.x0)
        # Prefer the actual occupied horizontal extent of each option over
        # marker x alone. Long option text can extend well beyond its marker,
        # and the midpoint between markers would otherwise steal the tail of
        # option (1) into option (2).
        best_label = None
        best_gap = float("inf")
        lx0, lx1 = line.x0, line.x1
        for m in ordered:
            ext = x_extents.get(m.label)
            if ext is None:
                gap = abs(lx0 - m.x0)
            elif lx1 < ext[0]:
                gap = ext[0] - lx1
            elif lx0 > ext[1]:
                gap = lx0 - ext[1]
            else:
                gap = 0.0
            if gap < best_gap:
                best_gap, best_label = gap, m.label
        return best_label
        return ordered[0].label

    for i, line in enumerate(lines):
        if i in explicit_lines:
            continue
        if not line.text.strip():
            continue

        # Ordinary continuation text must occur at or after the first option
        # marker. Lines before that marker belong to the stem/header, except
        # for the explicit detached-math case handled below.
        first_marker_line = min(m.line_index for m in marker_list)
        first_m_y = min(m.y0 for m in marker_list)

        # A compact math-only line immediately before a marker is often a
        # numerator/denominator or other detached component of that option.
        # This handles 1-column, 2-column, and 4-column option rows.
        if is_mathish_line(line):
            cy_line = line_center(line)[0]
            if cy_line >= first_m_y - 6.0:
                candidate_markers = [m for m in marker_list if m.line_index >= i and 0 <= ((m.y0 + m.y1) / 2.0) - cy_line <= 9.0]
                if candidate_markers:
                    closest_m = min(candidate_markers, key=lambda m: abs(line_center(line)[1] - m.x0))
                    if abs(line_center(line)[1] - closest_m.x0) <= 120.0:
                        label = closest_m.label
                        assigned[label].append(i)
                        pages[label].add(line.page)
                        chunks[label].append(re.sub(r"\s+", " ", line.text).strip())
                        char_spans[label].append((i, 0, len(line.characters)))
                        continue

        if i < first_marker_line:
            continue

        cy, cx = line_center(line)
        ri = nearest_row(cy)
        row = rows[ri]
        label = assign_by_row_x(line)
        if label is None:
            continue

        # If the line is halfway between two rows, prefer the earlier row when
        # it is text continuation; the next row's marker will have its own
        # explicit line. This prevents the last wrapped line of option (2) from
        # jumping to option (4) merely because the y midpoint is exact.
        if len(row_y) > 1:
            distances = sorted((abs(cy - y), r) for r, y in enumerate(row_y))
            if len(distances) >= 2 and abs(distances[0][0] - distances[1][0]) < 2.0 and distances[0][1] > 0:
                prev_ri = distances[1][1] if distances[1][1] < distances[0][1] else distances[0][1]
                # Use x within the earlier row if it has a clear column.
                prev_row = rows[prev_ri]
                if len(prev_row) >= 2:
                    ordered = sorted(prev_row, key=lambda m: m.x0)
                    label = ordered[0].label if cx < (ordered[0].x0 + ordered[-1].x0) / 2.0 else ordered[-1].label

        # Do not pull text from pages before the option marker.
        marker = by_label[label]
        if line.page < lines[marker.line_index].page:
            continue
        assigned[label].append(i)
        pages[label].add(line.page)
        chunks[label].append(re.sub(r"\s+", " ", line.text).strip())
        char_spans[label].append((i, 0, len(line.characters)))
        current = x_extents[label]
        extent = (line.x0, line.x1)
        x_extents[label] = extent if current is None else (min(current[0], extent[0]), max(current[1], extent[1]))


    def _combine_chunks(chk_list: list[str]) -> str:
        if not chk_list:
            return ""
        if len(chk_list) == 1:
            return chk_list[0]
        if len(chk_list) == 2:
            c1, c2 = chk_list[0].strip(), chk_list[1].strip()
            # Stacked fraction detection: c1 is numeric/symbol numerator, c2 has denominator
            if "/" not in c1 and "/" not in c2 and not c1.endswith(("-", "−", "+", "=", ",")):
                if re.fullmatch(r"[-−+]?\s*(?:\d+|[a-zA-Z]|√\d+|[πμλk])", c1) or re.fullmatch(r"[-−+]?\s*\d+\s*[√π]?[a-zA-Z]?", c1) or re.fullmatch(r"\d+√\d+", c1):
                    m_c2 = re.match(r"^(\d+|√\d+)(.*)$", c2)
                    if m_c2 and len(m_c2.group(1)) <= 5:
                        tail = m_c2.group(2).strip()
                        if tail:
                            return f"{c1}/{m_c2.group(1)} {tail}"
                        return f"{c1}/{m_c2.group(1)}"
        return re.sub(r"\s+", " ", " ".join(chk_list)).strip()

    options: list[Option] = []
    for label in ("1", "2", "3", "4"):
        value = _combine_chunks(chunks[label])
        options.append(
            Option(
                label=label,
                text=value,
                pages=tuple(sorted(pages[label])),
                line_indices=tuple(sorted(set(assigned[label]))),
                visual_only=not bool(value),
                char_spans=tuple(char_spans[label]),
            )
        )

    return options, min(m.line_index for m in marker_list)
