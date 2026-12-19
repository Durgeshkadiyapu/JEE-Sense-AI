"""Recover four options using independently separated columns and printed labels."""
import json,re
from collections import defaultdict,Counter
import numpy as np
import pymupdf as pdf
from PIL import Image
from scripts.recover_option_grids import ROOT,RUN,load,watermark_shapes,plan_regions
from scripts.verify_option_grids import text_value

DEST=RUN/"column_review"

def recover(page,region,pix,words,graphics):
    gray=pix.min(2)
    rect=pdf.Rect(region.rect)
    marks={}
    for w in words:
        m=re.match(r"^\(([1-4])\)",w[4])
        b=pdf.Rect(w[:4])
        if m and rect.contains(b):
            if m[1] in marks:return None
            marks[m[1]]=b
    if set(marks)!=set("1234"):return None
    columns=[]
    for k in sorted(marks,key=lambda k:marks[k].x0):
        if not columns or abs(marks[k].x0-marks[columns[-1][0]].x0)>6:columns.append([])
        columns[-1].append(k)
    for col in columns:col.sort(key=lambda k:marks[k].y0)
    if columns not in ([['1','3'],['2','4']],[['1','2','3','4']],[['1'],['2'],['3'],['4']]):return None
    floor=min(gray.shape[0],int(2*rect.y1))
    earliest=int(2*min(b.y0 for b in marks.values()))-3
    edges=[0]
    objects=[b for b in graphics if b.intersects(rect)]
    # Each column must have an uninterrupted separator across the entire option band.
    for col in columns[1:]:
        x=int(2*min(marks[k].x0 for k in col))
        choices=[v for v in range(x-2,max(edges[-1]+2,x-36),-1) if not (gray[earliest:floor,v-1:v+2]<180).any() and not any(b.x0<v/2<b.x1 and b.y1>earliest/2 for b in objects)]
        if not choices:return None
        edges.append(choices[0])
    edges.append(gray.shape[1])
    cells={}
    for ci,col in enumerate(columns):
        left,right=edges[ci:ci+2]
        starts=[]
        for k in col:
            b=marks[k]
            # Locate the actual ink of the opening parenthesis, not the font ascender box.
            x=int(2*b.x0);y=int(2*b.y0)
            ys=np.where((gray[max(y,0):int(2*b.y1)+1,x:x+7]<160).any(axis=1))[0]
            if not len(ys):return None
            first=y+int(ys.min())
            start=None
            for cut in range(first-1,max(int(2*rect.y0),first-34),-1):
                if (gray[cut-1:cut+2,left:right]<180).any():continue
                if any(b.y0<cut/2<b.y1 and b.x0<right/2 and b.x1>left/2 for b in objects):continue
                start=cut;break
            if start is None:return None
            starts.append(start)
        if starts!=sorted(set(starts)):return None
        for j,k in enumerate(col):
            top=starts[j];bottom=(starts+[floor])[j+1]
            area=pdf.Rect(left/2,top/2,right/2,bottom/2)
            if bottom<=top or not (gray[top:bottom,int(marks[k].x0*2)+29:right]<160).any():return None
            if any(b.y0<bottom/2-.8 and b.y1>bottom/2+.8 and b.x0<right/2 and b.x1>left/2 for b in objects):return None
            cells[k]=area
    return cells


def main(retry=False):
    DEST.mkdir(exist_ok=True)
    target={r["record_id"] for r in load(RUN/"audit.jsonl") if r["status"]=="no safe horizontal cut" and not r["resolved"]}
    assert len(target)==1609
    if retry:
        prior=load(DEST/"audit.jsonl")
        target={r["record_id"] for r in prior if r["status"]=="label or neighboring content"}
    rows=load(DEST/"records.jsonl" if retry else RUN/"records.jsonl"); papers=defaultdict(list)
    for r in rows:papers[r["source"]["filename"]].append(r)
    seen=set();counts=Counter()
    with (DEST/("label_retry.jsonl" if retry else "audit.jsonl")).open("w",encoding="utf8") as report:
        for name,records in papers.items():
            with pdf.open(ROOT/"data/papers"/name) as doc:
                qs=[dict(question_number=int(r["record_id"].split("-Q")[-1]),anchor=r["source"]["anchor"],start_page=r["source"]["pages"][0],end_page=r["source"]["pages"][-1]) for r in records]
                plan=plan_regions(doc,qs);last=None
                for r,q in zip(records,qs):
                    rid=r["record_id"]
                    if rid not in target:continue
                    seen.add(rid);regions,quality=plan[q["question_number"]];z=regions[-1];page=doc[z.page-1]
                    if last!=z.page:
                        last=z.page
                        render=page.get_pixmap(matrix=pdf.Matrix(2,2),alpha=False)
                        pixels=np.frombuffer(render.samples,dtype=np.uint8).reshape(render.height,render.width,3)
                        tp=page.get_textpage();words=tp.extractWORDS()
                        graphics=[pdf.Rect(i["bbox"]) for i in page.get_image_info()]
                        graphics.extend(pdf.Rect(v["rect"])+(-.2,-.2,.2,.2) for v in watermark_shapes(page))
                        spans=[s for b in tp.extractDICT()["blocks"] for l in b.get("lines",[]) for s in l["spans"]]
                    cells=recover(page,z,pixels,words,graphics) if quality=="OK_SINGLE_COLUMN" else None
                    evidence=[];opts=[];status="ambiguous boundaries"
                    for k,box in sorted((cells or {}).items()):
                        text=tp.extractTextbox(box)
                        labels=re.findall(r"\(([1-4])\)",text)
                        label_ok=labels==[k]
                        if retry and not label_ok:
                            # A tight whitespace cut may exclude the PDF font box while
                            # retaining the full printed label. Locate it on the whole page.
                            found=[]
                            for w in words:
                                m=re.match(r"^\(([1-4])\)",w[4])
                                if not m or not box.contains(((w[0]+w[2])/2,(w[1]+w[3])/2)):continue
                                hits=page.search_for("("+m[1]+")")
                                h=[h for h in hits if abs(h.x0-w[0])<2 and abs(h.y0-w[1])<3]
                                if len(h)!=1:continue
                                ir=(h[0]*pdf.Matrix(2,2)).irect
                                patch=pixels[ir.y0:ir.y1,ir.x0:ir.x1].min(2)
                                ys,xs=np.where(patch<150)
                                if len(xs) and all(box.contains(point) for point in
                                    [((ir.x0+xs.min()+.5)/2,(ir.y0+ys.min()+.5)/2),
                                     ((ir.x0+xs.max()+.5)/2,(ir.y0+ys.max()+.5)/2)]):
                                    found.append(m[1])
                            label_ok=found==[k]
                        if not label_ok or re.search(r"Q\d+\.|ANSWER KEYS|Join the Most",text,re.I):
                            status="label or neighboring content";break
                        # Tighten away blank margins, keeping every foreground pixel and all graphical objects.
                        bounds=(box*pdf.Matrix(2,2)).irect
                        ref=pixels[bounds.y0:bounds.y1,bounds.x0:bounds.x1]
                        clip=page.get_pixmap(matrix=pdf.Matrix(2,2),clip=box,alpha=False)
                        actual=np.frombuffer(clip.samples,dtype=np.uint8).reshape(clip.height,clip.width,3)
                        if ref.shape!=actual.shape:break
                        mask=(actual.min(2)<160)|(ref.min(2)<160)
                        if not mask.any() or (np.abs(actual[mask].astype(int)-ref[mask].astype(int)).max(1)>16).mean()>.01:
                            status="render disagreement";break
                        folder=DEST/"choices"/rid;folder.mkdir(parents=True,exist_ok=True);path=folder/(k+".png");clip.save(path)
                        value=text_value(box,spans,graphics,words,"("+k+")")
                        opts.append(dict(label=k,text=value or "",visual_only=value is None))
                        evidence.append(dict(label=k,page=z.page,rect=list(box),image=path.relative_to(DEST).as_posix()))
                    if len(opts)==4:
                        r["content"]["options"]=opts;r["evidence"]["printed_options"]=evidence
                        r["features"]["visual_only_options"]=any(o["visual_only"] for o in opts)
                        status="image_backed" if r["features"]["visual_only_options"] else "text_and_images"
                    counts[status]+=1
                    print(json.dumps(dict(record_id=rid,paper=name,status=status,resolved=len(opts)==4,choices=evidence if len(opts)==4 else [])),file=report)
    assert seen==target
    with (DEST/("retry_records.jsonl" if retry else "records.jsonl")).open("w",encoding="utf8") as out:
        for r in rows:print(json.dumps(r,ensure_ascii=False),file=out)
    print(dict(counts))
if __name__=="__main__":main()
