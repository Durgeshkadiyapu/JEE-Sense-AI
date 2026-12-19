"""Inspect option labels in their page positions and flag embedded visual material."""
from collections import defaultdict
import json
import re

import pymupdf as pdf

from scripts.audit_pdf_fidelity import ROOT, DEST, compact
from src.sense_ai.crops import plan_regions


def main(source=ROOT/"output/records.jsonl", destination=DEST/"layout_audit.jsonl", cohort=None):
    papers=defaultdict(list)
    for line in source.open(encoding="utf-8"):
        x=json.loads(line)
        papers[x["source"]["filename"]].append(x)
    with destination.open("w",encoding="utf-8") as out:
        for name,rows in papers.items():
            with pdf.open(ROOT/"data/papers"/name) as doc:
                qs=[dict(question_number=int(x["record_id"].split("-Q")[-1]),anchor=x["source"]["anchor"],start_page=x["source"]["pages"][0],end_page=x["source"]["pages"][-1]) for x in rows]
                plan=plan_regions(doc,qs)
                cache={}
                for x,q in zip(rows,qs):
                    if cohort is not None and x["record_id"] not in cohort:
                        continue
                    regions,quality=plan[q["question_number"]]
                    anchors=defaultdict(list)
                    graphic=False
                    for region in regions:
                        page=doc[region.page-1]
                        if region.page not in cache:
                            words=page.get_text("words")
                            boxes=[pdf.Rect(i["bbox"]) for i in page.get_image_info()]
                            boxes.extend(pdf.Rect(i["rect"]) for i in page.get_cdrawings() if i.get("rect") and len(i.get("items",[]))>=3)
                            cache[region.page]=(words,boxes,page.get_textpage())
                        words,boxes,tp=cache[region.page]
                        rect=pdf.Rect(region.rect)
                        graphic |= any(b.width>=18 and b.height>=12 and rect.contains(b) for b in boxes)
                        for w in words:
                            m=re.fullmatch(r"\(([1-4])\)",w[4])
                            if m and rect.contains(pdf.Point(w[0]+1,(w[1]+w[3])/2)):
                                anchors[m[1]].append((region.page,pdf.Rect(w[:4]),rect))
                    options=x["content"]["options"]
                    status="not_mcq"
                    if x["content"]["type"]=="MCQ":
                        status="layout_unresolved"
                        if len(regions)==1 and len(options)==4 and all(len(anchors[k])==1 for k in "1234") and quality=="OK_SINGLE_COLUMN":
                            matches=[]
                            for o in options:
                                if o["label"] not in "1234" or len(o["label"])!=1:break
                                pg,box,rect=anchors[o["label"]][0]
                                right=rect.x1;bottom=rect.y1
                                for k in "1234":
                                    _,other,_=anchors[k][0]
                                    if abs(other.y0-box.y0)<=4 and other.x0>box.x0+8:right=min(right,other.x0-1)
                                    if other.y0>box.y0+5:bottom=min(bottom,other.y0-1)
                                clip=pdf.Rect(box.x0-2,box.y0-4,right,bottom)
                                text=cache[pg][2].extractTextbox(clip)
                                matches.append(bool(o["text"].strip()) and compact(o["text"]) in compact(text))
                            status="four_labeled_regions_match" if len(matches)==4 and all(matches) else "label_content_review"
                    print(json.dumps(dict(record_id=x["record_id"],option_layout=status,graphic_candidate=graphic,extractor_figure_flag=x["features"]["has_figure"])),file=out)
if __name__=="__main__":
    main()
