"""Recover four printed visual choices when each label owns one embedded image."""
from collections import defaultdict
import json
import pymupdf as pdf
from scripts.repair_mcq_options import ROOT, DEST, OUT, MARK, load, signature
from src.sense_ai.crops import plan_regions


def recover(page, bounds, labels, materials, rid):
    groups=defaultdict(list)
    for word in labels:
        b=pdf.Rect(word[:4]); m=MARK.fullmatch(word[4])
        if m and bounds.contains(b):groups[m[1]].append(b)
    if any(len(groups[k])!=1 for k in "1234"):return None
    start=min(groups[k][0].y0 for k in "1234")-5
    area=pdf.Rect(bounds.x0,start,bounds.x1,bounds.y1)
    imgs,paths=materials
    pics=[b for b in imgs if b.intersects(area)]
    if len(pics)!=4 or any(not bounds.contains(b) or b.width<12 or b.height<8 for b in pics):return None
    if any(p.intersects(area) for p in paths):return None
    words=[word[4] for word in labels if area.contains(pdf.Rect(word[:4]))]
    if sorted(words)!=['(1)','(2)','(3)','(4)']:return None
    matches=[]
    for k in "1234":
        label=groups[k][0]
        nearby=[p for p in pics if -2<=p.x0-label.x1<=18 and abs(p.y0-label.y0)<=6]
        if len(nearby)!=1:return None
        box=(label|nearby[0])+(-1,-1,1,1)
        if any(box.intersects(prev) for prev in matches):return None
        matches.append(box)
    target=OUT/"visual_choices"/rid
    target.mkdir(parents=True,exist_ok=True)
    result=[]
    for i,box in enumerate(matches,1):
        path=target/f"{i}.png"
        page.get_pixmap(matrix=pdf.Matrix(2,2),clip=box,alpha=False).save(path)
        result.append(dict(label=str(i),page=page.number+1,rect=list(box),image=path.relative_to(OUT).as_posix()))
    return result


def main():
    state={x["record_id"]:x for x in load(OUT/"cohort.jsonl")}
    papers=defaultdict(list)
    for r in load(OUT/"records.jsonl"):papers[r["source"]["filename"]].append(r)
    with (OUT/"final_records.jsonl").open("w",encoding="utf-8") as result,(OUT/"visual_manifest.jsonl").open("w",encoding="utf-8") as manifest:
        for name,rows in papers.items():
            with pdf.open(ROOT/"data/papers"/name) as doc:
                qs=[dict(question_number=int(r["record_id"].split("-Q")[-1]),anchor=r["source"]["anchor"],start_page=r["source"]["pages"][0],end_page=r["source"]["pages"][-1]) for r in rows]
                plan=plan_regions(doc,qs);cache={}
                common=set.intersection(*[{s for path in doc[i].get_cdrawings() if (s:=signature(path))} for i in range(min(2,len(doc)))])
                for r,q in zip(rows,qs):
                    rid=r["record_id"];entry=state.get(rid)
                    regions,quality=plan[q["question_number"]]
                    if entry and entry["status"]=="unresolved" and entry["reason"]!="question boundary uncertain" and len(regions)==1 and quality=="OK_SINGLE_COLUMN":
                        z=regions[0];page=doc[z.page-1]
                        if z.page not in cache:
                            cache[z.page]=(page.get_text("words"),([pdf.Rect(i["bbox"]) for i in page.get_image_info()],[pdf.Rect(p["rect"])+(-.3,-.3,.3,.3) for p in page.get_cdrawings() if "rect" in p and signature(p) not in common]))
                        data=recover(page,pdf.Rect(z.rect),*cache[z.page],rid)
                        if data:
                            r["evidence"]["printed_options"]=data
                            r["content"]["options"]=[dict(label=o["label"],text="",visual_only=True) for o in data]
                            r["features"]["visual_only_options"]=True
                            entry["status"]="source_images_extracted"
                            print(json.dumps(dict(record_id=rid,paper=name,choices=data)),file=manifest)
                    print(json.dumps(r,ensure_ascii=False),file=result)
    with (OUT/"final_cohort.jsonl").open("w",encoding="utf-8") as f:
        for x in state.values():print(json.dumps(x,ensure_ascii=False),file=f)
if __name__=="__main__":main()
