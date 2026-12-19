"""Recover uncomplicated printed choices and retain the PDF evidence for all exceptions."""
from collections import Counter, defaultdict
import json
import re
from pathlib import Path

import pymupdf as pdf

from scripts.audit_pdf_fidelity import ROOT, DEST
from src.sense_ai.crops import plan_regions

OUT = DEST / "option_repair"
MARK = re.compile(r"^\(([1-4])\)")
WATERMARK = {(82,537,933), (78,122,192)}


def load(path):
    with path.open(encoding="utf-8") as source:
        return [json.loads(line) for line in source]


def signature(draw):
    color = tuple(round(c*1000) for c in (draw.get("fill") or ()))
    if color in WATERMARK and draw.get("type") == "f":
        return (color, tuple(round(c,1) for c in draw["rect"]), len(draw["items"]))
    return None


class SourcePage:
    def __init__(self, page, common):
        self.text = page.get_textpage()
        self.words = self.text.extractWORDS()
        self.labels = [(m[1],pdf.Rect(w[:4])) for w in self.words if (m:=MARK.match(w[4]))]
        self.spans = [s for b in self.text.extractDICT()["blocks"] for line in b.get("lines",[]) for s in line["spans"]]
        self.graphics = [pdf.Rect(im["bbox"]) for im in page.get_image_info()]
        for path in page.get_cdrawings():
            if "rect" in path and signature(path) not in common:
                b=pdf.Rect(path["rect"])
                self.graphics.append(b+(-0.3,-0.3,0.3,0.3))


def normalized(t):
    return "".join(t.split())


def read_choices(regions,pages):
    marks=defaultdict(list)
    for region in regions:
        for k,b in pages[region.page].labels:
            if pdf.Rect(region.rect).contains((b.x0+1,(b.y0+b.y1)/2)):
                marks[k].append((region.page,b))
    if any(len(marks[k])!=1 for k in "1234"):
        return None,"ambiguous printed labels"
    if len({marks[k][0][0] for k in "1234"})!=1:
        return None,"choices span pages"
    pg,first=marks["1"][0]
    if pg!=regions[-1].page:
        return None,"continuation after choices"
    page=pages[pg];bounds=pdf.Rect(regions[-1].rect)
    options=[]
    for k in "1234":
        _,b=marks[k][0]
        right=bounds.x1;bottom=bounds.y1
        for h in "1234":
            _,other=marks[h][0]
            if abs(other.y0-b.y0)<=4 and other.x0>b.x0+8:right=min(right,other.x0-1)
            if other.y0>b.y0+5:bottom=min(bottom,other.y0-1)
        cell=pdf.Rect(b.x0-2,b.y0-4,right,bottom)
        if any(cell.intersects(obj) for obj in page.graphics):
            return None,"graphic or rule intersects choices"
        ws=[w for w in page.words if cell.contains(((w[0]+w[2])/2,(w[1]+w[3])/2))]
        if not ws:return None,"empty choice"
        if any(w[0]<cell.x0-1 or w[2]>cell.x1+1 for w in ws):return None,"column overlap"
        ws.sort(key=lambda w:w[0])
        if max(w[1] for w in ws)-min(w[1] for w in ws)>2.8:
            return None,"multiline or stacked notation"
        spans=[s for s in page.spans if cell.intersects(pdf.Rect(s["bbox"])) and s["text"].strip()]
        if any(s["flags"]&1 for s in spans):return None,"raised notation"
        text=" ".join(w[4] for w in ws)
        prefix="("+k+")"
        if not text.startswith(prefix):return None,"label position ambiguous"
        value=text[len(prefix):].strip()
        if not value or re.search(r"\([1-4]\)|\ufffd|[\ue000-\uf8ff]",value):
            return None,"missing or mixed choice"
        if normalized(page.text.extractTextbox(cell))!=normalized(prefix+value):
            return None,"word and region readings differ"
        options.append(dict(label=k,text=value,visual_only=False))
    if len({normalized(o["text"]) for o in options})!=4:
        return None,"indistinguishable choices"
    return options,"four labeled source regions agree"


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    prior={x["record_id"]:x for x in load(DEST/"layout_audit.jsonl")}
    boundary={x["record_id"] for x in load(DEST/"audit.jsonl") if "boundary_review" in x["flags"]}
    papers=defaultdict(list)
    for r in load(DEST/"records_repaired.jsonl"):papers[r["source"]["filename"]].append(r)
    counts=Counter()
    with (OUT/"records.jsonl").open("w",encoding="utf-8") as out,(OUT/"cohort.jsonl").open("w",encoding="utf-8") as log:
        for name,rows in papers.items():
            qs=[dict(question_number=int(r["record_id"].split("-Q")[-1]),anchor=r["source"]["anchor"],start_page=r["source"]["pages"][0],end_page=r["source"]["pages"][-1]) for r in rows]
            with pdf.open(ROOT/"data/papers"/name) as doc:
                plan=plan_regions(doc,qs); pages={}
                common=set.intersection(*[{s for path in doc[i].get_cdrawings() if (s:=signature(path))} for i in range(min(2,len(doc)))])
                for r,q in zip(rows,qs):
                    rid=r["record_id"];initial=prior[rid]["option_layout"]
                    if initial in {"label_content_review","layout_unresolved"}:
                        regions,quality=plan[q["question_number"]]
                        for z in regions:
                            if z.page not in pages:pages[z.page]=SourcePage(doc[z.page-1],common)
                        opts,why=(None,"question boundary uncertain") if rid in boundary or quality!="OK_SINGLE_COLUMN" else read_choices(regions,pages)
                        entry=dict(record_id=rid,previous=initial,reason=why,paper=name,pages=r["source"]["pages"],source_crop=r["evidence"]["crop_files"],figure_flag=r["features"]["has_figure"])
                        if opts:
                            entry["before"]=r["content"]["options"];entry["after"]=opts
                            r["content"]["options"]=opts
                        entry["status"]="source_text_confirmed" if opts else "unresolved"
                        counts[entry["status"]]+=1
                        print(json.dumps(entry,ensure_ascii=False),file=log)
                    print(json.dumps(r,ensure_ascii=False),file=out)
    print(dict(counts))
if __name__=="__main__":main()
