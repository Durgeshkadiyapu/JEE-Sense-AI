"""Read-only retrieval over an approved catalog. Dense assets are optional."""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from threading import Lock
import hashlib
import math
import re
import unicodedata

STOP = set("an the in for to of is at it from into about with by that this find what how calculate given question questions on when does where and or which using its".split())


def tokens(text):
    words = re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())
    return [w[:-1] if len(w)>4 and w.endswith("s") and not w.endswith(("ss","is","us")) else w
            for w in words if w not in STOP and len(w)>1]


def signature(ids, docs):
    digest = hashlib.sha256()
    for k,s in zip(ids, docs, strict=True):
        digest.update((k+"\0"+s+"\0").encode())
    return digest.hexdigest()


class Index:
    def __init__(self, ids, docs, folder=None, *, assets=None):
        self.ids = tuple(ids)
        self.post = defaultdict(list)
        self.lock = Lock()
        self.dense = None
        counts = [Counter(tokens(d)) for d in docs]
        n = len(counts)
        avg = sum(c.total() for c in counts)/max(n,1) or 1
        for i,c in enumerate(counts):
            norm = 1.2*(.25+.75*c.total()/avg)
            for w,f in c.items():
                self.post[w].append((i,2.2*f/(f+norm)))
        self.idf = {w: math.log((n+1)/(len(p)+.5)) for w,p in self.post.items()}
        if folder:
            try:
                import numpy as np
                import onnxruntime as ort
                import tokenizers
                folder = Path(folder)
                assets = Path(assets or folder)
                with np.load(folder/'search.npz',allow_pickle=False) as z:
                    if str(z['signature']) != signature(ids,docs):
                        return
                    for key,file in [('model','model_optimized.onnx'),('tokenizer','tokenizer.json')]:
                        if hashlib.sha256((assets/file).read_bytes()).hexdigest()!=str(z[key]):
                            return
                    self.asset_hashes = str(z['model']), str(z['tokenizer'])
                    E=z['E']
                    if E.shape!=(n,384) or not np.isfinite(E).all():
                        return
                opts=ort.SessionOptions()
                opts.intra_op_num_threads=3
                session=ort.InferenceSession(str(assets/'model_optimized.onnx'),opts,providers=['CPUExecutionProvider'])
                tokenizer=tokenizers.Tokenizer.from_file(str(assets/'tokenizer.json'))
                tokenizer.no_padding()
                tokenizer.enable_truncation(max_length=256)
                self.dense=(np,tokenizer,session,E)
            except Exception:
                # Optional local runtime or index unavailable. Exact and BM25 still work.
                self.dense=None

    @lru_cache(maxsize=64)
    def query_vector(self,q):
        np,t,s,E=self.dense
        with self.lock:
            x=np.array([t.encode(q).ids],dtype=np.int64)
            h=s.run(None,dict(input_ids=x,attention_mask=np.ones_like(x),token_type_ids=x*0))[0][0,0]
            return h/np.linalg.norm(h)

    @lru_cache(maxsize=64)
    def cosine(self,q):
        np,_,_,E=self.dense
        return np.einsum('ij,j->i',E,self.query_vector(q))

    def rank(self,q,allowed,mode):
        keep={i for i,k in enumerate(self.ids) if k in allowed}
        bm=Counter()
        # Always prepare lexical results so an unavailable encoder has a real fallback.
        for w in sorted(set(tokens(q))):
            for i,value in self.post.get(w,()):
                if i in keep:
                    bm[i]+=self.idf[w]*value
        lexical=sorted(bm,key=lambda i:(-bm[i],i))
        if mode=='bm25' or not keep or self.dense is None:
            return [self.ids[i] for i in lexical], 'bm25'
        try:
            cos=self.cosine(q)
        except Exception:
            return [self.ids[i] for i in lexical], 'bm25'
        semantic=[int(i) for i in (-cos).argsort(kind='stable') if i in keep][:50]
        if mode=='semantic':
            return [self.ids[i] for i in semantic],mode
        fused=Counter()
        for order in [lexical[:50],semantic]:
            for j,i in enumerate(order,1):
                fused[i]+=1/(20+j)
        return [self.ids[i] for i in sorted(fused,key=lambda i:(-fused[i],i))[:50]],'hybrid'


@lru_cache(maxsize=1)
def cached_index(ids, docs, folder, stamp):
    return Index(ids,docs,folder)


def stem(s):
    return re.sub(r'^Q\s*\d+[.)]?\s*','',' '.join(s.split()),flags=re.I).casefold()
