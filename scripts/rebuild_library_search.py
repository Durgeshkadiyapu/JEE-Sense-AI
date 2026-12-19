"""Rebuild from approved stems and the local, pinned BGE checkpoint. No network."""
import hashlib
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.api.v1.endpoints.mock import BANK, catalog, keyword_index
from app.api.v1.endpoints.library_search import signature, stem


def rebuild():
    folder = BANK / 'search'
    model = folder / 'model_optimized.onnx'
    tok = folder / 'tokenizer.json'
    hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (model, tok)]
    if hashes != ['51f1bd0addd6e859e42c2c8021a5e5461385bb676a649f4b269aa445449f2431',
                  'd241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66']:
        raise ValueError("Expected the project's local BGE small English v1.5 checkpoint")
    pool = catalog()
    if not pool:
        raise ValueError('No approved questions')
    source = BANK.parent / 'records.jsonl'
    text = keyword_index(source,source.stat().st_mtime_ns)
    ids = sorted(pool)
    docs = [stem(text.get(k,pool[k].get('stem_text',''))) for k in ids]
    tokenizer = Tokenizer.from_file(str(tok))
    tokenizer.enable_truncation(max_length=256)
    tokenizer.no_padding()
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 4
    session = ort.InferenceSession(str(model), opt, providers=['CPUExecutionProvider'])
    enc = tokenizer.encode_batch(docs)
    order = sorted(range(len(ids)), key=lambda i:len(enc[i].ids))
    vectors = np.empty((len(ids),384),dtype=np.float32)
    for start in range(0,len(ids),24):
        part = order[start:start+24]
        x = np.zeros((len(part),len(enc[part[-1]].ids)),dtype=np.int64)
        for i,j in enumerate(part):
            x[i,:len(enc[j].ids)] = enc[j].ids
        vectors[part] = session.run(None,dict(input_ids=x,attention_mask=(x!=0).astype(np.int64),
                                              token_type_ids=x*0))[0][:,0]
    vectors /= np.linalg.norm(vectors,axis=1,keepdims=True)
    if not np.isfinite(vectors).all():
        raise ValueError('Nonfinite embeddings')
    temp = folder / 'pending.npz'
    np.savez(temp,E=vectors,signature=signature(ids,docs),model=hashes[0],tokenizer=hashes[1])
    temp.replace(folder / 'search.npz')
    print('Indexed',len(ids),'approved questions')


if __name__=='__main__':
    rebuild()
