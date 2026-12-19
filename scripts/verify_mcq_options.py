"""Re-open the source PDFs and validate labeled image bytes independently."""
import json
from collections import Counter
import zipfile
import numpy as np
import pymupdf as pdf
from PIL import Image
from scripts.repair_mcq_options import ROOT, DEST, OUT, load


def check_text(doc, record):
    n=int(record["record_id"].split("-Q")[-1])
    lo,hi=record["source"]["pages"]
    page=doc[hi-1]
    top=0
    if hi==lo:
        starts=page.search_for(f"Q{n}.")
        if len(starts)!=1:return False
        top=starts[0].y0-2
    ends=[b.y0 for b in page.search_for(f"Q{n+1}.") if b.y0>top+4]
    bottom=min(ends or [page.rect.height])
    marks={}
    for k in "1234":
        hits=[b for b in page.search_for(f"({k})") if top<b.y0<bottom]
        if len(hits)!=1:return False
        marks[k]=hits[0]
    for o in record["content"]["options"]:
        box=marks[o["label"]]
        right=min([b.x0-1 for b in marks.values() if abs(b.y0-box.y0)<=4 and b.x0>box.x0+8]+[page.rect.width])
        down=min([b.y0-1 for b in marks.values() if b.y0>box.y0+5]+[bottom])
        t=page.get_text("text",clip=pdf.Rect(box.x0-2,box.y0-4,right,down))
        norm=lambda s:"".join(s.split())
        if norm("("+o["label"]+")"+o["text"]) not in norm(t):return False
    return True


def main():
    older={r["record_id"]:r for r in load(DEST/"layout_audit.jsonl") if r["option_layout"] in ("layout_unresolved","label_content_review")}
    cohort={r["record_id"]:r for r in load(OUT/"final_cohort.jsonl")}
    rerun={r["record_id"]:r for r in load(OUT/"rerun_layout.jsonl")}
    assert set(older)==set(cohort)==set(rerun)
    original={r["record_id"]:r for r in load(DEST/"records_repaired.jsonl")}
    final=load(OUT/"final_records.jsonl")
    assert len(final)==len(original)==len({r["record_id"] for r in final})
    reports={}
    doc=None
    name=None
    last_pg=None
    for v in load(OUT/"visual_manifest.jsonl"):
        if name!=v["paper"]:
            if doc:doc.close()
            name=v["paper"]
            doc=pdf.open(ROOT/"data/papers"/name)
            last_pg=None
        verified=[]
        for c in v["choices"]:
            pg=c["page"]
            if last_pg!=pg:
                pix=doc[pg-1].get_pixmap(matrix=pdf.Matrix(2,2),alpha=False)
                full=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width,3)
                last_pg=pg
            rect=pdf.Rect(c["rect"])
            label=doc[pg-1].get_textbox(rect).strip()
            ir=(rect*pdf.Matrix(2,2)).irect
            ref=full[ir.y0:ir.y1,ir.x0:ir.x1].astype(np.int16)
            with Image.open(OUT/c["image"]) as img:actual=np.asarray(img.convert("RGB")).astype(np.int16)
            if ref.shape!=actual.shape:continue
            mask=(ref.min(2)<160)|(actual.min(2)<160)
            error=float((np.max(np.abs(ref-actual),axis=2)[mask]>16).mean()) if mask.any() else 1
            if label=="("+c["label"]+")" and error<=0.015:verified.append(c["label"])
        reports[v["record_id"]]=verified==list("1234")
    if doc:doc.close()
    doc=None;name=None
    counts=Counter()
    with (OUT/"audited_records.jsonl").open("w",encoding="utf8") as result,(OUT/"audit_after.jsonl").open("w",encoding="utf8") as audit:
        for record in final:
            rid=record["record_id"];old=original[rid]
            assert old["answer"]==record["answer"] and old["source"]==record["source"]
            if rid not in older:
                assert record==old
            else:
                row=cohort[rid]
                if row["status"]=="source_images_extracted" and reports.get(rid):
                    final_status="verified_image_options"
                elif row["status"]=="source_text_confirmed":
                    if row["paper"]!=name:
                        if doc:doc.close()
                        name=row["paper"];doc=pdf.open(ROOT/"data/papers"/name)
                    if check_text(doc,record):
                        final_status="verified_text_options"
                    else:
                        final_status="unresolved"
                        record=old
                else:
                    final_status="unresolved"
                    record=old
                counts[final_status]+=1
                row.update(audit_after=final_status,original_text_check_after=rerun[rid]["option_layout"])
                print(json.dumps(row,ensure_ascii=False),file=audit)
            print(json.dumps(record,ensure_ascii=False),file=result)
    counts["cohort_size"]=len(cohort)
    counts["original_text_check_matched"]=sum(r["option_layout"]=="four_labeled_regions_match" for r in rerun.values())
    (OUT/"summary.json").write_text(json.dumps(counts,indent=2))
    print(dict(counts))
if __name__=="__main__":main()
