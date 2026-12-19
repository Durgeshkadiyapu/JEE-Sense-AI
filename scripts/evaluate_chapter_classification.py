"""Read-only database evaluation. Run from the project with its local embeddings cache."""
import asyncio
import csv
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

import asyncpg
import numpy as np
import pymupdf
from fastembed import TextEmbedding
from classify_and_score import (MATH_SIGNATURES, PHYSICS_SIGNATURES, CHEMISTRY_SIGNATURES,
                                asyncpg_dsn, determine_subject)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/chapter_evaluation"
RULES = {1: MATH_SIGNATURES, 2: PHYSICS_SIGNATURES, 3: CHEMISTRY_SIGNATURES}


def original_chapter_rule(subject, text):
    # Frozen comparator used in the December 8 benchmark, including its zero-score tie.
    return max(RULES[subject], key=lambda cid: sum(
        len(word) for word in RULES[subject][cid] if word in text.lower()))


def syllabus_units():
    path = ROOT / "data/reference/jee_syllabus.pdf"
    with pymupdf.open(path) as pdf:
        text = "\n".join(pdf[i].get_text() for i in range(11))
    pattern = r"(?im)^(?:MATHEMATICS\s+)?UNITS?\s*(\d+|I)\s*:\s*"
    heads = list(re.finditer(pattern, text))
    numbers = [1 if m[1].upper() == "I" else int(m[1]) for m in heads]
    assert numbers == list(range(1,15))+2*list(range(1,21)), numbers
    return [text[m.end():heads[i+1].start() if i+1<len(heads) else len(text)].strip()
            for i,m in enumerate(heads)]


def tfidf(documents):
    counts = [Counter(re.findall(r"[a-z0-9]+", text.casefold())) for text in documents]
    df = Counter(word for d in counts[:54] for word in d)
    words = list(df)
    matrix = np.array([[d[w]*(1+math.log(55/(1+df[w]))) for w in words] for d in counts])
    return normalize(matrix)


def normalize(matrix):
    return matrix / np.maximum(np.linalg.norm(matrix,axis=1,keepdims=True),1e-12)


def fit_heads_by_paper(vectors, gold):
    """Ridge classification head with one syllabus example per unit. Hold out whole papers."""
    from scipy.linalg import solve
    labels = np.array([r["chapter_id"] for r in gold])
    papers = np.array([r["paper"] for r in gold])
    anchors = np.eye(54)
    scores = np.empty((len(gold), 54))
    for paper in sorted(set(papers)):
        train = (papers != paper) & (labels > 0)
        x = np.vstack([vectors[:54], vectors[54:][train]])
        targets = np.vstack([anchors, anchors[labels[train]-1]])
        weights = solve(x @ x.T + np.eye(len(x)), targets, assume_a="pos")
        scores[papers == paper] = (vectors[54:][papers == paper] @ x.T) @ weights
    return scores


def write_table(name, rows):
    with (OUT/name).open("w", newline="",encoding="utf8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


async def evaluate():
    gold=json.loads((OUT/"reference.json").read_text())
    seed=json.loads((ROOT/"scripts/syllabus_seed.json").read_text())["chapters"]
    conn=await asyncpg.connect(asyncpg_dsn())
    try:
        chapters=await conn.fetch("SELECT id,subject_id,name FROM chapters ORDER BY id")
        assert [dict(c) for c in chapters]==seed, "Database and seed taxonomy disagree"
        records=await conn.fetch("SELECT record_id, question_number,question_text,options,subject_id,chapter_id FROM questions")
    finally:
        await conn.close()
    lookup={r["record_id"]:r for r in records}
    bank=ROOT/"output/source_question_bank"
    ledger={}
    for p in sorted((bank/"reviews").glob("question-review-batch-*.json")):
        ledger.update(json.loads(p.read_text(encoding="utf8")))
    for g in gold:
        d=ledger[g["record_id"]]
        assert d["status"]=="approved" and d["sha256"]==g["pixel_sha256"]
    def raw(r): return (r["question_text"] or "")+" "+(r["options"] or "")
    def body(r):
        stem=re.sub(r"^\s*Q\s*\d+\s*[.)]?\s*","",r["question_text"] or "",flags=re.I)
        options=json.loads(r["options"] or "[]")
        return stem+" "+" ".join(str(opt.get("text","")) for opt in options)
    fallback=Counter()
    for r in records:
        text=raw(r)
        s=determine_subject(r["question_number"] or 1,text)
        if not any(k in text.lower() for kws in RULES[s].values() for k in kws):
            fallback["corpus"]+=1
            if ledger.get(r["record_id"],{}).get("status")=="approved":fallback["approved"]+=1
    docs=syllabus_units()
    items=[lookup[g["record_id"]] for g in gold]
    texts=[body(r) for r in items]
    lex=tfidf(docs+texts)
    model=TextEmbedding(model_name="BAAI/bge-small-en-v1.5",local_files_only=True,threads=2)
    vectors=normalize(np.array(list(model.embed(docs+texts,batch_size=8))))
    lexical=lex[54:]@lex[:54].T
    dense=vectors[54:]@vectors[:54].T
    fitted=fit_heads_by_paper(vectors,gold)
    fitted_lex=fit_heads_by_paper(lex,gold)
    results=[]
    for i,(g,r) in enumerate(zip(gold,items)):
        s=g["subject_id"]
        permitted=np.array(list(RULES[s]))-1
        results.append({**g,"stored":r["chapter_id"],"stored_subject":r["subject_id"],
            "rules_known_subject":original_chapter_rule(s,raw(r)),
            "fitted_semantic":1+int(fitted[i].argmax()),
            "fitted_tfidf":1+int(fitted_lex[i].argmax()),
            "fitted_semantic_known_subject":1+int(permitted[fitted[i,permitted].argmax()]),
            "fitted_tfidf_known_subject":1+int(permitted[fitted_lex[i,permitted].argmax()]),
            "tfidf":1+int(lexical[i].argmax()),"semantic":1+int(dense[i].argmax()),
            "tfidf_known_subject":1+int(permitted[lexical[i,permitted].argmax()]),
            "semantic_known_subject":1+int(permitted[dense[i,permitted].argmax()])})
    write_table("predictions.csv",results)
    support=Counter(g["chapter_id"] for g in gold)
    per_class=[]
    metrics={}
    for method in ("stored","rules_known_subject","tfidf","tfidf_known_subject","semantic","semantic_known_subject","fitted_semantic","fitted_semantic_known_subject","fitted_tfidf","fitted_tfidf_known_subject"):
        f1s=[]
        for c in seed:
            cid=c["id"]
            tp=sum(r[method]==cid==r["chapter_id"] for r in results)
            pred=sum(r[method]==cid for r in results if r["chapter_id"])
            f1=2*tp/(support[cid]+pred) if support[cid]+pred else 0
            if support[cid]:f1s.append(f1)
            per_class.append(dict(method=method,id=cid,name=c["name"],support=support[cid],predicted=pred,correct=tp,f1=f1))
        metrics[method]={"correct":sum(r[method]==r["chapter_id"] for r in results),
                         "macro_f1_supported":round(sum(f1s)/len(f1s),4)}
    write_table("by_chapter.csv",per_class)
    summary=dict(sample=len(gold),papers=len({r["paper"] for r in gold}),in_scope=sum(v for k,v in support.items() if k),
                 units_represented=len(support)-int(0 in support),subject_correct=sum(r["stored_subject"]==r["subject_id"] for r in results),
                 fallback=fallback,corpus=len(records),approved=sum(d["status"]=="approved" for d in ledger.values()),
                 reference_sha256=hashlib.sha256((OUT/"reference.json").read_bytes()).hexdigest(),metrics=metrics)
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(summary)


if __name__=="__main__":asyncio.run(evaluate())
