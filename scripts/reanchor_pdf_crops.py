"""Re-anchor anomalous crops at visible question labels and keep an audit trail."""
import json
import os

import pymupdf as pdf
from PIL import Image
from scripts.audit_pdf_fidelity import ROOT, DEST


def main():
    fixed={}
    audit=DEST/"audit.jsonl"
    for line in audit.open(encoding="utf-8"):
        row=json.loads(line)
        if "boundary_review" not in row["flags"]:continue
        rid=row["record_id"]
        n=int(rid.split("-Q")[-1])
        with pdf.open(ROOT/"data/papers"/row["paper"]) as doc:
            start=row["pages"][0]-1
            hits=doc[start].search_for(f"Q{n}.")
            if len(hits)!=1:continue
            parts=[]
            for j in range(start,min(len(doc),max(row["pages"])+1)):
                page=doc[j];top=hits[0].y0-2 if j==start else 62
                stops=[b.y0-1 for token in (f"Q{n+1}.","ANSWER KEYS") for b in page.search_for(token) if b.y0>top+2 or j>start]
                bottom=min(stops or [page.rect.height-20])
                if bottom>top+4:
                    pix=page.get_pixmap(matrix=pdf.Matrix(1.75,1.75),clip=pdf.Rect(0,top,page.rect.width,bottom))
                    parts.append(Image.frombytes("RGB",(pix.width,pix.height),pix.samples))
                if stops:break
            if not parts:continue
            image=Image.new("RGB",(max(p.width for p in parts),sum(p.height for p in parts)),"white")
            y=0
            for part in parts:image.paste(part,(0,y));y+=part.height
            path=DEST/"crops"/rid.split("-")[0]/(rid.split("-")[1]+".png")
            image.save(path)
            fixed[rid]=path.relative_to(DEST).as_posix()
    for name in ["audit.jsonl","records.jsonl"]:
        path=DEST/name;temp=path.with_suffix(".new")
        with path.open(encoding="utf-8") as inp,temp.open("w",encoding="utf-8") as out:
            for line in inp:
                row=json.loads(line);rid=row["record_id"]
                if rid in fixed:
                    if name=="audit.jsonl":
                        row["crop"]=[fixed[rid]]
                        row["boundary_action"]="reanchored at printed label; verify extent visually"
                    else:row["evidence"]["crop_files"]=[fixed[rid]]
                print(json.dumps(row,ensure_ascii=False),file=out)
        os.replace(temp,path)
    summary=DEST/"summary.json"
    stats=json.loads(summary.read_text(encoding="utf-8"))
    with audit.open(encoding="utf-8") as rows:
        stats["source_crop"]=sum(bool(row["crop"]) for row in map(json.loads,rows))
    stats["boundary_reanchored"]=len(fixed)
    summary.write_text(json.dumps(stats,indent=2),encoding="utf-8")
    print("Re-anchored",len(fixed))


if __name__=="__main__":main()
