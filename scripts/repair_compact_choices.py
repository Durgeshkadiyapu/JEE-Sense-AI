"""Recover compact labelled rows using printed object bounds and rendered whitespace."""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pymupdf as pdf
from PIL import Image
from scripts.recover_column_choices import DEST, ROOT, RUN, load, plan_regions, watermark_shapes

SCALE = 2
LABEL = re.compile(r"^\(([1-4])\)")
class Unclear(ValueError):
    pass

def check(ok, reason):
    if not ok:
        raise Unclear(reason)

import xml.etree.ElementTree as ET
from fontTools.pens.boundsPen import BoundsPen
from fontTools.svgLib.path import parse_path

from functools import lru_cache

@lru_cache(maxsize=4096)
def path_bounds(d):
    pen=BoundsPen(None)
    parse_path(d,pen)
    return pen.bounds

def definition_bounds(element):
    tag=element.tag.split('}')[-1]
    if tag=='g':
        rect=pdf.Rect()
        for child in element:
            bound=definition_bounds(child)
            if bound:
                rect |= bound
    else:
        check(tag=='path','unsupported glyph outline')
        bounds=path_bounds(element.get('d',''))
        if not bounds:
            return None
        rect=pdf.Rect(bounds)
    if transform:=element.get('transform'):
        match=re.fullmatch(r'matrix\(([^)]+)\)',transform)
        check(match,'unsupported glyph transform')
        rect=rect*pdf.Matrix(*map(float,re.split(r'[, ]+',match[1].strip())))
    return rect

def glyph_bounds(page):
    svg=ET.fromstring(page.get_svg_image(text_as_path=True))
    defs={e.get('id'):e for e in svg.iter() if e.get('id')}
    cache={}
    result=[]
    def visit(e,parent):
        tag=e.tag.split('}')[-1]
        if tag in ('defs','clipPath'):
            return
        matrix=parent
        if transform:=e.get('transform'):
            match=re.fullmatch(r'matrix\(([^)]+)\)',transform)
            check(match,'unsupported printed transform')
            matrix=pdf.Matrix(*map(float,re.split(r'[, ]+',match[1].strip()))) * parent
        if tag=='use' and e.get('data-text') is not None:
            key=e.attrib['{http://www.w3.org/1999/xlink}href'][1:]
            if key not in cache:
                path=defs[key]
                cache[key]=definition_bounds(path)
            if cache[key]:
                result.append(pdf.Rect(cache[key])*matrix)
        for child in e:
            visit(child,matrix)
    visit(svg,pdf.Identity)
    check(result,'no painted glyph outlines')
    return result

def page_data(page):
    pix = page.get_pixmap(matrix=pdf.Matrix(2,2), alpha=False)
    rgb = np.frombuffer(pix.samples, dtype='uint8').reshape(pix.height,pix.width,3)
    bounds = glyph_bounds(page)
    bounds.extend(pdf.Rect(b) for kind,b in page.get_bboxlog() if kind in ('fill-image','fill-shade','stroke-text'))
    for path in watermark_shapes(page):
        pad = max(.5, (path.get('width') or 0)/2)
        bounds.append(pdf.Rect(path['rect']) + (-pad,-pad,pad,pad))
    return rgb, rgb.min(2), page.get_text('words'), bounds

def repair(data, region):
    rgb, gray, words, bounds = data
    marks = {}
    for w in words:
        match = LABEL.match(w[4])
        if match and region.contains(pdf.Rect(w[:4])):
            key = match[1]
            check(key not in marks,'duplicate option label')
            marks[key] = pdf.Rect(w[:4])
    check(set(marks)==set('1234'),'missing option label')
    cols=[]
    for k in sorted(marks,key=lambda k:marks[k].x0):
        if not cols or abs(marks[k].x0-marks[cols[-1][0]].x0)>5:
            cols.append([])
        cols[-1].append(k)
    for col in cols:
        col.sort(key=lambda k:marks[k].y0)
    check(cols in ([list('1234')],[list('13'),list('24')],[[k] for k in '1234']),'irregular label arrangement')
    height,width = gray.shape
    floor=min(height,int(region.y1*2))
    # Identify continuous whitespace around each label, using both ink and complete PDF objects.
    first=max(0,int(min(b.y0 for b in marks.values())*2)-2)
    objs=[b for b in bounds if b.y1>=first/2 and b.y0<=region.y1+1]
    edges=[0]
    for col in cols[1:]:
        x=int(min(marks[k].x0 for k in col)*2)
        cuts=[t for t in range(x-4,max(edges[-1]+2,x-100),-1)
              if not (gray[first:floor,t-2:t+2]<200).any()
              and not any(b.x0-1<t/2<b.x1+1 for b in objs)]
        check(cuts,'no intact vertical separator')
        edges.append(cuts[0])
    edges.append(width)
    cells={}
    for i,col in enumerate(cols):
        left,right=edges[i:i+2]
        local=[b for b in bounds if b.x1>left/2 and b.x0<right/2 and b.y1>=region.y0-1 and b.y0<=region.y1+1]
        def clear(t):
            return (t>=3 and t+2<=height and not (gray[t:t+1,left:right]<200).any()
                    and not any(b.y0-.12<t/2<b.y1+.12 for b in local))
        cuts=[]
        for j,k in enumerate(col):
            m=marks[k]
            center=(m.y0+m.y1)  # pixel coordinate of label centre at 2x
            if j:
                prev=marks[col[j-1]]
                prevcenter=prev.y0+prev.y1
                lo=max(int(prevcenter+8),int(prevcenter+(center-prevcenter)*.35))
                hi=min(int(center-8),int(prevcenter+(center-prevcenter)*.65))
                ideal=(center+prevcenter)/2
            else:
                lo=max(int(region.y0*2)+3,int(center-35))
                hi=int(center-8)
                ideal=center-20
            good=[t for t in range(lo,hi+1) if clear(t)]
            check(good,'no intact horizontal separator')
            cuts.append(min(good,key=lambda t:abs(t-ideal)))
        check(clear(floor),'question edge touches printed content')
        cuts.append(floor)
        for j,k in enumerate(col):
            top,bottom=cuts[j:j+2]
            box=pdf.Rect(left/2,top/2,right/2,bottom/2)
            m=marks[k]
            check(all(box.contains(b) for b in bounds if b.intersects(box)),'partial printed object')
            check(box.contains(((m.x0+m.x1)/2,(m.y0+m.y1)/2)),'misplaced label')
            content=[w for w in words if box.contains(((w[0]+w[2])/2,(w[1]+w[3])/2))]
            check([mm[1] for w in content if (mm:=LABEL.match(w[4]))]==[k],'neighboring label')
            check(not any(re.search(r'Q\d+\.|ANSWER KEYS|Join the Most',w[4],re.I) for w in content),'neighboring question')
            ink=np.where(gray[top:bottom,left:right]<185)
            check(len(ink[0])>0,'empty cell')
            # For this pass accept compact single-line or inline-math content only.
            # Detached objects far from the label can belong to a neighboring row.
            cy=(m.y0+m.y1)
            check(max(abs(top+int(ink[0].min())-cy),abs(top+int(ink[0].max())-cy))<=28,'content spans multiple lines or tall diagram')
            check((gray[top:bottom,int(m.x0*2)+30:right]<185).any(),'option body missing')
            cells[k]=(box,(left,top,right,bottom))
    return cells

def dump(path,rows):
    with path.open('w',encoding='utf8') as f:
        for row in rows:
            f.write(json.dumps(row,ensure_ascii=False)+'\n')

def apply_visual_reviews(records,audit):
    # Source hashes identify the exact PDFs inspected beside these four-choice crops.
    reviews={'4be2ec9cb392c4e1-Q059': {'paper': 'JEEMAIN_2017_04_09_ONLINE.pdf', 'page': 13, 'rects': [['1', [100, 138, 570, 262]], ['2', [570, 138, 995, 262]], ['3', [100, 266, 560, 374]], ['4', [560, 266, 908, 374]]], 'index': 2}, 'e04de1a3a0534c01-Q039': {'paper': 'JEEMAIN_2021_02_24_S1.pdf', 'page': 8, 'rects': [['1', [0, 1359, 593, 1398]], ['2', [593, 1359, 1190, 1396]], ['3', [0, 1398, 593, 1448]], ['4', [593, 1396, 1190, 1448]]], 'index': 6}, '064a8d13759a9f63-Q013': {'paper': 'JEEMAIN_2022_07_26_S2.pdf', 'page': 3, 'rects': [['1', [0, 439, 593, 481]], ['2', [593, 439, 1190, 481]], ['3', [0, 481, 593, 530]], ['4', [593, 481, 1190, 530]]], 'index': 9}, '81e4d9321616b8af-Q029': {'paper': 'JEEMAIN_2025_01_24_S1.pdf', 'page': 4, 'rects': [['1', [0, 357, 593, 400]], ['2', [593, 357, 1190, 404]], ['3', [0, 400, 593, 466]], ['4', [593, 404, 1190, 466]]], 'index': 13}}
    by_id={r['record_id']:r for r in records}
    for row in audit:
        key=row['record_id']
        if key not in reviews:
            continue
        review=reviews[key]
        assert (review['paper'],review['page'])==(row['paper'],row['page'])
        with pdf.open(ROOT/'data/papers'/row['paper']) as doc:
            pix=doc[row['page']-1].get_pixmap(matrix=pdf.Matrix(2,2),alpha=False)
            rgb=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width,3)
            choices=[]
            for label,coords in review['rects']:
                x,y,x1,y1=coords
                path=DEST/'outline_choices'/key/(label+'.png')
                path.parent.mkdir(parents=True,exist_ok=True)
                Image.fromarray(rgb[y:y1,x:x1]).save(path)
                choices.append(dict(label=label,page=row['page'],rect=[v/2 for v in coords],image=path.relative_to(DEST).as_posix()))
        row.update(resolved=True,status='four printed options visually compared',choices=choices)
        record=by_id[key]
        record['content']['options']=[dict(label=k,text='',visual_only=True) for k in '1234']
        record['features']['visual_only_options']=True
        record['evidence']['printed_options']=choices


def main():
    prior=load(DEST/'verified_audit.jsonl')
    target={r['record_id']:r['status'] for r in prior if not r['resolved']}
    assert Counter(target.values())=={'possible split glyph':738,'ambiguous boundaries':462}
    records=load(DEST/'verified_records.jsonl')
    papers=defaultdict(list)
    for r in records:
        papers[r['source']['filename']].append(r)
    audit=[]
    for name,rows in papers.items():
        if not any(r['record_id'] in target for r in rows):continue
        with pdf.open(ROOT/'data/papers'/name) as doc:
            qs=[dict(question_number=int(r['record_id'].split('-Q')[-1]),anchor=r['source']['anchor'],start_page=r['source']['pages'][0],end_page=r['source']['pages'][-1]) for r in rows]
            plan=plan_regions(doc,qs)
            last=None
            for r,q in zip(rows,qs):
                rid=r['record_id']
                if rid not in target:continue
                regions,quality=plan[q['question_number']]
                z=regions[-1]
                row=dict(record_id=rid,paper=name,page=z.page,previous=target[rid],resolved=False)
                try:
                    check(quality=='OK_SINGLE_COLUMN','uncertain question region')
                    if last!=z.page:
                        page=doc[z.page-1]
                        last=None
                        data=page_data(page)
                        last=z.page
                    cells=repair(data,pdf.Rect(z.rect))
                    evidence=[]
                    for k,(box,coords) in sorted(cells.items()):
                        x,y,x1,y1=coords
                        crop=data[0][y:y1,x:x1]
                        rendered=page.get_pixmap(matrix=pdf.Matrix(2,2),clip=box,alpha=False)
                        fresh=np.frombuffer(rendered.samples,dtype='uint8').reshape(rendered.height,rendered.width,3)
                        check(crop.shape==fresh.shape and np.array_equal(crop.min(2)<185,fresh.min(2)<185),'independent render differs')
                        evidence.append(dict(label=k,page=z.page,rect=list(box),image=f'outline_choices/{rid}/{k}.png'))
                    for c in evidence:
                        x,y,x1,y1=cells[c['label']][1]
                        path=DEST/c['image']
                        path.parent.mkdir(exist_ok=True,parents=True)
                        Image.fromarray(data[0][y:y1,x:x1]).save(path)
                    r['evidence']['printed_options']=evidence
                    r['content']['options']=[dict(label=k,text='',visual_only=True) for k in '1234']
                    r['features']['visual_only_options']=True
                    row.update(resolved=True,status='printed images verified',choices=evidence)
                except Unclear as exc:
                    row['status']=str(exc)
                audit.append(row)
    assert {r['record_id'] for r in audit}==set(target) and len(audit)==len(target)
    apply_visual_reviews(records,audit)
    dump(DEST/'outline_audit.jsonl',audit)
    dump(DEST/'outline_records.jsonl',records)
    print(Counter((r['previous'],r['resolved']) for r in audit),Counter(r['status'] for r in audit))

if __name__=='__main__':
    main()

