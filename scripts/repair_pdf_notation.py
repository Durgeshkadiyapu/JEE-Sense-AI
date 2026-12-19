"""Recover explicit exponents where a complete option matches one native PDF line.

Run after audit_pdf_fidelity. Original records, answer keys and review tiers are
preserved. Every replacement is journaled alongside the candidate export.
"""
from collections import defaultdict
import json
from pathlib import Path
import re

import pymupdf as pdf

from scripts.audit_pdf_fidelity import DEST, ROOT


def flat(text):
    return "".join(text.split())


def options_from_page(page):
    result = defaultdict(set)
    for block in page.get_text("dict", flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)["blocks"]:
        for line in block.get("lines", []):
            spans = line["spans"]
            if not any(s["flags"] & 1 for s in spans):
                continue
            text = "".join(s["text"] for s in spans)
            match = re.match(r"^\s*\(([1-4])\)\s*", text)
            start = match.end() if match else 0
            offset = 0
            rebuilt = []
            for span in spans:
                token = span["text"]
                visible = token[max(0, start-offset):]
                offset += len(token)
                if not visible:
                    continue
                if span["flags"] & 1:
                    exponent = visible.strip()
                    if not re.fullmatch(r"[\w()+−.\-]{1,18}", exponent) or not rebuilt:
                        break
                    visible = "^(" + exponent.strip() + ")"
                rebuilt.append(visible)
            else:
                rendered = "".join(rebuilt).strip()
                if "^(" in rendered:
                    result[flat(text[start:])].add((rendered, match[1] if match else None, tuple(line["bbox"])))
    return result


def main():
    import hashlib
    from src.sense_ai.crops import plan_regions
    originals = defaultdict(list)
    for line in (ROOT/"output/records.jsonl").open(encoding="utf-8"):
        item=json.loads(line)
        s=item["source"]
        originals[s["filename"]].append(dict(question_number=int(item["record_id"].split("-Q")[-1]),anchor=s["anchor"],start_page=s["pages"][0],end_page=s["pages"][-1]))
    with (DEST/"layout_audit.jsonl").open(encoding="utf-8") as layout_file:
        layout={x["record_id"]:x["option_layout"] for x in map(json.loads, layout_file)}
    reviews=json.loads((ROOT/"app/api/v1/endpoints/mock_reviews.json").read_text(encoding="utf-8"))
    reviews.update(json.loads((ROOT/"scripts/reviewed_extraction_corrections.json").read_text(encoding="utf-8")))
    current = None
    doc = None
    cache = {}
    with (DEST/"records.jsonl").open(encoding="utf-8") as source, (DEST/"records_repaired.jsonl").open("w",encoding="utf-8") as output, (DEST/"notation_changes.jsonl").open("w",encoding="utf-8") as log:
        for line in source:
            record=json.loads(line)
            name=record["source"]["filename"]
            if name!=current:
                if doc: doc.close()
                doc=pdf.open(ROOT/"data"/"papers"/name)
                cache={}
                region_plan=plan_regions(doc, originals[name])
                current=name
            lo,hi=record["source"]["pages"]
            rid=record["record_id"]
            content=record["content"]
            digest=hashlib.sha256(json.dumps([content["stem_text"].strip(),content["options"],record["answer"]["raw"],record["source"],content["type"]],ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
            reviewed=reviews.get(rid,{})
            if reviewed.get("digest")!=digest:
                reviewed={}
            if reviewed.get("stem"):
                log.write(json.dumps(dict(record_id=rid,field="stem",before=content["stem_text"],after=reviewed["stem"],method="reviewed_transcription"))+"\n")
                content["stem_text"]=reviewed["stem"]
            regions,quality=region_plan[int(rid.split("-Q")[-1])]
            for i,opt in enumerate(content["options"]):
                before=opt["text"]
                if reviewed.get("option_texts"):
                    opt["text"]=reviewed["option_texts"][i]
                    if opt["text"]!=before:
                        log.write(json.dumps(dict(record_id=rid,option=opt["label"],before=before,after=opt["text"],method="reviewed_transcription"))+"\n")
                    continue
                if reviewed or quality!="OK_SINGLE_COLUMN" or layout[rid]!="four_labeled_regions_match" or re.search(r"\([1-4]\)\s+\S",before):
                    continue
                proposals=set()
                for pg in range(lo-1,hi):
                    if pg not in cache: cache[pg]=options_from_page(doc[pg])
                    clip=next(pdf.Rect(r.rect) for r in regions if r.page==pg+1)
                    proposals.update(v for v,label,bbox in cache[pg].get(flat(before),()) if label in (None,opt["label"]) and clip.contains(pdf.Rect(bbox)))
                if len(proposals)==1:
                    after=proposals.pop()
                    opt["text"]=after
                    log.write(json.dumps(dict(record_id=record["record_id"], option=opt["label"],before=before,after=after,source=name,pages=[lo,hi]))+"\n")
            output.write(json.dumps(record,ensure_ascii=False)+"\n")
    if doc:doc.close()


if __name__=="__main__":
    main()
