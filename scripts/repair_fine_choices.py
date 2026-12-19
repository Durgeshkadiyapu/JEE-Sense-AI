"""Recheck dense option grids on a finer rendering of the printed question."""
from collections import Counter, defaultdict
from pathlib import Path
import re

import numpy as np
import pymupdf as pdf
from PIL import Image

from scripts.repair_compact_choices import (
    DEST, ROOT, LABEL, Unclear, check, dump, glyph_bounds, load, plan_regions, watermark_shapes,
)

S = 5

from scripts.repair_compact_choices import ET, definition_bounds

def clipped_glyph_bounds(page):
    svg=ET.fromstring(page.get_svg_image(text_as_path=True))
    defs={e.get('id'):e for e in svg.iter() if e.get('id')}
    cache={}
    result=[]
    def visit(e,parent,clip):
        tag=e.tag.split('}')[-1]
        if tag in ('defs','clipPath'):
            return
        matrix=parent
        if transform:=e.get('transform'):
            match=re.fullmatch(r'matrix\(([^)]+)\)',transform)
            check(match,'unsupported printed transform')
            matrix=pdf.Matrix(*map(float,re.split(r'[, ]+',match[1].strip()))) * parent
        if ref:=e.get('clip-path'):
            match=re.fullmatch(r'url\(#([^)]+)\)',ref)
            node=defs.get(match[1]) if match else None
            # Bound the clip conservatively. Keep the inherited extent for unusual SVG clips.
            if node is not None and node.get('clipPathUnits','userSpaceOnUse')=='userSpaceOnUse' and not node.get('transform') and all(child.tag.endswith('}path') for child in node):
                extent=pdf.Rect()
                for path in node:
                    rect=definition_bounds(path)
                    if rect:extent |= rect
                clip=clip & (extent*matrix)
                if clip.is_empty:return
        if tag=='use' and e.get('data-text') is not None:
            key=e.attrib['{http://www.w3.org/1999/xlink}href'][1:]
            if key not in cache:
                path=defs[key]
                cache[key]=definition_bounds(path)
            if cache[key]:
                visible=(pdf.Rect(cache[key])*matrix) & clip
                if not visible.is_empty:result.append(visible)
        for child in e:
            visit(child,matrix,clip)
    visit(svg,pdf.Identity,page.rect)
    check(result,'no painted glyph outlines')
    return result

def objects(page):
    bounds=clipped_glyph_bounds(page)
    bounds.extend(pdf.Rect(b) for kind,b in page.get_bboxlog() if kind in ('fill-image','fill-shade','stroke-text'))
    for path in watermark_shapes(page):
        pad=max(.3,(path.get('width') or 0)/2)
        bounds.append(pdf.Rect(path['rect'])+(-pad,-pad,pad,pad))
    return bounds

def split(page,region,bounds):
    words=page.get_text('words')
    marks={}
    for w in words:
        match=LABEL.match(w[4])
        if match and region.contains(pdf.Rect(w[:4])):
            check(match[1] not in marks,'duplicate label')
            marks[match[1]]=pdf.Rect(w[:4])
    check(set(marks)==set('1234'),'missing label')
    columns=[]
    for k in sorted(marks,key=lambda k:marks[k].x0):
        if not columns or abs(marks[k].x0-marks[columns[-1][0]].x0)>5:
            columns.append([])
        columns[-1].append(k)
    for col in columns:col.sort(key=lambda k:marks[k].y0)
    check(columns in ([list('1234')],[list('13'),list('24')],[[k] for k in '1234']),'irregular grid')
    region.y0=max(region.y0,min(m.y0 for m in marks.values())-22)
    region.y1=min(page.rect.y1,region.y1+1)
    pix=page.get_pixmap(matrix=pdf.Matrix(S,S),clip=region,alpha=False)
    rgb=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width,3)
    gray=rgb.min(2)
    H,W=gray.shape
    def pt(x,y):return ((x+pix.x)/S,(y+pix.y)/S)
    def cx(x):return round(x*S)-pix.x
    def cy(y):return round(y*S)-pix.y
    bounds=[b for b in bounds if b.intersects(region)]
    first=min(cy(m.y0) for m in marks.values())-3
    edges=[0]
    for col in columns[1:]:
        x=min(cx(marks[k].x0) for k in col)
        candidates=[t for t in range(x-3,max(edges[-1]+1,x-40*S),-1)
                    if not (gray[first:,t-1:t+1]<205).any() and
                    not any(b.x0<pt(t,0)[0]<b.x1 and b.y1>pt(0,first)[1] for b in bounds)]
        check(candidates,'no clear column separator')
        edges.append(candidates[0])
    edges.append(W)
    evidence={}
    for i,col in enumerate(columns):
        left,right=edges[i:i+2]
        active=(gray[:,left:right]<205).any(1)
        spans=[b for b in bounds if b.x1>pt(left,0)[0] and b.x0<pt(right,0)[0]]
        free=~active
        for b in spans:
            # Forbid any seam that intersects the actual painted outline or diagram bounds.
            lo=max(0,int(np.ceil(b.y0*S-pix.y)))
            hi=min(H,int(np.floor(b.y1*S-pix.y))+1)
            if hi>lo:free[lo:hi]=False
        def seam(lo,hi,ideal):
            a=max(1,int(np.ceil(lo)));b=min(H-1,int(np.floor(hi)))
            candidates=np.flatnonzero(free[a:b+1])+a
            check(len(candidates),'no clear row separator')
            return int(candidates[np.argmin(abs(candidates-ideal))])
        centers=[cy((marks[k].y0+marks[k].y1)/2) for k in col]
        cuts=[seam(centers[0]-18*S,centers[0]-4*S,centers[0]-10*S)]
        for u,v in zip(centers,centers[1:]):
            cuts.append(seam(u+.30*(v-u),u+.70*(v-u),(u+v)/2))
        # Use a clear cut at the end of this question, below the complete last line.
        cuts.append(seam(max(centers[-1]+4*S,H-3*S),H-1,H-S))
        for j,k in enumerate(col):
            top,bottom=cuts[j:j+2]
            box=pdf.Rect(*pt(left,top),*pt(right,bottom))
            check(all(box.contains(b) for b in bounds if b.intersects(box)),'partial printed object')
            found=[match[1] for w in words if (match:=LABEL.match(w[4])) and box.contains(((w[0]+w[2])/2,(w[1]+w[3])/2))]
            check(found==[k],'neighboring label')
            ys,xs=np.where(gray[top:bottom,left:right]<195)
            check(len(ys) and (xs+left>cx(marks[k].x0)+15*S).any(),'empty option body')
            check(max(abs(ys.min()+top-centers[j]),abs(ys.max()+top-centers[j]))<=15*S,'tall or multiline option')
            evidence[k]=(box,rgb[top:bottom,left:right])
    return evidence

def apply_diagram_reviews(records,audit):
    # Pixel coordinates on the visually checked 5x renderings, keyed by paper hash and question.
    reviewed={
    "8464ea37dab1564d-Q041": {
        "1": [
            306,
            1674,
            1171,
            2124
        ],
        "2": [
            1501,
            1674,
            2345,
            2161
        ],
        "3": [
            306,
            2184,
            1108,
            2690
        ],
        "4": [
            1501,
            2184,
            2356,
            2495
        ]
    },
    "8464ea37dab1564d-Q058": {
        "1": [
            306,
            2225,
            1081,
            2555
        ],
        "2": [
            1501,
            2225,
            2232,
            2649
        ],
        "3": [
            306,
            2671,
            1033,
            3095
        ],
        "4": [
            1501,
            2671,
            2255,
            3020
        ]
    },
    "8464ea37dab1564d-Q059": {
        "1": [
            306,
            3245,
            1501,
            3474
        ],
        "2": [
            1501,
            3245,
            2705,
            3485
        ],
        "3": [
            306,
            3507,
            1250,
            3789
        ],
        "4": [
            1501,
            3507,
            2405,
            3774
        ]
    },
    "86f8b39f5b593444-Q056": {
        "1": [
            306,
            375,
            765,
            668
        ],
        "2": [
            1501,
            375,
            1972,
            758
        ],
        "3": [
            306,
            780,
            818,
            1080
        ],
        "4": [
            1501,
            780,
            1954,
            1065
        ]
    },
    "0db538b16f42d4bd-Q043": {
        "1": [
            364,
            363,
            1247,
            720
        ],
        "2": [
            1499,
            363,
            2430,
            738
        ],
        "3": [
            364,
            759,
            1254,
            1169
        ],
        "4": [
            1499,
            759,
            2501,
            1048
        ]
    },
    "4c5f034dc2ebafbe-Q017": {
        "1": [
            373,
            362,
            1026,
            751
        ],
        "2": [
            1500,
            362,
            2154,
            751
        ],
        "3": [
            373,
            772,
            1026,
            1157
        ],
        "4": [
            1500,
            772,
            2154,
            1164
        ]
    },
    "1a76dea1949b0c49-Q060": {
        "1": [
            306,
            375,
            1099,
            750
        ],
        "2": [
            1501,
            375,
            2295,
            750
        ],
        "3": [
            306,
            772,
            1095,
            1185
        ],
        "4": [
            1501,
            772,
            2385,
            1200
        ]
    },
    "ba97a2e1bdd78aab-Q055": {
        "1": [
            306,
            1816,
            1325,
            2472
        ],
        "2": [
            1501,
            1816,
            2518,
            2465
        ],
        "3": [
            306,
            2495,
            1501,
            3024
        ],
        "4": [
            1501,
            2495,
            2442,
            3166
        ]
    },
    "a00aac70a7863dba-Q059": {
        "1": [
            306,
            2206,
            912,
            2499
        ],
        "2": [
            1501,
            2206,
            2161,
            2570
        ],
        "3": [
            306,
            2592,
            856,
            2904
        ],
        "4": [
            1501,
            2592,
            2034,
            2877
        ]
    },
    "a21b225dc6a3f37b-Q055": {
        "1": [
            306,
            1104,
            1291,
            1621
        ],
        "2": [
            1501,
            1104,
            2675,
            1621
        ],
        "3": [
            306,
            1644,
            1182,
            2019
        ],
        "4": [
            1501,
            1644,
            2566,
            2161
        ]
    },
    "1a58c3ff05533d48-Q022": {
        "1": [
            306,
            375,
            998,
            671
        ],
        "2": [
            1501,
            375,
            2190,
            660
        ],
        "3": [
            306,
            694,
            1016,
            1024
        ],
        "4": [
            1501,
            694,
            2212,
            1012
        ]
    },
    "3710f98707583823-Q043": {
        "1": [
            306,
            1924,
            836,
            2152
        ],
        "2": [
            1501,
            1924,
            2081,
            2048
        ],
        "3": [
            306,
            2152,
            848,
            2347
        ],
        "4": [
            1501,
            2152,
            2029,
            2359
        ]
    },
    "71499b19f50490d3-Q043": {
        "1": [
            306,
            372,
            890,
            826
        ],
        "2": [
            1501,
            372,
            2169,
            661
        ],
        "3": [
            306,
            849,
            976,
            1137
        ],
        "4": [
            1501,
            849,
            2334,
            1145
        ]
    },
    "71499b19f50490d3-Q044": {
        "1": [
            306,
            1640,
            875,
            1947
        ],
        "2": [
            1501,
            1640,
            2251,
            1966
        ],
        "3": [
            306,
            1989,
            890,
            2300
        ],
        "4": [
            1501,
            1989,
            2251,
            2322
        ]
    },
    "e88d814939a276f2-Q039": {
        "1": [
            319,
            2579,
            996,
            3097
        ],
        "2": [
            1499,
            2579,
            2126,
            3075
        ],
        "3": [
            319,
            3120,
            1055,
            3664
        ],
        "4": [
            1499,
            3120,
            2264,
            3538
        ]
    },
    "8e31509f74e9b7b5-Q046": {
        "1": [
            306,
            1927,
            652,
            2419
        ],
        "2": [
            1501,
            1927,
            1920,
            2374
        ],
        "3": [
            306,
            2419,
            694,
            2865
        ],
        "4": [
            1501,
            2419,
            1800,
            2831
        ]
    },
    "df9eda48d3b51faa-Q044": {
        "1": [
            306,
            1344,
            1025,
            1801
        ],
        "2": [
            1501,
            1344,
            2218,
            1659
        ],
        "3": [
            306,
            1824,
            1025,
            2116
        ],
        "4": [
            1501,
            1824,
            2218,
            2142
        ]
    },
    "318ceb6d0d9db96e-Q058": {
        "1": [
            306,
            372,
            1501,
            909
        ],
        "2": [
            1501,
            372,
            2510,
            935
        ],
        "3": [
            306,
            957,
            1318,
            1449
        ],
        "4": [
            1501,
            957,
            2705,
            1340
        ]
    }
}
    by_id={r['record_id']:r for r in records}
    for r in audit:
        key=r['record_id']
        if key not in reviewed:
            continue
        choices=[]
        with pdf.open(ROOT/'data/papers'/r['paper']) as doc:
            pix=doc[r['page']-1].get_pixmap(matrix=pdf.Matrix(S,S),alpha=False)
            rgb=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width,3)
            for label in '1234':
                coords=reviewed[key][label]
                x,y,x1,y1=coords
                file=DEST/'fine_choices'/key/(label+'.png')
                file.parent.mkdir(exist_ok=True,parents=True)
                Image.fromarray(rgb[y:y1,x:x1]).save(file)
                choices.append(dict(label=label,page=r['page'],rect=[v/S for v in coords],image=file.relative_to(DEST).as_posix()))
        r.update(choices=choices,resolved=True,status='four option diagrams visually compared')
        record=by_id[key]
        record['evidence']['printed_options']=choices
        record['features']['visual_only_options']=True
        record['content']['options']=[dict(label=k,text='',visual_only=True) for k in '1234']


def main():
    targets={r['record_id']:r for r in load(DEST/'outline_audit.jsonl') if not r['resolved']}
    assert Counter(r['previous'] for r in targets.values())=={'possible split glyph':694,'ambiguous boundaries':359}
    records=load(DEST/'outline_records.jsonl')
    papers=defaultdict(list)
    for r in records:papers[r['source']['filename']].append(r)
    audit=[]
    for name,rows in papers.items():
        if not any(r['record_id'] in targets for r in rows):continue
        with pdf.open(ROOT/'data/papers'/name) as doc:
            qs=[dict(question_number=int(r['record_id'].split('-Q')[-1]),anchor=r['source']['anchor'],start_page=r['source']['pages'][0],end_page=r['source']['pages'][-1]) for r in rows]
            plan=plan_regions(doc,qs)
            pg=None
            for r,q in zip(rows,qs):
                key=r['record_id']
                if key not in targets:continue
                regions,quality=plan[q['question_number']]
                z=regions[-1]
                row=dict(record_id=key,previous=targets[key]['previous'],page=z.page,paper=name,resolved=False)
                try:
                    check(quality=='OK_SINGLE_COLUMN','uncertain question bounds')
                    if pg!=z.page:
                        page=doc[z.page-1];bounds=objects(page);pg=z.page
                    cells=split(page,pdf.Rect(z.rect),bounds)
                    opts=[]
                    for label,(box,crop) in sorted(cells.items()):
                        file=DEST/'fine_choices'/key/(label+'.png')
                        file.parent.mkdir(exist_ok=True,parents=True)
                        Image.fromarray(crop).save(file)
                        opts.append(dict(label=label,page=z.page,rect=list(box),image=file.relative_to(DEST).as_posix()))
                    r['evidence']['printed_options']=opts
                    r['features']['visual_only_options']=True
                    r['content']['options']=[dict(label=k,text='',visual_only=True) for k in '1234']
                    row.update(choices=opts,resolved=True,status='four intact printed cells')
                except Unclear as e:row['status']=str(e)
                audit.append(row)
    assert {r['record_id'] for r in audit}==targets.keys() and len(audit)==len(targets)
    apply_diagram_reviews(records,audit)
    dump(DEST/'fine_audit.jsonl',audit)
    dump(DEST/'fine_records.jsonl',records)
    print(Counter((r['previous'],r['resolved']) for r in audit))

if __name__=='__main__':main()
