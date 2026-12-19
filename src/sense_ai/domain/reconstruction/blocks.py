from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any
import re


def _center(c): return ((c['x0']+c['x1'])/2.0,(c['y0']+c['y1'])/2.0)
def _inside(c,b,pad=0.8):
    x,y=_center(c); return b[0]-pad<=x<=b[2]+pad and b[1]-pad<=y<=b[3]+pad

def _bbox(chars):
    return [min(c['x0'] for c in chars),min(c['y0'] for c in chars),max(c['x1'] for c in chars),max(c['y1'] for c in chars)]

@dataclass(frozen=True)
class ContentBlock:
    kind: str
    page: int
    bbox: tuple[float,float,float,float]
    text: str
    source: str
    line_indices: tuple[int,...]=()
    evidence_refs: tuple[str,...]=()
    scope: str = 'stem'
    char_indices: tuple[tuple[int,int], ...] = ()
    def to_dict(self): return asdict(self)


def _visual_rows(chars, tolerance=2.0, gap_threshold=7.0):
    rows=[]; centers=[]
    for c in sorted(chars,key=lambda z:(((z['y0']+z['y1'])/2),z['x0'])):
        cy=(c['y0']+c['y1'])/2
        cand=[(abs(cy-r),i) for i,r in enumerate(centers) if abs(cy-r)<=tolerance]
        if cand:
            _,i=min(cand); rows[i].append(c); centers[i]=sum((x['y0']+x['y1'])/2 for x in rows[i])/len(rows[i])
        else: rows.append([c]); centers.append(cy)
    out=[]
    for _,r in sorted(zip(centers,rows),key=lambda z:z[0]):
        ordered=sorted(r,key=lambda z:z['x0'])
        chunks=[]; chunk=[]; last_nonspace=None
        for c in ordered:
            if c.get('char','').strip():
                if chunk and last_nonspace is not None and c['x0']-last_nonspace['x1'] > gap_threshold:
                    chunks.append(chunk); chunk=[]
                chunk.append(c); last_nonspace=c
            else:
                chunk.append(c)
        if chunk:
            chunks.append(chunk)
        out.extend(chunks)
    return out


def _row_order(blocks, tolerance=4.0):
    """Order blocks by page, then visual rows, then x.

    Page is a hard primary key. A cross-page question can legitimately have a
    continuation at the top of the next page; sorting globally by y would move
    that continuation before the bottom of the previous page.
    """
    by_page = {}
    for b in blocks:
        by_page.setdefault(b.page, []).append(b)
    ordered = []
    for page in sorted(by_page):
        page_blocks = by_page[page]
        rows=[]; centers=[]; bands=[]
        for b in sorted(page_blocks,key=lambda x:((x.bbox[1]+x.bbox[3])/2,x.bbox[0])):
            cy=(b.bbox[1]+b.bbox[3])/2
            cand=[]
            for i,(lo,hi) in enumerate(bands):
                overlap=max(0.0,min(hi,b.bbox[3])-max(lo,b.bbox[1]))
                if overlap>0 or abs(cy-centers[i])<=tolerance:
                    cand.append((abs(cy-centers[i]),i))
            if cand:
                _,i=min(cand); rows[i].append(b); bands[i]=(min(bands[i][0],b.bbox[1]),max(bands[i][1],b.bbox[3])); centers[i]=sum((x.bbox[1]+x.bbox[3])/2 for x in rows[i])/len(rows[i])
            else:
                rows.append([b]); centers.append(cy); bands.append((b.bbox[1],b.bbox[3]))
        for _,row in sorted(zip(centers,rows),key=lambda z:z[0]):
            ordered.extend(sorted(row,key=lambda b:(b.bbox[0],0 if b.kind=='text' else 1)))
    return ordered


def _option_owned_chars(q: dict[str,Any]) -> dict[str, dict[int,set[int]]]:
    """Return exact per-option character ownership from marker-bearing lines.

    The older reconstruction keyed ownership only by line index. That is not
    lossless when a PDF line contains `(1) ... (2) ...`. The extractor now
    persists exact character spans; reconstruction consumes those spans here.
    """
    lines=q.get('source_lines',[])
    out={str(o['label']):{} for o in q.get('options',[])}
    for o in q.get('options',[]):
        label=str(o['label'])
        for item in o.get('char_spans',[]):
            if len(item)!=3: continue
            li,start,end=map(int,item)
            if 0<=li<len(lines):
                out[label].setdefault(li,set()).update(range(max(0,start),min(end,len(lines[li].get('characters',[])))))
    return out


def _marker_owned_chars(q: dict[str,Any]) -> dict[int,set[int]]:
    """Characters occupied by selected option markers themselves.

    Markers can be inline `(1)` or stored as a standalone line containing
    `1`, `(1)`, etc. Standalone marker glyphs must never enter option math
    evidence, otherwise a fraction such as `v/2` can be reconstructed as
    `v/4` because the `(4)` option marker is geometrically adjacent.
    """
    lines=q.get('source_lines',[]); owned={}
    for o in q.get('options',[]):
        label=str(o.get('label'))
        for item in o.get('char_spans',[]):
            if len(item)!=3: continue
            li,start,end=map(int,item)
            if not (0<=li<len(lines)): continue
            chars=lines[li].get('characters',[])
            # Inline marker immediately preceding the owned span.
            if start>=3:
                token=''.join(c.get('char','') for c in chars[start-3:start])
                if re.fullmatch(r'\([1-4]\)',token):
                    owned.setdefault(li,set()).update(range(start-3,start))
            # Inline marker at the beginning of a span, e.g. `(4) v`.
            marker=f'({label})'
            line_chars=''.join(c.get('char','') for c in chars)
            pos=line_chars.find(marker)
            if pos >= 0:
                marker_end=pos+len(marker)
                span_lo,span_hi=max(0,start),min(end,len(chars))
                if span_lo <= marker_end and span_hi >= pos:
                    owned.setdefault(li,set()).update(range(pos,marker_end))
            # Standalone marker line explicitly referenced by the option.
            line_text=line_chars.strip()
            if line_text in {label, marker} and end <= len(chars):
                owned.setdefault(li,set()).update(i for i,c in enumerate(chars) if c.get('char','').strip())
    return owned


def build_blocks(q: dict[str,Any], scope_label: str = 'stem') -> list[ContentBlock]:
    formula=sorted(q.get('formula_regions',[]), key=lambda r: (0 if 'pdf_fraction_bar' in str(r.get('source','')) else 1, float(r.get('bbox',[0,0,0,0])[1]), float(r.get('bbox',[0,0,0,0])[0])))
    lines=q.get('source_lines',[]); blocks=[]
    option_chars=_option_owned_chars(q)
    marker_chars=_marker_owned_chars(q)

    def allowed(li, ci):
        if scope_label == 'stem':
            for chars in option_chars.values():
                if ci in chars.get(li,set()): return False
            if ci in marker_chars.get(li,set()): return False
            return True
        return ci in option_chars.get(str(scope_label),{}).get(li,set()) and ci not in marker_chars.get(li,set())

    for li,line in enumerate(lines):
        chars=line.get('characters',[])
        if not chars: continue
        scoped=[(ci,c) for ci,c in enumerate(chars) if allowed(li,ci)]
        if not scoped: continue
        used=set()
        for fi,r in enumerate(formula):
            if r.get('line') is not None and int(r['line']) != li: continue
            # Cross-line fraction regions carry exact math-evidence references.
            # An option may only consume such a region when the evidence itself
            # intersects that option's owned characters. Geometry alone is not
            # sufficient because vertically adjacent options can overlap the
            # same fraction bbox (e.g. Q4 options 2 and 4).
            if scope_label != 'stem' and r.get('source') == 'native_character_geometry+pdf_fraction_bar':
                refs=r.get('evidence_ids') or []
                if refs:
                    allowed_ref=False
                    for ref in refs:
                        try: idx=int(str(ref).split(':',1)[1])
                        except (ValueError,IndexError): continue
                        if 0 <= idx < len(q.get('math_evidence',[])):
                            atoms=q['math_evidence'][idx].get('atoms',[])
                            owned=set()
                            for spans in option_chars.get(str(scope_label),{}).items():
                                oli,ocis=spans
                                owned.update((int(oli),int(ci)) for ci in ocis)
                            if any((int(a['line_index']),int(a['char_index'])) in owned for a in atoms):
                                allowed_ref=True; break
                    if not allowed_ref:
                        continue
            b=tuple(r['bbox']); assigned=[]
            for ci,c in scoped:
                if ci in used: continue
                if _inside(c,b): assigned.append((ci,c))
            if assigned:
                for ci,c in assigned: used.add(ci)
                cc=[c for _,c in assigned]
                blocks.append(ContentBlock('math',line['page'],tuple(_bbox(cc)),''.join(c['char'] for c in cc),'native_character_geometry',(li,),(f'formula:{fi}',),scope_label,tuple((li,ci) for ci,_ in assigned)))
        remaining=[c for ci,c in scoped if ci not in used]
        for row in _visual_rows(remaining):
            text=''.join(c['char'] for c in row).strip()
            if text:
                # Recover exact indices for this visual row from object identity.
                row_ids={id(c) for c in row}
                index_by_id={id(c):ci for ci,c in scoped}
                row_indices=tuple((li,index_by_id[id(c)]) for c in row)
                blocks.append(ContentBlock('text',line['page'],tuple(_bbox(row)),text,'native_character_geometry',(li,),(),scope_label,row_indices))
    blocks=_row_order(blocks)

    # Collapse cross-line PDF fraction evidence into one structural math block.
    # The raw characters remain in `char_indices`; only the block presentation
    # uses the geometry-derived normalized hint. This is deliberately limited to
    # explicit fraction-bar evidence and therefore does not invent a fraction
    # from ordinary adjacent lines.
    fraction_regions=[r for r in formula if r.get("source")=="native_character_geometry+pdf_fraction_bar" and r.get("normalized_hint")]
    consumed=set()
    fraction_blocks=[]
    for fi,r in enumerate(fraction_regions):
        rb=tuple(float(x) for x in r["bbox"])
        matched=[]
        for bi,b in enumerate(blocks):
            if b.kind != 'math' or b.scope != scope_label or b.page != int(r.get("page",b.page)):
                continue
            # Cross-line fraction evidence is owned by the option whose source
            # atoms participate in that fraction. Geometry alone can overlap a
            # vertically adjacent option and otherwise cause v/4 to leak into
            # option 4 when the real option is v/2.
            if scope_label != 'stem' and r.get('evidence_ids'):
                owned={(int(li),int(ci)) for li,cs in option_chars.get(str(scope_label),{}).items() for ci in cs}
                ref_atoms=[]
                for ref in r.get('evidence_ids',[]):
                    try: idx=int(str(ref).split(':',1)[1])
                    except (ValueError,IndexError): continue
                    if 0 <= idx < len(q.get('math_evidence',[])):
                        ref_atoms.extend(q['math_evidence'][idx].get('atoms',[]))
                if not any((int(a['line_index']),int(a['char_index'])) in owned for a in ref_atoms):
                    continue
            # Use bbox intersection rather than centre-only: a numerator or
            # denominator block can occupy only one side of the fraction bbox.
            ix=max(0.0,min(b.bbox[2],rb[2])-max(b.bbox[0],rb[0]))
            iy=max(0.0,min(b.bbox[3],rb[3])-max(b.bbox[1],rb[1]))
            if ix>0 and iy>0:
                matched.append((bi,b))
        if not matched:
            continue
        # Do not absorb the same block into multiple overlapping fraction bars.
        if any(bi in consumed for bi,_ in matched):
            continue
        consumed.update(bi for bi,_ in matched)
        matched.sort(key=lambda pair: (pair[1].page, pair[1].bbox[1], pair[1].bbox[0]))
        chars=tuple(idx for _,b in matched for idx in sorted(b.char_indices))
        line_indices=tuple(x for _,b in matched for x in sorted(b.line_indices))
        evidence_refs=tuple(f"formula:{i}" for i in [fi])
        fraction_blocks.append(ContentBlock(
            "math", int(r.get("page",matched[0][1].page)), rb, str(r["normalized_hint"]),
            "derived:pdf_fraction_bar", tuple(dict.fromkeys(line_indices)), evidence_refs,
            scope_label, tuple(dict.fromkeys(chars))
        ))
    blocks=[b for bi,b in enumerate(blocks) if bi not in consumed] + fraction_blocks
    blocks=_row_order(blocks)
    out=[]
    for b in blocks:
        if out and b.kind=='text' and out[-1].kind=='text' and b.page==out[-1].page and b.scope==out[-1].scope:
            ay=(out[-1].bbox[1]+out[-1].bbox[3])/2; by=(b.bbox[1]+b.bbox[3])/2
            if abs(ay-by)<=2.0 and b.bbox[0]-out[-1].bbox[2] < 8.0 and b.line_indices == out[-1].line_indices:
                nb=(out[-1].bbox[0],min(out[-1].bbox[1],b.bbox[1]),max(out[-1].bbox[2],b.bbox[2]),max(out[-1].bbox[3],b.bbox[3]))
                out[-1]=ContentBlock('text',b.page,nb,out[-1].text+' '+b.text,'native_character_geometry',out[-1].line_indices+b.line_indices,out[-1].evidence_refs+b.evidence_refs,b.scope,out[-1].char_indices+b.char_indices)
                continue
        out.append(b)
    # Merge adjacent math blocks that are visually one expression (for example
    # `|A| =` followed by a cross-line fraction `1/2`). This is a structural
    # merge only; character provenance remains the concatenated exact source
    # sequence and no semantic LaTeX is invented here.
    merged=[]
    for b in _row_order(out):
        if merged and b.kind=='math' and merged[-1].kind=='math' and b.page==merged[-1].page and b.scope==merged[-1].scope:
            prev=merged[-1]
            xgap=b.bbox[0]-prev.bbox[2]
            yover=max(0.0,min(prev.bbox[3],b.bbox[3])-max(prev.bbox[1],b.bbox[1]))
            if xgap <= 8.0 and yover > 0:
                nb=(min(prev.bbox[0],b.bbox[0]),min(prev.bbox[1],b.bbox[1]),max(prev.bbox[2],b.bbox[2]),max(prev.bbox[3],b.bbox[3]))
                merged[-1]=ContentBlock('math',b.page,nb,prev.text+' '+b.text,'native_character_geometry',prev.line_indices+b.line_indices,prev.evidence_refs+b.evidence_refs,b.scope,prev.char_indices+b.char_indices)
                continue
        merged.append(b)
    return _row_order(merged)


def reconstruct_question(q: dict[str,Any]) -> dict[str,Any]:
    stem_blocks=build_blocks(q,'stem')
    options={}
    all_blocks=list(stem_blocks)
    for o in q.get('options',[]):
        label=str(o['label'])
        ob=build_blocks(q,label)
        options[label]=[b.to_dict() for b in ob]
        all_blocks.extend(ob)
    all_blocks=_row_order(all_blocks)
    return {
        'question_number':q['question_number'],
        'status':'CANDIDATE',
        'blocks':[b.to_dict() for b in all_blocks],
        'stem_blocks':[b.to_dict() for b in stem_blocks],
        'option_blocks':options,
        'source_preserved':True,
        'canonical_text_status':'NOT_YET_SEMANTICALLY_RECONSTRUCTED',
    }
