"""Audit PDF evidence and emit an enriched JSONL alongside the original corpus.

Run from the repository root with python -m scripts.audit_pdf_fidelity.
Requires the local input PDFs and output/records.jsonl.
"""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

import pymupdf as pdf
from PIL import Image

from src.sense_ai.crops import plan_regions

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "output" / "pdf_fidelity"
LABEL = re.compile(r"(?m)^[^\S\n]*Q[^\S\n]*([1-9]\d*)[^\S\n]*\.")
KEY = re.compile(r"(?m)^\s*(\d+)\.\s*\(([^()\n]+)\)\s*$")


def compact(text):
    return "".join(text.split()).casefold()


def main():
    by_hash = defaultdict(list)
    originals = ROOT / "output" / "records.jsonl"
    for line in originals.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        by_hash[record["source"]["sha256"]].append(record)
    papers = defaultdict(list)
    for path in sorted((ROOT / "data/papers").glob("*.pdf")):
        papers[hashlib.sha256(path.read_bytes()).hexdigest()].append(path)
    if set(by_hash) - papers.keys():
        raise ValueError("Missing source PDF")
    DEST.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    inventory = []
    with (DEST / "audit.jsonl").open("w", encoding="utf-8") as audit, (DEST / "records.jsonl").open("w", encoding="utf-8") as enriched:
        for sha, paths in papers.items():
            rows = by_hash[sha]
            with pdf.open(paths[0]) as doc:
                texts = [page.get_text() for page in doc]
                labels = {int(n) for text in texts for n in LABEL.findall(text)}
                keys = defaultdict(set)
                key_section = False
                for text in texts:
                    header = re.search(r"ANSWER\s+KEYS?", text, re.I)
                    if header:
                        key_section = True
                        text = text[header.end():]
                    if key_section:
                        for n, value in KEY.findall(text):
                            keys[int(n)].add(value.strip())
                qs = []
                for x in rows:
                    s = x["source"]
                    qs.append(dict(question_number=int(x["record_id"].split("-Q")[-1]), anchor=s["anchor"], start_page=s["pages"][0], end_page=s["pages"][-1]))
                ids = {q["question_number"] for q in qs}
                inventory.append(dict(files=[p.name for p in paths], pages=len(doc), records=len(rows), detectable_labels_without_records=sorted(labels-ids), key_numbers_without_records=sorted(keys.keys()-ids), text_characters=sum(len(t.strip()) for t in texts)))
                plan = plan_regions(doc, qs)
                images = {}
                folder = DEST / "crops" / sha[:16]
                folder.mkdir(parents=True, exist_ok=True)
                for x,q in zip(rows,qs):
                    n=q["question_number"]
                    regions,layout=plan[n]
                    parts=[]
                    fragments=[]
                    for region in regions:
                        page=doc[region.page-1]
                        rect=pdf.Rect(region.rect) & page.rect
                        for heading in page.search_for("ANSWER KEYS"):
                            if rect.y0 < heading.y0 < rect.y1:
                                rect.y1=heading.y0-1
                        if rect.is_empty:
                            continue
                        fragments.append(page.get_textbox(rect))
                        if region.page not in images:
                            if len(images)>3:
                                images.clear()
                            pix=page.get_pixmap(matrix=pdf.Matrix(1.75,1.75),alpha=False)
                            images[region.page]=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
                        parts.append(images[region.page].crop(tuple(round(v*1.75) for v in rect)))
                    region_text="\n".join(fragments)
                    flags=[]
                    found=[int(i) for i in LABEL.findall(region_text)]
                    if found != [n] or layout=="COLUMN_RISK" or not parts:
                        flags.append("boundary_review")
                    body=compact(region_text)
                    stem=x["content"]["stem_text"]
                    if not stem.strip() or compact(stem) not in body:
                        flags.append("stem_review")
                    opts=x["content"]["options"]
                    if x["content"]["type"]=="MCQ" and (len(opts)!=4 or any(not o["text"].strip() or compact(o["text"]) not in body for o in opts)):
                        flags.append("options_review")
                    if keys[n]!={str(x["answer"]["raw"])}:
                        flags.append("key_mismatch" if keys[n] else "key_unconfirmed")
                    if x["features"]["has_figure"]:
                        flags.append("figure_review")
                    if x["features"]["formula_regions"] or not x["content"]["math_verified"]:
                        flags.append("notation_unverified")
                    if parts:
                        img=Image.new("RGB",(max(p.width for p in parts),sum(p.height for p in parts)),"white")
                        y=0
                        for part in parts:
                            img.paste(part,(0,y));y+=part.height
                        target=folder/f"Q{n:03}.png"
                        img.save(target,compress_level=2)
                        x["evidence"]["crop_files"]=[target.relative_to(DEST).as_posix()]
                        counts["source_crop"]+=1
                    counts.update(flags)
                    counts["records"]+=1
                    entry=dict(record_id=x["record_id"],paper=x["source"]["filename"],pages=x["source"]["pages"],flags=flags,printed_key_candidates=sorted(keys[n]),crop=x["evidence"]["crop_files"],status="automated_review_pending")
                    audit.write(json.dumps(entry)+"\n")
                    enriched.write(json.dumps(x,ensure_ascii=False)+"\n")
    (DEST/"papers.json").write_text(json.dumps(inventory,indent=2))
    (DEST/"summary.json").write_text(json.dumps(counts,indent=2))
    print(dict(counts))


if __name__=="__main__":
    main()
