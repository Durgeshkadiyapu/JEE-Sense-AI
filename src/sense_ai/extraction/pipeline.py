from __future__ import annotations

import hashlib
import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import fitz

from sense_ai.evidence.extractor import extract_pdf
from sense_ai.evidence.persist import persist_evidence

from .anchors import find_question_anchors, select_monotonic_sequence
from .answer_key import extract_answer_key
from .models import QuestionSpan, SourceLine
from sense_ai.domain.math import build_math_evidence
from sense_ai.domain.math.detection import detect_line_formula_regions
from sense_ai.domain.math.targeted_router import build_targeted_routes
from .visual_regions import detect_type3_visual_regions, should_keep_region
from .options import extract_options, infer_option_columns
from .text import extract_lines, normalize_line_text, visual_order

_TYPE_PATTERNS = [
    ("ASSERTION_REASON", re.compile(r"Assertion\s*\(A\).*Reason\s*\(R\)", re.I | re.S)),
    # JEE papers use several variants: "Match the List-I with List-II",
    # "LIST-I LIST-II", and "Match the Compounds (List - I) ... (List - II)".
    # Require evidence of BOTH lists for a MATCH_LIST classification so an
    # ordinary question that merely mentions "List-I" is not retyped.
    ("MATCH_LIST", re.compile(
        r"(?:Match\s+(?:the\s+)?(?:\w+\s+)?(?:\(\s*)?List\s*[-–]?\s*I.*"
        r"List\s*[-–]?\s*II|"
        r"List\s*[-–]?\s*I.*List\s*[-–]?\s*II)",
        re.I | re.S,
    )),
]


def _question_type(text: str, option_count: int) -> str:
    for name, pattern in _TYPE_PATTERNS:
        if pattern.search(text):
            return name
    # Some JEE papers print the two list headers as bare `LIST-I LIST-II`
    # without the word "Match". This is a structural signature of Match List
    # and must be preferred over the generic four-option MCQ fallback.
    if re.search(r"\bLIST\s*[-–]?\s*I\b", text, re.I) and re.search(r"\bLIST\s*[-–]?\s*II\b", text, re.I):
        return "MATCH_LIST"
    if option_count == 4:
        return "MCQ"
    if re.search(r"choose the correct (?:answer|option)|following options|which of the following", text, re.I):
        return "MCQ"
    return "NUMERICAL"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()



def _filter_document_chrome(lines: list[SourceLine], page_heights: dict[int, float]) -> list[SourceLine]:
    """Remove repeated page chrome using document-level evidence.

    The MathonGo PDFs have several header encodings: some pages expose the full
    title as one line while others split it into multiple lines. A page-local
    regex cannot reliably cover both forms. We therefore only remove text that
    is simultaneously (a) near the top/bottom margin and (b) repeated on a
    large fraction of pages. Question content is not removed by this rule.
    """
    page_count = len(page_heights)
    signature_pages: dict[str, set[int]] = {}
    for line in lines:
        h = page_heights[line.page]
        top = line.y0 < min(80.0, h * 0.11)
        bottom = line.y1 > max(h - 95.0, h * 0.86)
        if not (top or bottom):
            continue
        key = normalize_line_text(line.text)
        if not key:
            continue
        signature_pages.setdefault(key, set()).add(line.page)

    threshold = max(2, int(page_count * 0.60 + 0.999))
    repeated = {k for k, pages in signature_pages.items() if len(pages) >= threshold}

    out: list[SourceLine] = []
    for line in lines:
        h = page_heights[line.page]
        top = line.y0 < min(80.0, h * 0.11)
        bottom = line.y1 > max(h - 95.0, h * 0.86)
        key = normalize_line_text(line.text)
        if (top or bottom) and key in repeated:
            continue
        out.append(line)
    return out

def _question_lines(all_lines: list[SourceLine], start: int, end: int) -> tuple[SourceLine, ...]:
    return tuple(all_lines[start:end])


def _is_pre_anchor_math_fragment(line: SourceLine, anchor) -> bool:
    """Identify a tiny math fragment visually attached to the next Q anchor.

    Some PDFs place superscripts/subscripts or a trailing math glyph slightly
    above the baseline of the question anchor. The visual sorter can therefore
    place that glyph immediately before the anchor in the global line stream.
    It belongs to the next question, but must not become part of the previous
    question. Only short, non-anchor objects that vertically overlap the next
    anchor and begin at/after the anchor's right edge are eligible.
    """
    text = (line.text or "").strip()
    if not text or re.match(r"^\s*Q\s*\d{1,3}\s*\.", line.text):
        return False
    if len(text) > 12:
        return False
    vertical_overlap = line.y0 < anchor.y1 and line.y1 > anchor.y0
    if not vertical_overlap:
        return False
    if line.x0 < anchor.x1 - 2.0:
        return False
    # Restrict this repair to math-like short objects; ordinary prose/options
    # should remain governed by the immutable anchor boundary.
    return bool(re.search(r"[\d\-+=/√¯\^_]|[A-Za-z]", text))


def _span_from_anchors(all_lines: list[SourceLine], anchors) -> list[QuestionSpan]:
    """Build non-overlapping question spans with immutable Qn boundaries.

    A narrow PDF-layout repair handles a specific failure mode of the visual
    sorter: a single short superscript/subscript-like object can be placed
    immediately before the next Qn anchor because its vertical extent sits
    slightly above the anchor baseline. When that exact adjacency is present,
    the object is explicitly reassigned to the next question and placed after
    its anchor. No broader pre-anchor backtracking is performed.
    """
    starts = [anchor.line_index for anchor in anchors]
    out: list[QuestionSpan] = []
    pending_by_question: dict[int, list[SourceLine]] = {}

    for i, anchor in enumerate(anchors):
        start = starts[i]
        end = starts[i + 1] if i + 1 < len(anchors) else len(all_lines)
        if i + 1 == len(anchors):
            for j in range(start + 1, len(all_lines)):
                if all_lines[j].page > anchor.page:
                    end = j
                    break

        lines = list(_question_lines(all_lines, start, end))

        pending = pending_by_question.pop(i, [])
        if pending and lines:
            lines = [lines[0], *pending, *lines[1:]]

        if i + 1 < len(anchors) and lines:
            next_anchor = anchors[i + 1]
            # Only inspect the one line immediately preceding the next anchor.
            # This avoids stealing legitimate previous-question continuation
            # text while catching the observed Type3/math-glyph layout defect.
            candidate = lines[-1]
            if (
                next_anchor.page > anchor.page
                and candidate.page == next_anchor.page
                and _is_pre_anchor_math_fragment(candidate, next_anchor)
            ):
                lines.pop()
                pending_by_question[i + 1] = [candidate]

        end_page = lines[-1].page if lines else anchor.page
        out.append(QuestionSpan(anchor.number, anchor.page, end_page, tuple(lines), anchor))
    return out


def _extend_visual_only_continuations(spans, anchors, page_visuals):
    """Extend a question onto the next page when semantic visual evidence appears before the next anchor.

    This handles a real MathonGo pattern: the prose stem ends at the bottom of
    page N, while its diagram is rendered at the top of page N+1 immediately
    before question N+1. The native text stream has no line for the diagram, so
    anchor slicing alone would incorrectly end the question on page N.
    """
    out = []
    for i, span in enumerate(spans):
        end_page = span.end_page
        if i < len(spans) - 1:
            next_anchor = anchors[i + 1]
            if next_anchor.page > end_page:
                page_data = page_visuals[next_anchor.page - 1]
                cutoff = next_anchor.y0
                candidates = []
                for image in page_data.get("images", []):
                    b = image["bbox"]
                    w, h = b[2] - b[0], b[3] - b[1]
                    if b[3] <= cutoff and w >= 35.0 and h >= 25.0 and b[1] >= 55.0:
                        candidates.append(b)
                if candidates:
                    end_page = next_anchor.page
        if end_page != span.end_page:
            span = QuestionSpan(span.number, span.start_page, end_page, span.lines, span.anchor)
        out.append(span)
    return out


def _body_text(lines: tuple[SourceLine, ...], page_visuals=None, options=None) -> str:
    """Build prose text while excluding text objects physically inside figures.

    Some MathonGo pages expose diagram labels (m, O, l, A, B, C, v₀, etc.) as
    separate PDF text objects even though those labels are visually part of an
    embedded figure. Keeping them in the prose stem duplicates the visual and
    makes the extracted question less source-faithful. Raw source_lines still
    preserve every character, while canonical prose excludes only text whose
    line centre lies inside a substantial embedded-image bbox.
    """
    out = []
    # Exact option ownership is character-level. This is essential because a
    # single PDF line may contain `(1) ... (2) ...`; removing the whole line
    # would destroy legitimate stem content.
    option_owned = set()
    option_markers = set()
    for opt in (options or []):
        for span in getattr(opt, 'char_spans', ()):
            if len(span) != 3:
                continue
            li, start, end = map(int, span)
            for ci in range(max(0, start), max(0, end)):
                option_owned.add((li, ci))
            if start >= 3 and 0 <= li < len(lines):
                token = ''.join(c.char for c in lines[li].characters[max(0, start-3):start])
                if re.fullmatch(r'\([1-4]\)', token):
                    option_markers.update((li, ci) for ci in range(start-3, start))
    for li, line in enumerate(lines):
        if not line.text.strip():
            continue
        if line.characters and (option_owned or option_markers):
            visible_chars = [c.char for ci, c in enumerate(line.characters) if (li, ci) not in option_owned and (li, ci) not in option_markers]
            line_text = ''.join(visible_chars).strip()
        else:
            line_text = line.text
        if getattr(line, 'type3_char_count', 0) == len(line.characters) and re.fullmatch(r'cList\s*[−-]\s*II', line_text):
            line_text = line_text[1:]
        if not line_text:
            continue
        keep = True
        if page_visuals is not None and not re.match(r"^\s*Q\s*\d{1,3}\s*\.", line.text):
            cx = (line.x0 + line.x1) / 2.0
            cy = (line.y0 + line.y1) / 2.0
            for image in page_visuals[line.page - 1].get("images", []):
                b = image["bbox"]
                iw, ih = b[2] - b[0], b[3] - b[1]
                if iw < 35.0 or ih < 25.0:
                    continue
                inside = b[0] <= cx <= b[2] and b[1] <= cy <= b[3]
                # Diagram labels are sometimes positioned just outside the
                # raster image bbox (for example O/l/v0 around a pendulum).
                # Only suppress short label-like text in a narrow halo around
                # a substantial figure; normal prose remains untouched.
                short_label = len(line.text.strip()) <= 3 and not re.search(r"[.!?,;:]", line.text)
                near_vertical = b[1] - 45.0 <= cy <= b[3] + 45.0
                horizontal_overlap = line.x1 >= b[0] - 300.0 and line.x0 <= b[2] + 300.0
                if inside or (short_label and near_vertical and horizontal_overlap):
                    # Preserve the label's content and position in canonical
                    # text, but make its visual provenance explicit instead of
                    # silently promoting a diagram annotation to ordinary prose.
                    out.append(f"[{line_text}]")
                    keep = False
                    break
        if keep:
            out.append(line_text)
    return "\n".join(out)


def _assign_visual_option_assets(options, image_refs):
    """Attach PDF image evidence to visual-only options using conservative layout ownership.

    This never OCRs or rewrites option text. When every option is native-text empty,
    the option images are the final four image assets in the question visual span.
    Extra earlier assets are retained as question-level visual evidence (typically a
    reaction/diagram stem). The fixed four-option layout is mapped in PDF reading order.
    """
    if not options or not all(opt.visual_only for opt in options):
        return options
    if len(image_refs) < 4:
        return options
    option_images = image_refs[-4:]
    labels = ("1", "2", "3", "4")
    patched = []
    for opt, label, image in zip(options, labels, option_images):
        asset = {
            "page": int(image.get("page")),
            "xref": int(image.get("xref")),
            "bbox": list(image.get("bbox", [])),
            "width": int(image.get("width", 0)),
            "height": int(image.get("height", 0)),
            "ownership": "visual_option_layout",
        }
        patched.append(replace(opt, visual_assets=(asset,)))
    return tuple(patched)


def _visual_refs(page_visuals, q: QuestionSpan, next_anchor, body_text: str, option_bboxes=None, allow_option_visual: bool = False) -> tuple[list[dict[str, Any]], dict[str, int]]:
    images: list[dict[str, Any]] = []
    regions: list[dict[str, Any]] = []
    drawing_count = 0
    for page_no in range(q.start_page, q.end_page + 1):
        page_data = page_visuals[page_no - 1]
        if page_no == q.start_page:
            start_lines = [line.y0 for line in q.lines if line.page == page_no]
            top = min(start_lines) if start_lines else q.anchor.y0
        else:
            top = 0.0
        bottom = page_data["height"]
        if next_anchor is not None and page_no == next_anchor.page:
            bottom = next_anchor.y0
        if bottom <= top:
            continue

        def intersects(rect) -> bool:
            # On the page containing the next question anchor, an image/visual
            # can straddle the anchor by a few points because its bbox includes
            # transparent padding. Use its center to decide ownership instead
            # of top-edge intersection; this prevents Q39 from stealing Q40's
            # reaction image in the forensic corpus.
            cy = (rect[1] + rect[3]) / 2.0
            if next_anchor is not None and page_no == next_anchor.page:
                if page_no == q.start_page:
                    return top <= cy < bottom
                return cy < bottom
            return rect[3] > top and rect[1] < bottom

        for item in page_data["images"]:
            if intersects(item["bbox"]):
                images.append(item)
        for rect in page_data["drawings"]:
            if intersects(rect):
                drawing_count += 1
        # Type3 geometry stays forensic-only. It is deliberately not used for
        # semantic visual ownership or cross-page continuation; Type3 is heavily
        # used for ordinary JEE mathematics and is not proof of a diagram.
    return images, {
        "embedded_images": len(images),
        "intersecting_drawings": drawing_count,
        "visual_region_count": len(regions),
    }, regions



def _has_unbalanced_delimiters(text: str) -> bool:
    # Count delimiter families independently. Interval notation legitimately
    # mixes square and round delimiters, e.g. ``[0, ∞)``; a single LIFO stack
    # would incorrectly classify that as malformed. Prefix checks still catch
    # an orphan closing delimiter.
    # Strip ordinary interval notation before checking square/round pairs.
    # JEE options routinely use [a,b), (a,b], etc.
    cleaned = re.sub(r"\[[^()\[\]\n]{0,120}\)", "", text)
    cleaned = re.sub(r"\([^()\[\]\n]{0,120}\]", "", cleaned)
    for opening, closing in (("(", ")"), ("[", "]"), ("{", "}")):
        depth = 0
        for char in cleaned:
            if char == opening:
                depth += 1
            elif char == closing:
                depth -= 1
                if depth < 0:
                    return True
        if depth != 0:
            return True
    return False


def _quality_flags(q: QuestionSpan, options, visual_images=None, visual_regions=None) -> list[str]:
    flags: list[str] = []
    source_texts = [line.text.strip() for line in q.lines if line.text.strip()]

    # Delimiters frequently split across PDF text lines. A line-local check
    # therefore produces false positives for ordinary expressions, matrices,
    # and closing condition parentheses. Flag only when the complete question
    # source remains structurally unbalanced after reassembly.
    source_text = " ".join(source_texts)
    if _has_unbalanced_delimiters(source_text):
        flags.append("SOURCE_TEXT_FRAGMENT")

    # Apply the same rule to each option, including square/curly brackets.
    # This preserves genuine malformed source such as an unmatched parenthesis
    # while avoiding false positives for interval notation like [0, ∞).
    for option in options:
        if _has_unbalanced_delimiters(option.text):
            flags.append("OPTION_TEXT_FRAGMENT")
            break
    if options and all(option.visual_only for option in options):
        flags.append("VISUAL_ONLY_OPTIONS")
    if re.search(r"\b(as shown(?: in (?:the )?figure)?|shown (?:in|below) (?:the )?figure|given (?:in|below) (?:the )?figure|diagram (?:shown|given) (?:below|above)?)\b", "\n".join(source_texts), re.I):
        if not visual_images and not visual_regions:
            flags.append("VISUAL_CUE_WITHOUT_ASSET")
    return sorted(set(flags))

def _build_option_math_structures(options, math_evidence):
    """Build exact option-owned mathematical structures without mutating option text.

    Only evidence with explicit fraction relations is admitted. Ownership is
    inferred from exact option character spans; an evidence item is accepted
    for one option only when every owned atom belongs to that option or all
    unowned atoms can be assigned to the same option without conflict.
    """
    out = {str(opt.label): [] for opt in options}
    ownership = {}
    for oi, opt in enumerate(options):
        for li, start, end in opt.char_spans:
            for ci in range(start, end):
                ownership.setdefault((li, ci), set()).add(oi)

    for ev in math_evidence:
        relations = ev.get("relations", [])
        for rel in relations:
            if rel.get("type") != "fraction":
                continue
            atoms = [tuple(x) for x in rel.get("numerator", []) + rel.get("denominator", [])]
            if not atoms:
                continue
            owners = set()
            conflict = False
            for key in atoms:
                if key in ownership:
                    if len(ownership[key]) != 1:
                        conflict = True
                        break
                    owners.add(next(iter(ownership[key])))
            if conflict or len(owners) != 1:
                continue
            oi = next(iter(owners))
            opt = options[oi]
            def chars(keys):
                wanted = {tuple(x) for x in keys}
                vals=[]
                for li,ci in wanted:
                    if 0 <= li < len(opt.char_spans) + len(options) + 100000:
                        pass
                # Evidence atoms already carry exact line/character coordinates;
                # locate the characters through option spans' owning lines.
                for line_key, char_key in sorted(wanted):
                    # Recover from the evidence atom itself below instead of
                    # relying on option-local line indexing.
                    for atom in ev.get("atoms", []):
                        if (int(atom.get("line_index", -1)), int(atom.get("char_index", -1))) == (line_key, char_key):
                            vals.append(atom.get("char", ""))
                            break
                return "".join(vals)
            numerator = chars(rel.get("numerator", []))
            denominator = chars(rel.get("denominator", []))
            if not numerator or not denominator:
                continue
            out[str(opt.label)].append({
                "type": "fraction",
                "numerator": numerator,
                "denominator": denominator,
                "normalized": f"({numerator})/({denominator})",
                "page": ev.get("page"),
                "bbox": ev.get("bbox"),
                "confidence": ev.get("confidence", 0.0),
                "source": ev.get("source"),
            })
    return out

def _record(q: QuestionSpan, page_visuals, next_anchor, option_columns, visual_provider=None) -> dict[str, Any]:
    drawings_by_page = {}
    for line in q.lines:
        if 1 <= line.page <= len(page_visuals):
            drawings_by_page.setdefault(line.page, page_visuals[line.page - 1].get('drawings', []))
    math_evidence = build_math_evidence(q.lines, drawings_by_page, detect_radical_vinculum=False)
    math_structure_shadow = build_math_evidence(q.lines, drawings_by_page, detect_radical_vinculum=True)
    options, option_start = extract_options(q.lines, option_columns)

    # Option markers are layout tokens, not mathematical evidence. Math
    # detection runs before option ownership is known, so sanitize marker
    # characters here before fraction ownership/reconstruction consumes the
    # evidence. This prevents a marker such as `(4)` from becoming the
    # denominator of a real `v/2` option.
    marker_keys=set()
    # Standalone option-marker lines may not be included in the persisted
    # option spans (some PDFs expose `(4)` as its own text object). They are
    # still unambiguously layout markers and must be excluded from math seeds.
    for li,line in enumerate(q.lines):
        if re.fullmatch(r'\s*\([1-4]\)\s*', ''.join(c.char for c in line.characters)):
            marker_keys.update((li,ci) for ci,c in enumerate(line.characters) if c.char.strip())
    for opt in options:
        label=str(opt.label)
        for li,start,end in opt.char_spans:
            if not (0 <= li < len(q.lines)): continue
            chars=q.lines[li].characters
            line_text=''.join(c.char for c in chars)
            marker=f'({label})'
            pos=line_text.find(marker)
            if pos >= 0 and start <= pos+len(marker) and end >= pos:
                marker_keys.update((li,ci) for ci in range(pos,pos+len(marker)))
            if line_text.strip() in {label, marker}:
                marker_keys.update((li,ci) for ci,c in enumerate(chars) if c.char.strip())
            if start >= 3:
                token=''.join(c.char for c in chars[start-3:start])
                if token == marker:
                    marker_keys.update((li,ci) for ci in range(start-3,start))

    if marker_keys:
        sanitized=[]
        for item in math_evidence:
            atoms=[a for a in item.get('atoms',[]) if (int(a['line_index']),int(a['char_index'])) not in marker_keys]
            if not atoms:
                continue
            atom_keys={(int(a['line_index']),int(a['char_index'])) for a in atoms}
            relations=[]
            valid_fraction=False
            for rel in item.get('relations',[]):
                typ=rel.get('type')
                if typ == 'fraction':
                    num=[x for x in rel.get('numerator',[]) if tuple(x) in atom_keys]
                    den=[x for x in rel.get('denominator',[]) if tuple(x) in atom_keys]
                    if num and den:
                        relations.append({**rel,'numerator':num,'denominator':den})
                        valid_fraction=True
                elif typ in {'superscript','subscript'}:
                    children=[x for x in rel.get('children',[]) if tuple(x) in atom_keys]
                    base_children=[x for x in rel.get('base_children',[]) if tuple(x) in atom_keys]
                    if children and base_children:
                        relations.append({**rel,'children':children,'base_children':base_children})
                else:
                    relations.append(rel)
            # A fraction whose numerator/denominator became incomplete after
            # marker removal is not a valid structural observation. Keep the
            # ordinary native evidence instead of inventing a repaired formula.
            had_fraction=any(r.get('type')=='fraction' for r in item.get('relations',[]))
            if had_fraction and not valid_fraction:
                continue
            xs=[float(a['bbox'][0]) for a in atoms]+[float(a['bbox'][2]) for a in atoms]
            ys=[float(a['bbox'][1]) for a in atoms]+[float(a['bbox'][3]) for a in atoms]
            text=''.join(a.get('char','') for a in sorted(atoms,key=lambda a:(float(a['bbox'][0]),float(a['bbox'][1]))))
            normalized=item.get('normalized_hint')
            if had_fraction and valid_fraction:
                f=next(r for r in relations if r.get('type')=='fraction')
                def _chars(keys):
                    vals=[a.get('char','') for a in atoms if (int(a['line_index']),int(a['char_index'])) in {tuple(x) for x in keys}]
                    return ''.join(vals)
                normalized=f"({_chars(f['numerator'])})/({_chars(f['denominator'])})"
            sanitized.append({**item,'bbox':[min(xs),min(ys),max(xs),max(ys)],'text':text,'normalized_hint':normalized,'atoms':atoms,'relations':relations})
        math_evidence=sanitized

    # A PDF-stacked fraction can place its numerator on a detached line above
    # the option marker while the denominator sits on the marker's continuation
    # line. The ordinary line/marker extractor correctly owns the denominator
    # but may leave the numerator in the stem. Use the fraction's own character
    # provenance as a high-confidence ownership bridge: if any fraction atom is
    # already owned by exactly one option, attach the remaining atoms to that
    # same option. If ownership is ambiguous, preserve the ambiguity rather than
    # guessing.
    def _fraction_atoms(item):
        atoms=[]
        for rel in item.get("relations",[]):
            if rel.get("type") != "fraction":
                continue
            atoms.extend(tuple(x) for x in rel.get("numerator",[]))
            atoms.extend(tuple(x) for x in rel.get("denominator",[]))
        return atoms

    if options:
        ownership={}
        for oi,opt in enumerate(options):
            for li,start,end in opt.char_spans:
                for ci in range(start,end):
                    ownership.setdefault((li,ci),set()).add(oi)
        patched=[]
        for oi,opt in enumerate(options):
            spans=list(opt.char_spans)
            span_set={(li,ci) for li,start,end in spans for ci in range(start,end)}
            for item in math_evidence:
                atoms=_fraction_atoms(item)
                if not atoms:
                    continue
                owners={next(iter(ownership[key])) for key in atoms if key in ownership and len(ownership[key])==1}
                if len(owners) != 1 or oi not in owners:
                    continue
                # Only bridge atoms that are currently unowned. Never steal a
                # character already assigned to another option.
                conflict=any(key in ownership and oi not in ownership[key] for key in atoms)
                if conflict:
                    continue
                for li,ci in atoms:
                    if (li,ci) in span_set:
                        continue
                    if not (0 <= li < len(q.lines)):
                        continue
                    line_chars=q.lines[li].characters
                    if not (0 <= ci < len(line_chars)):
                        continue
                    spans.append((li,ci,ci+1)); span_set.add((li,ci))
                    ownership.setdefault((li,ci),set()).add(oi)
            # Collapse contiguous per-line character spans for a stable schema.
            grouped={}
            for li,start,end in spans:
                grouped.setdefault(li,[]).append((start,end))
            compact=[]
            for li,ranges in grouped.items():
                for start,end in sorted(ranges):
                    if compact and compact[-1][0]==li and start <= compact[-1][2]:
                        compact[-1]=(li,compact[-1][1],max(compact[-1][2],end))
                    else:
                        compact.append((li,start,end))
            line_indices=tuple(sorted({li for li,_,_ in compact}))
            pages=tuple(sorted({q.lines[li].page for li in line_indices}))
            patched.append(replace(opt,char_spans=tuple(compact),line_indices=line_indices,pages=pages))
        options=patched
    # REV27-10: preserve a separate semantic math representation for options.
    # The canonical option text remains source-faithful and is never overwritten.
    # When a high-confidence PDF fraction spans detached numerator/denominator
    # lines, expose its exact structured form to downstream verification and
    # consumers. This addresses the known stacked-fraction failure mode without
    # corrupting raw/canonical evidence.
    option_math = _build_option_math_structures(options, math_evidence)

    body = _body_text(q.lines, page_visuals, options)
    option_bboxes = []
    for opt in options:
        boxes = [
            [line.x0, line.y0, line.x1, line.y1]
            for idx, line in enumerate(q.lines)
            if idx in set(opt.line_indices)
        ]
        if boxes:
            option_bboxes.append([min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)])
    image_refs, visual_counts, visual_regions = _visual_refs(page_visuals, q, next_anchor, body, option_bboxes, bool(options and all(o.visual_only for o in options)))
    options = list(_assign_visual_option_assets(options, image_refs))
    quality_flags = _quality_flags(q, options, image_refs, visual_regions)
    formula_regions = []
    for line_index, line in enumerate(q.lines):
        formula_regions.extend(r.to_dict() for r in detect_line_formula_regions(line, line.page, line_index))
    for evidence_index,r in enumerate(math_evidence):
        if r.get("source") == "native_character_geometry+pdf_fraction_bar":
            formula_regions.append({
                "page": r.get("page", q.start_page),
                "bbox": list(r["bbox"]),
                "source": r["source"],
                "evidence_ids": [f"formula:{evidence_index}"],
                "text": r.get("text", ""),
                "normalized_hint": r.get("normalized_hint"),
                "score": float(r.get("confidence", 0.98)),
                "reasons": ["explicit_fraction_bar", "cross_line_geometry"],
            })
    targeted_formula_routes = build_targeted_routes(formula_regions)
    targeted_formula_routes = tuple(list(targeted_formula_routes) + [
        r for r in build_targeted_routes(math_structure_shadow)
        if r not in targeted_formula_routes
    ])
    visual_observation = visual_provider(q, quality_flags) if visual_provider is not None and quality_flags else None
    return {
        "question_number": q.number,
        "start_page": q.start_page,
        "end_page": q.end_page,
        "cross_page": q.start_page != q.end_page,
        "type": _question_type(body, len(options)),
        "text": body,
        "options": [x.to_dict() for x in options],
        "option_math": option_math,
        "option_start_line_index": option_start,
        "visual": {**visual_counts, "images": image_refs, "regions": visual_regions},
        "source_lines": [x.to_dict() for x in q.lines],
        "anchor": q.anchor.to_dict(),
        "quality": {"status": "REVIEW" if quality_flags else "CLEAN", "flags": quality_flags},
        "math_evidence": math_evidence,
        "math_structure_shadow": math_structure_shadow,
        "formula_regions": formula_regions,
        "targeted_formula_routes": [r.to_dict() for r in targeted_formula_routes],
        "visual_observation": visual_observation,
        "provenance": {"method": "native_pdf_text+geometry", "evidence_preserved": True, "derived_math_is_observation": True, "formula_detection": "native_character_geometry_local_window"},
    }


def extract_document(pdf_path: Path, out_dir: Path, write_evidence: bool = True, visual_fallback: bool = False) -> dict[str, Any]:
    pdf_path = pdf_path.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    with fitz.open(pdf_path) as doc:
        all_lines: list[SourceLine] = []
        page_visuals: list[dict[str, Any]] = []
        page_heights = {page.number + 1: float(page.rect.height) for page in doc}
        for page in doc:
            all_lines.extend(extract_lines(page, filter_chrome=False))
            page_images: list[dict[str, Any]] = []
            for item in page.get_image_info(xrefs=True):
                rects = page.get_image_rects(item["xref"]) if item.get("xref") else []
                rect = rects[0] if rects else None
                if rect is not None:
                    page_images.append({
                        "page": page.number + 1,
                        "xref": int(item["xref"]) if item.get("xref") else None,
                        "bbox": [float(v) for v in rect],
                        "width": item.get("width"),
                        "height": item.get("height"),
                    })
            page_drawings = []
            for drawing in page.get_drawings():
                rect = drawing.get("rect")
                if rect is not None:
                    page_drawings.append([float(v) for v in rect])
            page_visuals.append({"height": float(page.rect.height), "images": page_images, "drawings": page_drawings, "type3_regions": detect_type3_visual_regions(page)})
        all_lines = _filter_document_chrome(all_lines, page_heights)
        # Anchor indices must refer to the same ordering used for span slicing.
        # PyMuPDF native object order can place equation text before the prose
        # anchor it visually belongs to, so perform question segmentation on
        # page-local visual order rather than native extraction order.
        ordered_lines = visual_order(all_lines)
        raw_anchors = find_question_anchors(ordered_lines)
        anchors = select_monotonic_sequence(raw_anchors)
        spans = _span_from_anchors(ordered_lines, anchors)
        spans = _extend_visual_only_continuations(spans, anchors, page_visuals)
        option_columns = infer_option_columns(ordered_lines)
        visual_provider = None
        if visual_fallback:
            from .visual_fallback import run_tesseract_fallback

            def visual_provider(q, _flags):
                lines = [line for line in q.lines if line.page == q.start_page]
                if not lines:
                    return None
                bbox = [
                    min(line.x0 for line in lines) - 4.0,
                    min(line.y0 for line in lines) - 4.0,
                    max(line.x1 for line in lines) + 4.0,
                    max(line.y1 for line in lines) + 4.0,
                ]
                try:
                    return run_tesseract_fallback(pdf_path, q.start_page, bbox)
                except Exception as exc:
                    return {
                        "provider": "tesseract-targeted",
                        "status": "UNAVAILABLE",
                        "error": type(exc).__name__,
                        "source_preserved": True,
                    }

        questions = [
            _record(q, page_visuals, anchors[i + 1] if i + 1 < len(anchors) else None, option_columns, visual_provider)
            for i, q in enumerate(spans)
        ]
        page_count = len(doc)
        answer_key = extract_answer_key(doc, (anchors[-1].page + 1) if anchors else 1, len(questions))

    evidence_path = None
    if write_evidence:
        evidence = extract_pdf(pdf_path)
        evidence_path = out_dir / "evidence.json"
        persist_evidence(evidence_path, _sha256(pdf_path), pdf_path.name, evidence)

    result = {
        "schema_version": "extraction-1.1",
        "source": {"filename": pdf_path.name, "sha256": _sha256(pdf_path), "pages": page_count},
        "extraction": {
            "question_count": len(questions),
            "anchor_count_raw": len(raw_anchors),
            "anchor_count_selected": len(anchors),
            "ordering": "page_then_visual_baseline_x",
            "global_column_detector": False,
            "rationale": "Question anchors and baseline-aware local visual ordering are more stable for this JEE page family than raw PDF object order or a global column split.",
        },
        "questions": questions,
        "answer_key": answer_key,
    }
    (out_dir / "questions.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out_dir / "questions.jsonl").open("w", encoding="utf-8") as f:
        for q in questions:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    return {**result, "evidence_path": str(evidence_path) if evidence_path else None}
