"""Verify revised option cells against source glyph boundaries, labels and full-page pixels."""
import json,zipfile
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image
import pymupdf as pdf
from scripts.recover_column_choices import ROOT,RUN,DEST,load

def cuts_glyph(box,glyph,gray):
    if not glyph.intersects(box) or box.contains(glyph):return False
    # Font metrics often extend past visible ink. Check the actual glyph pixels before rejecting.
    if glyph.width>50 or glyph.height>80:return True
    ir=(glyph*pdf.Matrix(2,2)).irect & pdf.IRect(0,0,gray.shape[1],gray.shape[0])
    if ir.is_empty:return False
    yy,xx=np.where(gray[ir.y0:ir.y1,ir.x0:ir.x1]<145)
    if not len(xx):return False
    xs=(xx+ir.x0+.5)/2;ys=(yy+ir.y0+.5)/2
    inside=(xs>=box.x0)&(xs<box.x1)&(ys>=box.y0)&(ys<box.y1)
    return bool(inside.any() and not inside.all())


def main():
    audit=load(DEST/"audit.jsonl");new={r["record_id"]:r for r in load(DEST/"records.jsonl")}
    if (DEST/"label_retry.jsonl").exists():
        retry={r["record_id"]:r for r in load(DEST/"label_retry.jsonl")}
        assert set(retry)=={r["record_id"] for r in audit if r["status"]=="label or neighboring content"}
        audit=[retry.get(r["record_id"],r) for r in audit]
        new={r["record_id"]:r for r in load(DEST/"retry_records.jsonl")}
    old={r["record_id"]:r for r in load(RUN/"records.jsonl")}
    expected={r["record_id"] for r in load(RUN/"audit.jsonl") if r["status"]=="no safe horizontal cut" and not r["resolved"]}
    assert len(audit)==len(expected)==1609 and {r["record_id"] for r in audit}==expected and new.keys()==old.keys()
    doc=None;name=None;pg=None
    for row in audit:
        if not row["resolved"]:continue
        rid=row["record_id"]
        if row["paper"]!=name:
            if doc:doc.close()
            name=row["paper"];doc=pdf.open(ROOT/"data/papers"/name);pg=None
        rects=[]
        for c in row["choices"]:
            if pg!=c["page"]:
                pg=c["page"];p=doc[pg-1]
                pix=p.get_pixmap(matrix=pdf.Matrix(2,2),colorspace=pdf.csGRAY,alpha=False)
                gray=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width)
                tp=p.get_textpage()
                glyphs=[pdf.Rect(ch["bbox"]) for b in p.get_text("rawdict",flags=pdf.TEXTFLAGS_RAWDICT & ~pdf.TEXT_PRESERVE_IMAGES)["blocks"] for l in b.get("lines",[]) for s in l["spans"] for ch in s["chars"] if ch["c"].strip()]
            b=pdf.Rect(c["rect"]);rects.append(b)
            if any(cuts_glyph(b,g,gray) for g in glyphs):
                row["resolved"]=False;row["status"]="possible split glyph";break
        if row["resolved"] and any(a.intersects(b) for i,a in enumerate(rects) for b in rects[i+1:]):
            row["resolved"]=False;row["status"]="overlapping cells"
        if not row["resolved"]:new[rid]=old[rid];row["choices"]=[]
    if doc:doc.close()
    passed={r["record_id"] for r in audit if r["resolved"]}
    for rid,r in new.items():
        o=old[rid]
        if rid not in passed:assert r==o
        else:
            assert r["source"]==o["source"] and r["answer"]==o["answer"] and r["content"]["stem_text"]==o["content"]["stem_text"]
            assert [c["label"] for c in r["evidence"]["printed_options"]]==list("1234")
    counts=Counter(r["status"] for r in audit)
    summary=dict(reviewed=len(audit),resolved=len(passed),remaining_in_group=len(audit)-len(passed),remaining_overall=2576-len(passed),statuses=counts)
    with (DEST/"verified_records.jsonl").open("w",encoding="utf8") as f:
        for r in new.values():print(json.dumps(r,ensure_ascii=False),file=f)
    with (DEST/"verified_audit.jsonl").open("w",encoding="utf8") as f:
        for r in audit:print(json.dumps(r),file=f)
    (DEST/"summary.json").write_text(json.dumps(summary,indent=2));print(summary,flush=True)
if __name__=="__main__":main()
