"""Recover choices in regular printed grids. All final choices retain the printed rendering."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import numpy as np
import pymupdf as pdf
from PIL import Image
from scripts.repair_mcq_options import ROOT, OUT, load, signature
from src.sense_ai.crops import plan_regions

RUN=OUT/"grid_review"
GROUPS={"graphic or rule intersects choices","word and region readings differ"}


def watermark_shapes(page):
    # The publisher repeats the same three vector logos at translated positions.
    def shape(v):
        sig=signature(v)
        if sig is None:return None
        b=pdf.Rect(v["rect"])
        return (sig[0],round(b.width,1),round(b.height,1),tuple(item[0] for item in v["items"]))
    paths=page.get_cdrawings()
    freq=Counter(shape(v) for v in paths if "rect" in v)
    return [v for v in paths if "rect" in v and (shape(v) is None or freq[shape(v)]<8)]


def page_data(page,common,refine=False):
    pix=page.get_pixmap(matrix=pdf.Matrix(2,2),colorspace=pdf.csGRAY,alpha=False)
    gray=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width)
    words=page.get_text("words")
    boxes=[]
    for w in words:
        b=pdf.Rect(w[:4])
        if refine and 0<b.height<80 and b.width>0:
            ir=(b*pdf.Matrix(2,2)).irect & pdf.IRect(0,0,pix.width,pix.height)
            if not ir.is_empty:
                ys,xs=np.where(gray[ir.y0:ir.y1,ir.x0:ir.x1]<180)
                if not len(xs):continue
                b=pdf.Rect((ir.x0+xs.min())/2,(ir.y0+ys.min())/2,(ir.x0+xs.max()+1)/2,(ir.y0+ys.max()+1)/2)
        boxes.append(b)
    boxes.extend(pdf.Rect(i["bbox"]) for i in page.get_image_info())
    boxes.extend(pdf.Rect(v["rect"])+(-.2,-.2,.2,.2) for v in page.get_cdrawings() if "rect" in v and signature(v) not in common)
    return gray,words,boxes


def recover(page,region,data,rid):
    gray,words,boxes=data
    rect=pdf.Rect(region.rect)
    relevant=[b for b in boxes if rect.intersects(b)]
    marks={}
    for w in words:
        m=re.match(r"^\(([1-4])\)",w[4])
        if m and rect.contains(pdf.Rect(w[:4])):
            if m[1] in marks:return "nonunique labels",[]
            marks[m[1]]=pdf.Rect(w[:4])
    if len(marks)!=4:return "missing label",[]
    rows=[]
    for k in "1234":
        b=marks[k]
        if not rows or abs(b.y0-marks[rows[-1][0]].y0)>3:rows.append([])
        rows[-1].append(k)
    if [len(row) for row in rows] not in ([4],[2,2],[1,1,1,1]):return "irregular grid",[]
    starts=[]
    for row in rows:
        y=min(marks[k].y0 for k in row)
        # Find a clear horizontal gutter above the row, without slicing a glyph, rule or image.
        start=None
        for band in range(3,27):
            t=int(2*y)-band
            if t<2*rect.y0 or t<=1:break
            if np.any(gray[t-1:t+2,:]<175):continue
            if any(b.y0<t/2<b.y1 for b in relevant):continue
            start=t;break
        if start is None:return "no safe horizontal cut",[]
        starts.append(start)
    if starts!=sorted(set(starts)):return "row ordering",[]
    bottom=int(2*rect.y1)
    # A source object extending into the next question may require a wider evidence region.
    if any(b.y0<rect.y1-.7 and b.y1>rect.y1+.7 for b in relevant):return "content crosses question boundary",[]
    cells=[]
    for j,row in enumerate(rows):
        top=starts[j];end=starts[j+1] if j+1<len(rows) else bottom
        if end-top<8:return "empty row",[]
        edges=[0]
        for k in row[1:]:
            x=int(2*marks[k].x0)
            edge=None
            for offset in range(2,24):
                cut=x-offset
                if cut<=edges[-1]:break
                if np.any(gray[top:end,cut-1:cut+2]<175):continue
                if any(b.x0<cut/2<b.x1 and b.y0<end/2 and b.y1>top/2 for b in relevant):continue
                edge=cut;break
            if edge is None:return "content crosses columns",[]
            edges.append(edge)
        edges.append(gray.shape[1])
        for ix,k in enumerate(row):
            left,right=edges[ix:ix+2]
            cell=gray[top:end,left:right]
            ys,xs=np.where(cell<180)
            if not len(xs):return "blank cell",[]
            clip=pdf.Rect(max(left,left+int(xs.min())-4)/2,max(top,top+int(ys.min())-4)/2,min(right,left+int(xs.max())+5)/2,min(end,top+int(ys.max())+5)/2)
            words_here=[w[4] for w in words if clip.contains(((w[0]+w[2])/2,(w[1]+w[3])/2))]
            if not any(re.match(r"^\("+k+r"\)",w) for w in words_here):return "label clipped",[]
            if any(re.match(r"^(Q\s*\d+\.|ANSWER|Join the Most)",w,re.I) for w in words_here):return "neighboring content",[]
            box=marks[k]
            if not np.any(gray[max(top,int(box.y0*2)-10):end,int(box.x0*2)+29:right]<160):return "no distinct choice content",[]
            # Never trim a substantive image to its dark pixels; preserve the whole cell.
            cells.append(dict(label=k,page=page.number+1,rect=[left/2,top/2,right/2,end/2]))
    target=RUN/"choices"/rid
    target.mkdir(parents=True,exist_ok=True)
    for c in cells:
        path=target/(c["label"]+".png")
        page.get_pixmap(matrix=pdf.Matrix(2,2),clip=pdf.Rect(c["rect"]),alpha=False).save(path)
        c["image"]=path.relative_to(RUN).as_posix()
    return "candidate",cells


def main(refine=False):
    RUN.mkdir(parents=True,exist_ok=True)
    target={x["record_id"]:x for x in load(OUT/"audit_after.jsonl") if x["audit_after"]=="unresolved" and x["status"]=="unresolved" and x["reason"] in GROUPS}
    assert Counter(x["reason"] for x in target.values())==dict(zip(["graphic or rule intersects choices","word and region readings differ"],[2636,1383]))
    if refine:
        first={r["record_id"]:r for r in load(RUN/"pass1.jsonl")}
        target={rid:r for rid,r in target.items() if not first[rid]["choices"]}
    papers=defaultdict(list)
    for r in load(OUT/"audited_records.jsonl"):papers[r["source"]["filename"]].append(r)
    with (RUN/("retry.jsonl" if refine else "pass1.jsonl")).open("w",encoding="utf-8") as out:
        for name,records in papers.items():
            qs=[dict(question_number=int(r["record_id"].split("-Q")[-1]),anchor=r["source"]["anchor"],start_page=r["source"]["pages"][0],end_page=r["source"]["pages"][-1]) for r in records]
            with pdf.open(ROOT/"data/papers"/name) as doc:
                plan=plan_regions(doc,qs)
                common=set.intersection(*[{s for v in doc[i].get_cdrawings() if(s:=signature(v))} for i in range(min(2,len(doc)))])
                cache={}
                for q,r in zip(qs,records):
                    rid=r["record_id"]
                    if rid not in target:continue
                    regs,quality=plan[q["question_number"]]
                    z=regs[-1];pg=doc[z.page-1]
                    if z.page not in cache:
                        cache.clear();cache[z.page]=page_data(pg,common,refine)
                    status,choices=recover(pg,z,cache[z.page],rid) if quality=="OK_SINGLE_COLUMN" else ("uncertain question boundary",[])
                    out.write(json.dumps(dict(record_id=rid,group=target[rid]["reason"],paper=name,status=status,choices=choices))+"\n")
if __name__=="__main__":main()
