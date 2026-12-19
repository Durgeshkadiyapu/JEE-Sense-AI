from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Iterable


def _area(b):
    return max(0.0, b[2]-b[0]) * max(0.0, b[3]-b[1])


def _intersection(a, b):
    x0=max(a[0],b[0]); y0=max(a[1],b[1]); x1=min(a[2],b[2]); y1=min(a[3],b[3])
    if x1<=x0 or y1<=y0: return 0.0
    return (x1-x0)*(y1-y0)


def _iou(a,b):
    inter=_intersection(a,b); den=_area(a)+_area(b)-inter
    return inter/den if den else 0.0


def _overlap(a,b):
    inter=_intersection(a,b)
    return inter/min(max(_area(a),1e-9),max(_area(b),1e-9))

@dataclass(frozen=True)
class OwnershipHypothesis:
    evidence_id: str
    scope: str
    owner: str
    score: float
    reasons: tuple[str,...]
    status: str = "CANDIDATE"

    def to_dict(self): return asdict(self)


def _line_bbox(line):
    return (float(line['x0']),float(line['y0']),float(line['x1']),float(line['y1']))


def _union(boxes):
    if not boxes: return None
    return (min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes))


def _option_bboxes(q):
    out={}
    lines=q.get('source_lines',[])
    for opt in q.get('options',[]):
        boxes=[]
        for idx in opt.get('line_indices',[]):
            if 0 <= idx < len(lines): boxes.append(_line_bbox(lines[idx]))
        b=_union(boxes)
        if b: out[opt['label']]=b
    return out


def _stem_bbox(q):
    lines=q.get('source_lines',[])
    start=q.get('option_start_line_index')
    if start is None: start=len(lines)
    boxes=[_line_bbox(x) for x in lines[:start]]
    return _union(boxes)


def _hypotheses_for_box(evidence_id, bbox, option_boxes, stem_box, page=None, question_page=None):
    hs=[]
    if page is not None and question_page is not None and page != question_page:
        # Cross-page ownership is possible; do not eliminate it.
        pass
    overlaps={label:_overlap(bbox,ob) for label,ob in option_boxes.items()}
    max_label=max(overlaps,key=overlaps.get) if overlaps else None
    max_score=overlaps.get(max_label,0.0)
    if max_label and max_score >= 0.45:
        hs.append(OwnershipHypothesis(evidence_id,'option',max_label,min(0.99,0.55+0.44*max_score),('strong_option_overlap',)))
        for label,val in overlaps.items():
            if label!=max_label and val>=0.20:
                hs.append(OwnershipHypothesis(evidence_id,'option',label,0.35*val,('secondary_option_overlap',)))
        return sorted(hs,key=lambda x:x.score,reverse=True)
    if stem_box is not None:
        s=_overlap(bbox,stem_box)
        if s>=0.35:
            hs.append(OwnershipHypothesis(evidence_id,'stem','stem',min(0.95,0.55+0.4*s),('stem_overlap',)))
    if max_label and max_score>=0.12:
        hs.append(OwnershipHypothesis(evidence_id,'option',max_label,0.25+0.45*max_score,('weak_option_overlap',)))
    if len(hs)>=2:
        hs.append(OwnershipHypothesis(evidence_id,'shared','question',0.30,('competing_regions',)))
    elif not hs:
        hs.append(OwnershipHypothesis(evidence_id,'shared','question',0.25,('no_strong_geometric_owner',)))
    return sorted(hs,key=lambda x:x.score,reverse=True)


def _line_hypotheses(q, line_index, line, option_boxes, stem_box):
    """Build ownership candidates for one native source line.

    Exact option character spans are authoritative evidence for marker-bearing
    lines. Geometry is only a fallback for unassigned lines. This is shadow
    ownership: it does not mutate canonical extraction.
    """
    bbox = _line_bbox(line)
    label_hits = []
    for opt in q.get('options', []):
        label = str(opt.get('label', ''))
        for span in opt.get('char_spans', []):
            if len(span) == 3 and int(span[0]) == line_index and int(span[2]) > int(span[1]):
                label_hits.append(label)
                break
    label_hits = sorted(set(label_hits))
    if len(label_hits) == 1:
        return [OwnershipHypothesis(f'line:{line_index}', 'option', label_hits[0], 0.99,
                                    ('exact_option_char_span',), 'ACCEPTABLE')]
    if len(label_hits) > 1:
        return [OwnershipHypothesis(f'line:{line_index}', 'shared', 'question', 0.50,
                                    ('multiple_option_char_spans',), 'REVIEW')]

    option_start = q.get('option_start_line_index')
    if option_start is None or line_index < int(option_start):
        if stem_box is not None:
            score = _overlap(bbox, stem_box)
            if score >= 0.05:
                return [OwnershipHypothesis(f'line:{line_index}', 'stem', 'stem',
                                            min(0.95, 0.60 + 0.30 * score),
                                            ('before_option_start', 'stem_geometry'), 'ACCEPTABLE')]
        return [OwnershipHypothesis(f'line:{line_index}', 'stem', 'stem', 0.55,
                                    ('before_option_start',), 'CANDIDATE')]

    overlaps = {label: _overlap(bbox, ob) for label, ob in option_boxes.items()}
    ranked = sorted(overlaps.items(), key=lambda kv: kv[1], reverse=True)
    if ranked and ranked[0][1] >= 0.30:
        top_label, top = ranked[0]
        hs = [OwnershipHypothesis(f'line:{line_index}', 'option', top_label,
                                  min(0.90, 0.45 + 0.45 * top),
                                  ('fallback_option_geometry',), 'CANDIDATE')]
        if len(ranked) > 1 and ranked[1][1] >= max(0.20, top - 0.10):
            hs.append(OwnershipHypothesis(f'line:{line_index}', 'option', ranked[1][0],
                                          min(0.75, 0.30 + 0.40 * ranked[1][1]),
                                          ('competing_option_geometry',), 'REVIEW'))
        return hs
    return [OwnershipHypothesis(f'line:{line_index}', 'shared', 'question', 0.25,
                                ('no_explicit_owner',), 'REVIEW')]


def build_question_ownership(q: dict[str,Any]) -> dict[str,Any]:
    option_boxes=_option_bboxes(q)
    stem_box=_stem_bbox(q)
    evidence=[]

    # Native lines are the atomic ownership layer. Exact option character
    # spans outrank geometry; this prevents a shared PDF line from being
    # duplicated into two options.
    for i, line in enumerate(q.get('source_lines', [])):
        hs = _line_hypotheses(q, i, line, option_boxes, stem_box)
        evidence.append({'id': f'line:{i}', 'kind': 'source_line',
                         'bbox': list(_line_bbox(line)),
                         'hypotheses': [h.to_dict() for h in hs]})

    for i,img in enumerate(q.get('visual',{}).get('images',[])):
        bbox=tuple(img['bbox']); eid=f"image:{img.get('xref',i)}:{i}"
        hs=_hypotheses_for_box(eid,bbox,option_boxes,stem_box,img.get('page'),q.get('start_page'))
        evidence.append({'id':eid,'kind':'image','bbox':list(bbox),'hypotheses':[h.to_dict() for h in hs]})
    for i,reg in enumerate(q.get('formula_regions',[])):
        bbox=tuple(reg['bbox']); eid=f"formula:{i}"
        hs=_hypotheses_for_box(eid,bbox,option_boxes,stem_box)
        evidence.append({'id':eid,'kind':'formula_region','bbox':list(bbox),'hypotheses':[h.to_dict() for h in hs]})
    for i,reg in enumerate(q.get('visual',{}).get('regions',[])):
        bbox=tuple(reg['bbox']); eid=f"visual:{i}"
        hs=_hypotheses_for_box(eid,bbox,option_boxes,stem_box,reg.get('page'),q.get('start_page'))
        evidence.append({'id':eid,'kind':reg.get('kind','visual_region'),'bbox':list(bbox),'hypotheses':[h.to_dict() for h in hs]})
    return {
        'question_number':q['question_number'],
        'option_boxes':{k:list(v) for k,v in option_boxes.items()},
        'stem_bbox':list(stem_box) if stem_box else None,
        'evidence':evidence,
    }


def summarize_ownership(records):
    total=ambiguous=unowned=review=0
    by_kind={}
    for r in records:
        for e in r['evidence']:
            total+=1
            hs=e['hypotheses']
            if not hs: unowned+=1
            if any(h.get('status') == 'REVIEW' for h in hs): review+=1
            if len(hs)>1 and hs[0]['score']-hs[1]['score']<0.15: ambiguous+=1
            by_kind[e['kind']]=by_kind.get(e['kind'],0)+1
    return {'evidence_items':total,'ambiguous':ambiguous,'unowned':unowned,'review_items':review,'by_kind':by_kind}
