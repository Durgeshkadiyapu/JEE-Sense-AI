"""Build same-chapter BGE scores using exclusively the in-code original exercises.

Run python -m scripts.build_original_neighbors PATH_TO_BGE_FILES from the project root.
Only the pinned model and tokenizer are read. No external question bank is loaded.
"""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from app.preview_bank import ROOT, variants

PIN = {
    "model_optimized.onnx": "51f1bd0addd6e859e42c2c8021a5e5461385bb676a649f4b269aa445449f2431",
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
}


def embed(folder, texts):
    for name, expected in PIN.items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Expected pinned BGE small English v1.5 files")
    encoder = Tokenizer.from_file(str(folder / "tokenizer.json"))
    encoder.no_padding()
    encoder.enable_truncation(max_length=256)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    model = ort.InferenceSession(str(folder / "model_optimized.onnx"), opts, providers=["CPUExecutionProvider"])
    encoded = encoder.encode_batch([s.casefold() for s in texts])
    vectors = np.empty((len(texts), 384), dtype=np.float32)
    for start in range(0,len(texts),16):
        batch = encoded[start:start+16]
        x = np.zeros((len(batch),max(len(entry.ids) for entry in batch)), dtype=np.int64)
        for i, entry in enumerate(batch):
            x[i,:len(entry.ids)] = entry.ids
        vectors[start:start+len(batch)] = model.run(None,dict(input_ids=x,attention_mask=(x!=0).astype(np.int64),token_type_ids=x*0))[0][:,0]
    vectors /= np.linalg.norm(vectors,axis=1,keepdims=True)
    if not np.isfinite(vectors).all():
        raise ValueError("Invalid embeddings")
    return vectors


def build(folder, records=None, target=None):
    by_chapter = defaultdict(list)
    records = sorted(variants() if records is None else records)
    vectors = embed(folder,[r[7] for r in records])
    for i,r in enumerate(records):
        by_chapter[r[5]].append(i)
    scores = {}
    for indices in by_chapter.values():
        for i in indices:
            scores[records[i][0]] = {records[j][0]:round(float(np.clip(vectors[i]@vectors[j],-1,1)),6)
                                    for j in indices if i!=j}
    payload = dict(model="bge-small-en-v1.5",scores=scores)
    (target or ROOT/"app/original_neighbors.json").write_text(json.dumps(payload,sort_keys=True,indent=2)+"\n",encoding="utf8",newline="\n")
    print(len(scores),"original exercises,",len(by_chapter),"chapters,",sum(map(len,scores.values())),"directed scores")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    build(parser.parse_args().folder)
