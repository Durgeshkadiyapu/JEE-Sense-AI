from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
import unicodedata
from typing import Iterable

from sense_ai.extraction.models import SourceLine

# Mathematical glyphs commonly present in JEE PDFs. Digits/letters are included
# only when they participate in a local math-like neighbourhood.
MATH_SYMBOLS = set(
    "=+-−–—×÷·⋅√∛∜∞≤≥≠≈∼∝∑∏∫∮∂∇∈∉⊂⊃⊆⊇∪∩∧∨¬→↔⇌±∓%°′″πθφαβγδλμρσΩω"
)
MATH_DELIMITERS = set("()[]{}")


@dataclass(frozen=True)
class MathAtom:
    line_index: int
    char_index: int
    char: str
    bbox: tuple[float, float, float, float]
    role: str

    def to_dict(self) -> dict:
        return {
            "line_index": self.line_index,
            "char_index": self.char_index,
            "char": self.char,
            "bbox": list(self.bbox),
            "role": self.role,
        }


def _center(b: tuple[float, float, float, float]) -> tuple[float, float]:
    return ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)


def _is_mathish_char(ch: str) -> bool:
    if ch in MATH_SYMBOLS:
        return True
    if ch in MATH_DELIMITERS:
        return True
    if not ch.strip():
        return False
    cat = unicodedata.category(ch)
    if cat in {"Sm", "Sk"}:
        return True
    # Unicode mathematical alphanumeric symbols are strong evidence.
    cp = ord(ch)
    return 0x1D400 <= cp <= 0x1D7FF


def _line_atoms(line: SourceLine, line_index: int) -> list[MathAtom]:
    chars = line.characters
    if not chars:
        return []
    out: list[MathAtom] = []
    option_label_indices: set[int] = set()
    raw = "".join(c.char for c in chars)
    import re
    for m in re.finditer(r"\((1|2|3|4)\)", raw):
        option_label_indices.update(range(m.start(), m.end()))
    for i, c in enumerate(chars):
        ch = c.char
        if i in option_label_indices:
            continue
        if not _is_mathish_char(ch):
            continue
        role = "symbol" if ch in MATH_SYMBOLS or unicodedata.category(ch).startswith("S") else "delimiter"
        out.append(MathAtom(line_index, i, ch, (c.x0, c.y0, c.x1, c.y1), role))
    # Include nearby digits/latin variables when a math symbol occurs in the
    # same local run. This lets T² and √(1/T) retain their operands.
    strong_signal = [a for a in out if a.role == "symbol"]
    signal_x = [a.bbox[0] for a in strong_signal] + [a.bbox[2] for a in strong_signal]
    if not signal_x:
        # A compact expression such as "T 2" can have no symbol at all; detect
        # superscript/subscript geometry as a second signal.
        if len(chars) >= 2:
            for i, c in enumerate(chars):
                if not c.char.strip():
                    continue
                h = c.y1 - c.y0
                if h <= 0:
                    continue
                for j, d in enumerate(chars):
                    if i == j or not d.char.strip():
                        continue
                    if abs(d.x0 - c.x1) <= max(3.0, h * 0.6) and d.y0 < c.y0 - h * 0.12:
                        out.extend([
                            MathAtom(line_index, i, c.char, (c.x0, c.y0, c.x1, c.y1), "base"),
                            MathAtom(line_index, j, d.char, (d.x0, d.y0, d.x1, d.y1), "superscript"),
                        ])
                        return _dedupe_atoms(out)
        return []

    # Start from strong math glyphs and expand through immediately adjacent
    # non-space characters. This preserves complete tokens such as `10−3`,
    # `2100Jkg−1`, and `5.3×10−11` without swallowing neighbouring prose.
    selected_indices=set()
    strong_indices=[i for i,c in enumerate(chars) if c.char in MATH_SYMBOLS or unicodedata.category(c.char).startswith('S')]
    for si in strong_indices:
        selected_indices.add(si)
        j=si-1
        while j>=0 and chars[j].char.strip():
            if chars[j+1].x0 - chars[j].x1 > 4.5: break
            selected_indices.add(j); j-=1
        j=si+1
        while j<len(chars) and chars[j].char.strip():
            if chars[j].x0 - chars[j-1].x1 > 4.5: break
            selected_indices.add(j); j+=1
    # If a strong symbol is adjacent to a whitespace-delimited numeric/unit
    # token (e.g. `3.35 × 10−5`), include that neighbouring token as well.
    token_ranges=[]; start=None
    for i,c in enumerate(chars):
        if c.char.strip():
            if start is None: start=i
        elif start is not None:
            token_ranges.append((start,i-1)); start=None
    if start is not None: token_ranges.append((start,len(chars)-1))
    selected_tokens=[]
    for ti,(a,b) in enumerate(token_ranges):
        if any(i in selected_indices for i in range(a,b+1)):
            selected_tokens.append(ti)
            token=''.join(chars[i].char for i in range(a,b+1))
            if any(ch.isdigit() for ch in token) or len(token)<=4 or any(ch in MATH_SYMBOLS for ch in token):
                selected_indices.update(range(a,b+1))
    # Pull a nearby numeric token across the visual whitespace around an
    # operator: `3.35 × 10−5` must remain one math observation.
    for ti in selected_tokens:
        for ni in (ti-1, ti+1):
            if 0 <= ni < len(token_ranges):
                a,b=token_ranges[ni]; token=''.join(chars[i].char for i in range(a,b+1))
                if not any(ch.isdigit() for ch in token):
                    continue
                gap = 0.0
                if ni < ti:
                    gap = chars[token_ranges[ti][0]].x0 - chars[b].x1
                else:
                    gap = chars[a].x0 - chars[token_ranges[ti][1]].x1
                if gap <= 12.0:
                    selected_indices.update(range(a,b+1))
    for i in sorted(selected_indices):
        c=chars[i]
        role = "operand"
        if c.char in MATH_DELIMITERS:
            role = "delimiter"
        elif c.char in MATH_SYMBOLS:
            role = "symbol"
        out.append(MathAtom(line_index, i, c.char, (c.x0, c.y0, c.x1, c.y1), role))
    return _dedupe_atoms(out)


def _dedupe_atoms(atoms: Iterable[MathAtom]) -> list[MathAtom]:
    seen: set[tuple[int, int]] = set()
    out: list[MathAtom] = []
    for atom in sorted(atoms, key=lambda a: (a.line_index, a.bbox[1], a.bbox[0], a.char_index)):
        key = (atom.line_index, atom.char_index)
        if key not in seen:
            seen.add(key)
            out.append(atom)
    return out


def _bbox(atoms: list[MathAtom]) -> list[float]:
    return [min(a.bbox[0] for a in atoms), min(a.bbox[1] for a in atoms), max(a.bbox[2] for a in atoms), max(a.bbox[3] for a in atoms)]


def _relations(atoms: list[MathAtom]) -> list[dict]:
    rel: list[dict] = []

    # Detect superscript/subscript runs at character level. PDF text often
    # encodes an exponent such as 10^-11 as one elevated run (minus + 1 + 1).
    # The old nearest-character rule incorrectly chained the exponent digits
    # together (e.g. 0^1 instead of 10^-11).
    by_line: dict[int, list[MathAtom]] = {}
    for atom in atoms:
        by_line.setdefault(atom.line_index, []).append(atom)
    for line_atoms in by_line.values():
        line_atoms = sorted(line_atoms, key=lambda a: a.bbox[0])
        baseline = [a for a in line_atoms if a.bbox[3] - a.bbox[1] > 8.5]
        if not baseline:
            baseline = line_atoms
        base_center = sorted(((a.bbox[1] + a.bbox[3]) / 2.0 for a in baseline))[len(baseline) // 2]
        base_h = sorted((a.bbox[3] - a.bbox[1]) for a in baseline)[len(baseline) // 2]
        elevated = [
            a for a in line_atoms
            if (a.bbox[3] - a.bbox[1]) <= base_h * 0.90
            and ((a.bbox[1] + a.bbox[3]) / 2.0) < base_center - max(1.2, base_h * 0.08)
        ]
        lowered = [
            a for a in line_atoms
            if (a.bbox[3] - a.bbox[1]) <= base_h * 0.90
            and ((a.bbox[1] + a.bbox[3]) / 2.0) > base_center + max(1.2, base_h * 0.08)
        ]

        for kind, run_atoms in (("superscript", elevated), ("subscript", lowered)):
            if not run_atoms:
                continue
            runs: list[list[MathAtom]] = []
            for atom in sorted(run_atoms, key=lambda a: a.bbox[0]):
                if not runs or atom.bbox[0] - runs[-1][-1].bbox[2] > max(2.5, base_h * 0.35):
                    runs.append([atom])
                else:
                    runs[-1].append(atom)
            for run in runs:
                first = run[0]
                candidates = [
                    a for a in baseline
                    if a.bbox[2] <= first.bbox[0] + 1.5
                    and first.bbox[0] - a.bbox[2] <= max(8.0, base_h * 1.6)
                ]
                if not candidates:
                    continue
                base = min(candidates, key=lambda a: max(0.0, first.bbox[0] - a.bbox[2]))
                # Extend the base to the immediately preceding baseline token
                # (e.g. 10 in 10^-11, sec in sec^-1) rather than attaching the
                # exponent to only the final glyph (0 or c).
                base_run = [base]
                for prev in sorted(baseline, key=lambda a: a.bbox[0], reverse=True):
                    if prev is base:
                        continue
                    if prev.char in MATH_SYMBOLS or prev.char in MATH_DELIMITERS:
                        if prev.bbox[2] < base_run[0].bbox[0]:
                            break
                        continue
                    if prev.bbox[2] <= base_run[0].bbox[0] + 1.0 and base_run[0].bbox[0] - prev.bbox[2] <= max(2.5, base_h * 0.35):
                        base_run.insert(0, prev)
                        continue
                    if prev.bbox[2] < base_run[0].bbox[0]:
                        break
                rel.append({
                    "type": kind,
                    "base": [base.line_index, base.char_index],
                    "base_children": [[a.line_index, a.char_index] for a in base_run],
                    "base_text": "".join(a.char for a in base_run),
                    "children": [[a.line_index, a.char_index] for a in run],
                    "text": "".join(a.char for a in run),
                })

    # Vertical stacks: numerator/denominator-like glyphs with horizontal overlap.
    for i, a in enumerate(atoms):
        for b in atoms[i + 1:]:
            if a.line_index == b.line_index:
                continue
            ax0, ay0, ax1, ay1 = a.bbox
            bx0, by0, bx1, by1 = b.bbox
            overlap = max(0.0, min(ax1, bx1) - max(ax0, bx0))
            denom = max(1.0, min(ax1 - ax0, bx1 - bx0))
            if overlap / denom >= 0.45 and min(abs(ay1 - by0), abs(by1 - ay0)) <= 4.0:
                top, bottom = (a, b) if ay0 < by0 else (b, a)
                rel.append({"type": "vertical_stack", "top": [top.line_index, top.char_index], "bottom": [bottom.line_index, bottom.char_index]})
    return rel

def _hint(atoms: list[MathAtom], relations: list[dict]) -> str | None:
    radicals = [a for a in atoms if a.char == "√"]
    stacks = [r for r in relations if r["type"] == "vertical_stack"]
    if radicals and stacks:
        stack = stacks[0]
        top = next((a for a in atoms if (a.line_index, a.char_index) == tuple(stack["top"])), None)
        bottom = next((a for a in atoms if (a.line_index, a.char_index) == tuple(stack["bottom"])), None)
        if top and bottom:
            return f"sqrt({top.char}/{bottom.char})"

    supers = [r for r in relations if r["type"] == "superscript"]
    if supers:
        r = supers[0]
        base_text = r.get("base_text")
        if base_text:
            return f"{base_text}^{r['text']}" if len(r["children"]) == 1 else f"{base_text}^{{{r['text']}}}"
        base = next((a for a in atoms if (a.line_index, a.char_index) == tuple(r["base"])), None)
        if base:
            return f"{base.char}^{r['text']}" if len(r["children"]) == 1 else f"{base.char}^{{{r['text']}}}"

    # Do not claim a normalized formula from raw linear text alone. The source
    # text remains authoritative evidence; provider recognition will produce a
    # semantic formula candidate later.
    if any(a.role == "symbol" for a in atoms):
        chars = sorted(atoms, key=lambda a: (a.line_index, a.bbox[0], a.bbox[1]))
        text = "".join(a.char for a in chars)
        return text if text else None
    return None

def _radical_vinculum_candidate(page_lines, bar):
    x0, y0, x1, y1 = bar
    cy = (y0 + y1) / 2.0
    radicals = []
    for li, line in page_lines:
        for ci, c in enumerate(line.characters):
            if c.char != "√":
                continue
            if c.x1 < x0 - 1.0 or c.x0 > x0 + 18.0:
                continue
            if abs((c.y0 + c.y1) / 2.0 - cy) > 16.0:
                continue
            radicals.append((li, ci, c))
    if not radicals:
        return None
    rli, rci, rc = min(radicals, key=lambda z: abs(z[2].x1 - x0))
    below = []
    for li, line in page_lines:
        for ci, c in enumerate(line.characters):
            if not c.char.strip():
                continue
            cx = (c.x0 + c.x1) / 2.0
            ccy = (c.y0 + c.y1) / 2.0
            if x0 - 1.5 <= cx <= x1 + 1.5 and cy + 0.35 < ccy <= cy + 16.0:
                below.append((li, ci, c))
    if not below:
        return None
    by_line = {}
    for item in below:
        by_line.setdefault(item[0], []).append(item)
    group = min(by_line.values(), key=lambda g: abs((g[0][2].y0 + g[0][2].y1) / 2.0 - cy))
    bx0 = min(c.x0 for _, _, c in group)
    bx1 = max(c.x1 for _, _, c in group)
    overlap = max(0.0, min(bx1, x1) - max(bx0, x0))
    if overlap / max(1.0, min(bx1 - bx0, x1 - x0)) < 0.55:
        return None
    atoms = [MathAtom(rli, rci, rc.char, (rc.x0, rc.y0, rc.x1, rc.y1), "radical")]
    atoms += [MathAtom(li, ci, c.char, (c.x0, c.y0, c.x1, c.y1), "radicand") for li, ci, c in sorted(group, key=lambda z: z[1])]
    return {"page": page_lines[0][1].page if page_lines else None,
            "bbox": _bbox(atoms + [MathAtom(-1, -1, "", bar, "radical_vinculum")]),
            "source": "native_character_geometry+pdf_radical_vinculum",
            "confidence": 0.98,
            "text": "√" + "".join(c.char for _, _, c in sorted(group, key=lambda z: z[1])),
            "normalized_hint": "sqrt(" + "".join(c.char for _, _, c in sorted(group, key=lambda z: z[1])) + ")",
            "atoms": [a.to_dict() for a in atoms],
            "relations": [{"type": "radical_vinculum", "radical": [rli, rci], "radicand": [[li, ci] for li, ci, _ in sorted(group, key=lambda z: z[1])], "bar_bbox": list(bar)}]}


def _fraction_groups(lines: tuple[SourceLine, ...], drawings_by_page: dict[int, list[list[float]]] | None = None, detect_radical_vinculum: bool = False) -> list[dict]:
    """Detect explicit stacked fractions using a real PDF bar plus text geometry.

    We deliberately require an explicit thin horizontal PDF drawing between the
    numerator and denominator. Merely aligning characters on adjacent lines is
    not sufficient: ordinary prose lines share x positions and previously
    produced hundreds of false cross-line math relationships.
    """
    if not drawings_by_page:
        return []
    groups: list[dict] = []
    for page, rects in drawings_by_page.items():
        page_lines = [(i, l) for i, l in enumerate(lines) if l.page == page]
        # Repeated, similarly sized horizontal rules are much more likely to
        # be table/grid separators than mathematical fraction bars. Keep the
        # rule detection local to each page so legitimate isolated fractions
        # are unaffected.
        thin_bars = []
        for rr in rects:
            if len(rr) != 4:
                continue
            rx0, ry0, rx1, ry1 = map(float, rr)
            rw, rh = rx1-rx0, ry1-ry0
            if rw >= 3.0 and 0 < rh <= 1.5:
                thin_bars.append((rx0, ry0, rx1, ry1))
        # Detect table/grid row rules: several thin segments on the same y
        # coordinate form a broad row, and that row repeats at regular vertical
        # intervals. Such rules must never be interpreted as mathematical bars.
        y_clusters: list[list[tuple[float,float,float,float]]] = []
        for b in sorted(thin_bars, key=lambda z: (z[1], z[0])):
            cy=(b[1]+b[3])/2.0
            placed=False
            for cluster in y_clusters:
                ccy=(cluster[0][1]+cluster[0][3])/2.0
                if abs(cy-ccy) <= 0.8:
                    cluster.append(b); placed=True; break
            if not placed:
                y_clusters.append([b])
        def union_width(cluster):
            intervals=sorted((b[0],b[2]) for b in cluster)
            total=0.0; lo=hi=None
            for a,b in intervals:
                if lo is None: lo,hi=a,b
                elif a <= hi+1.5: hi=max(hi,b)
                else: total += hi-lo; lo,hi=a,b
            if lo is not None: total += hi-lo
            return total
        broad_clusters=[c for c in y_clusters if len(c)>=2 and union_width(c)>=150.0]
        table_y=[]
        for c in broad_clusters:
            table_y.append((c[0][1]+c[0][3])/2.0)
        table_y_like=set()
        for y in table_y:
            # A grid row can be the first or last row, so it may have only one
            # immediate neighbour. Mark it when it belongs to a run of at least
            # three broad, regularly spaced row rules.
            nearby=[other for other in table_y if 8.0 <= abs(y-other) <= 24.0]
            run=[other for other in table_y if abs(y-other) <= 40.0]
            if nearby and len(run) >= 3:
                table_y_like.add(round(y,2))

        for rect in rects:
            if len(rect) != 4:
                continue
            x0, y0, x1, y1 = map(float, rect)
            w, h = x1 - x0, y1 - y0
            # A fraction bar is normally a very thin horizontal rectangle/line.
            # Reject geometrically impossible spans (some MathonGo PDFs contain
            # pathological watermark/drawing objects extending far outside the
            # page). The bar must also be reasonably compact relative to the
            # page's actual text extent.
            if w < 3.0 or h > 1.5 or h <= 0:
                continue
            cy = (y0+y1)/2.0
            if any(abs(cy-y) <= 0.8 for y in table_y_like):
                continue
            radical_candidate = _radical_vinculum_candidate(page_lines, (x0, y0, x1, y1)) if detect_radical_vinculum else None
            if radical_candidate is not None:
                groups.append(radical_candidate)
                continue
            page_xs = [c.x0 for _, l in page_lines for c in l.characters if c.char.strip()] + [c.x1 for _, l in page_lines for c in l.characters if c.char.strip()]
            if not page_xs:
                continue
            page_left, page_right = min(page_xs) - 20.0, max(page_xs) + 20.0
            page_width = page_right - page_left
            if x0 < page_left or x1 > page_right or w > min(260.0, page_width * 0.55):
                continue
            cy = (y0 + y1) / 2.0
            above: list[tuple[int, int, SourceCharacter]] = []
            below: list[tuple[int, int, SourceCharacter]] = []
            for li, line in page_lines:
                for ci, c in enumerate(line.characters):
                    if not c.char.strip():
                        continue
                    cx = (c.x0 + c.x1) / 2.0
                    if cx < x0 - 1.5 or cx > x1 + 1.5:
                        continue
                    ccy = (c.y0 + c.y1) / 2.0
                    if abs(ccy - cy) > 12.0:
                        continue
                    if ccy < cy - 0.35:
                        above.append((li, ci, c))
                    elif ccy > cy + 0.35:
                        below.append((li, ci, c))
            if not above or not below:
                continue
            # Pick the nearest source line on each side, then keep *all*
            # characters from that line that lie on that side of the bar.
            # This is important for superscript-like PDF text: in Q8, the
            # numerator `Pγ−1` is one source line, but γ−1 is vertically
            # elevated relative to P. A row-centre filter would incorrectly
            # keep only P and silently lose the rest of the numerator.
            def nearest_source_line(items, side):
                by_line={}
                for li,ci,c in items:
                    by_line.setdefault(li,[]).append((li,ci,c))
                return min(
                    by_line.values(),
                    key=lambda group: abs(((group[0][2].y0+group[0][2].y1)/2.0)-cy),
                )
            above_group = nearest_source_line(above, "above")
            below_group = nearest_source_line(below, "below")
            above_line = above_group[0][0]
            below_line = below_group[0][0]
            above = [(li,ci,c) for li,ci,c in above_group if (c.y0+c.y1)/2.0 < cy + 0.35]
            below = [(li,ci,c) for li,ci,c in below_group if (c.y0+c.y1)/2.0 > cy - 0.35]
            if not above or not below:
                continue
            # Require meaningful x support on the bar; avoid matching a long
            # table/watermark line to unrelated text.
            chars = [c for _, _, c in above + below]
            bx0 = min(c.x0 for c in chars); bx1 = max(c.x1 for c in chars)
            overlap = max(0.0, min(bx1, x1) - max(bx0, x0))
            if overlap / max(1.0, min(bx1-bx0, w)) < 0.55:
                continue
            atoms = [
                MathAtom(li, ci, c.char, (c.x0,c.y0,c.x1,c.y1), 'numerator' if c in [x[2] for x in above] else 'denominator')
                for li, ci, c in above + below
            ]
            bbox = _bbox(atoms + [MathAtom(-1,-1,'',(x0,y0,x1,y1),'fraction_bar')])
            groups.append({
                'page': page,
                'bbox': bbox,
                'source': 'native_character_geometry+pdf_fraction_bar',
                'confidence': 0.98,
                'text': ''.join(a.char for a in atoms),
                'normalized_hint': f"({''.join(c.char for _,_,c in above)})/({''.join(c.char for _,_,c in below)})",
                'atoms': [a.to_dict() for a in atoms],
                'relations': [{
                    'type': 'fraction',
                    'numerator': [[li,ci] for li,ci,_ in above],
                    'denominator': [[li,ci] for li,ci,_ in below],
                    'bar_bbox': [x0,y0,x1,y1],
                }],
            })
    return groups


def build_math_evidence(lines: tuple[SourceLine, ...], drawings_by_page: dict[int, list[list[float]]] | None = None, detect_radical_vinculum: bool = False) -> list[dict]:
    """Build conservative geometry-grounded math observations.

    Important production rule: ordinary adjacent PDF lines are NOT merged into
    one mathematical expression. Cross-line structure is admitted only when a
    structural relation provides evidence (currently an explicit fraction bar).
    This prevents normal left-aligned prose on consecutive lines from becoming
    fake vertical-stack/fraction expressions.
    """
    out: list[dict] = []
    for idx, line in enumerate(lines):
        atoms = _line_atoms(line, idx)
        if not atoms:
            continue
        rel = _relations(atoms)
        hint = _hint(atoms, rel)
        out.append({
            'bbox': _bbox(atoms),
            'source': 'native_character_geometry',
            'confidence': 0.75 if rel else 0.55,
            'text': ''.join(a.char for a in sorted(atoms, key=lambda a: (a.bbox[0], a.bbox[1]))),
            'normalized_hint': hint,
            'atoms': [a.to_dict() for a in atoms],
            'relations': rel,
        })
    # Explicit PDF fraction bars are the only current cross-line grouping rule.
    out.extend(_fraction_groups(lines, drawings_by_page, detect_radical_vinculum=detect_radical_vinculum))
    out.sort(key=lambda r: (min(a.get('bbox',[0,0,0,0])[1] for a in [r]), min(r['bbox'][0], r['bbox'][2])))
    return out
