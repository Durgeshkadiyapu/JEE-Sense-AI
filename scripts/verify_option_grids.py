"""Audit each saved answer cell against a fresh full-page render and its printed label."""
from collections import Counter
import json
import re
import numpy as np
import pymupdf as pdf
from PIL import Image
from scripts.recover_option_grids import ROOT, OUT, RUN, load, signature, watermark_shapes


def text_value(cell, spans, graphics, words, label):
    if any(cell.intersects(g) for g in graphics):return None
    visible=[s for s in spans if s["text"].strip() and cell.contains(pdf.Point(*s["origin"]))]
    if not visible or any(s["flags"]&1 for s in visible):return None
    origins=[s["origin"][1] for s in visible]
    if max(origins)-min(origins)>1.4:
        # Recover ordinary wrapped prose only. Stacked expressions stay image-backed.
        groups=[]
        for span in sorted(visible,key=lambda s:(s["origin"][1],s["origin"][0])):
            if not groups or span["origin"][1]-groups[-1][0]["origin"][1]>1.4:
                groups.append([])
            groups[-1].append(span)
        if any(b[0]["origin"][1]-a[0]["origin"][1]<.85*max(s["size"] for s in a) for a,b in zip(groups,groups[1:])):return None
        lines=[];used=set()
        inside=[w for w in words if cell.contains(pdf.Rect(w[:4]))]
        for group in groups:
            boxes=[pdf.Rect(s["bbox"]) for s in group]
            matches=[(i,w) for i,w in enumerate(inside) if any(b.contains(((w[0]+w[2])/2,(w[1]+w[3])/2)) for b in boxes)]
            if any(i in used for i,w in matches):return None
            used.update(i for i,w in matches)
            line=" ".join(w[4] for i,w in sorted(matches,key=lambda pair:pair[1][0]))
            transcript="".join(s["text"] for s in sorted(group,key=lambda s:s["origin"][0]))
            if "".join(line.split())!="".join(transcript.split()):return None
            lines.append(line)
        joined=" ".join(lines)
        if len(used)!=len(inside) or not joined.startswith(label):return None
        value=joined[len(label):].strip()
        if not re.fullmatch(r"[A-Za-z\s,.;:'’()\-]+",value):return None
        return value
    ws=sorted([w for w in words if cell.contains(pdf.Rect(w[:4]))],key=lambda w:w[0])
    seq=" ".join(w[4] for w in ws)
    if not seq.startswith(label):return None
    transcript="".join(s["text"] for s in sorted(visible,key=lambda s:s["origin"][0]))
    norm=lambda s:"".join(s.split())
    if norm(seq)!=norm(transcript):return None
    value=seq[len(label):].strip()
    return value if value and not re.search(r"[\ufffd\ue000-\uf8ff]",value) else None


def main():
    results=load(RUN/"pass1.jsonl")
    if (RUN/"retry.jsonl").exists():
        retry={r["record_id"]:r for r in load(RUN/"retry.jsonl")}
        assert set(retry)=={r["record_id"] for r in results if not r["choices"]}
        results=[retry.get(r["record_id"],r) for r in results]
    original=load(OUT/"audited_records.jsonl")
    lookup={r["record_id"]:r for r in original}
    old=load(OUT/"audit_after.jsonl")
    targeted={r["record_id"] for r in old if r["status"]=="unresolved" and r["audit_after"]=="unresolved" and r["reason"] in {"graphic or rule intersects choices","word and region readings differ"}}
    assert {r["record_id"] for r in results}==targeted and len(results)==4019
    doc=None;name=None;pg=None;counts=Counter()
    with (RUN/"audit.jsonl").open("w",encoding="utf8") as log:
        for row in results:
            rid=row["record_id"];accepted=False
            if row["choices"]:
                if name!=row["paper"]:
                    if doc:doc.close()
                    name=row["paper"];doc=pdf.open(ROOT/"data/papers"/name);pg=None
                    common=set.intersection(*[{s for v in doc[i].get_cdrawings() if (s:=signature(v))} for i in range(min(len(doc),2))])
                num=row["choices"][0]["page"]
                if pg!=num:
                    pg=num;p=doc[num-1]
                    pix=p.get_pixmap(matrix=pdf.Matrix(2,2),alpha=False)
                    full=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width,3)
                    textpage=p.get_textpage()
                    words=textpage.extractWORDS()
                    spans=[s for b in p.get_text("dict",flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)["blocks"] for l in b.get("lines",[]) for s in l["spans"]]
                    graphics=[pdf.Rect(i["bbox"]) for i in p.get_image_info()]
                    graphics.extend(pdf.Rect(v["rect"])+(-.3,-.3,.3,.3) for v in watermark_shapes(p) if signature(v) not in common)
                accepted=True;opts=[];rects=[]
                for c in row["choices"]:
                    box=pdf.Rect(c["rect"]);rects.append(box);ir=(box*pdf.Matrix(2,2)).irect
                    expected=full[ir.y0:ir.y1,ir.x0:ir.x1]
                    with Image.open(RUN/c["image"]) as img:actual=np.asarray(img.convert("RGB"))
                    labels=re.findall(r"\(([1-4])\)",textpage.extractTextbox(box))
                    if labels!=[c["label"]] or actual.shape!=expected.shape:
                        accepted=False;row["status"]="independent label or shape check failed";break
                    ink=(actual.min(2)<160)|(expected.min(2)<160)
                    if not ink.any() or (np.abs(actual[ink].astype(int)-expected[ink].astype(int)).max(1)>16).mean()>.01:
                        accepted=False;row["status"]="independent render mismatch";break
                    text=text_value(box,spans,graphics,words,"("+c["label"]+")")
                    opts.append(dict(label=c["label"],text=text or "",visual_only=text is None))
                if accepted and any(a.intersects(b) for i,a in enumerate(rects) for b in rects[i+1:]):
                    accepted=False;row["status"]="overlapping option rectangles"
                if accepted:
                    rec=lookup[rid]
                    row["before"]=rec["content"]["options"];row["after"]=opts
                    rec["content"]["options"]=opts
                    rec["evidence"]["printed_options"]=row["choices"]
                    rec["features"]["visual_only_options"]=any(o["visual_only"] for o in opts)
                    row["status"]="text_and_images" if all(o["text"] for o in opts) else "image_backed"
            row["resolved"]=accepted
            counts[row["group"],row["status"]]+=1
            print(json.dumps(row,ensure_ascii=False),file=log)
    if doc:doc.close()
    with (RUN/"records.jsonl").open("w",encoding="utf8") as out:
        for rec in original:print(json.dumps(rec,ensure_ascii=False),file=out)
    print(counts)
if __name__=="__main__":main()
