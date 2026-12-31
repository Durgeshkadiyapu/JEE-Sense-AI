"""CPU-only export for public practice search. No question solutions or mock items are indexed."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from scripts.build_original_neighbors import ROOT, embed
from app.api.v1.endpoints.library_search import tokens


def build(model):
    folder = ROOT / "app/original525"
    raw = (folder/"manifest.json").read_bytes()
    rows = sorted((q for q in json.loads(raw)["questions"] if q["section"]=="practice"),
                  key=lambda q:q["rid"])
    tags = {}
    for line in Path(__file__).with_name("practice_topics.txt").read_text("utf8").splitlines():
        uid, phrases = line.split(" ", 1)
        if uid in tags or not all(p.strip() for p in phrases.split("|")):
            raise ValueError(f"Invalid topic entry {uid}")
        tags[uid] = phrases.split("|")
    if set(tags) != {r["uid"] for r in rows}:
        raise ValueError("Each practice item and no exam items must be tagged")
    fields = {q["rid"]: [q["chapter"], q["topic"], *tags[q["uid"]]] for q in rows}
    docs = [". ".join([*fields[q["rid"]], q["stem"]]) for q in rows]
    # Use single words and complete topic names. No student log or external phrase list.
    vocabulary = {w for text in docs for w in tokens(text) if w.isalpha() and len(w) > 2}
    for row in rows:
        for phrase in fields[row["rid"]]:
            vocabulary.add(" ".join(tokens(phrase)))
    vocabulary.discard("")
    words = sorted(vocabulary)
    n = len(rows)
    texts = docs + words
    permutation = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    vectors = embed(model, [texts[i] for i in permutation])[np.argsort(permutation)]
    # Quantized dot products, stored only for the 150 practice IDs.
    cosine = np.rint(10000 * (vectors[n:] @ vectors[:n].T)).astype(int)
    payload = dict(manifest=hashlib.sha256(raw).hexdigest(), model="bge-small-en-v1.5",
                   ids=[q["rid"] for q in rows], fields=fields, scores=dict(zip(words,cosine.tolist(),strict=True)))
    data=json.dumps(payload,separators=(",",":"),sort_keys=True).encode()
    (folder/"search.json").write_bytes(data)
    print(n,"practice questions;",len(words),"terms;",len(data),"bytes;",hashlib.sha256(data).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("model",type=Path)
    build(parser.parse_args().model)
