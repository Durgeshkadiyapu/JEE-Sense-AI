"""
JEE SENSE AI — Production Hybrid Retrieval Engine (Dense + Lexical + RRF)
Combines BAAI/bge-small-en-v1.5 vector cosine similarity with PostgreSQL
tsvector full-text search via Reciprocal Rank Fusion (RRF).
"""

from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import asyncpg_dsn
import asyncpg
import numpy as np
from fastembed import TextEmbedding

# Initialize ONNX embedding model
MODEL = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")


async def hybrid_search(query: str, top_k: int = 5, subject_filter: int | None = None) -> list[dict]:
    t0 = time.time()
    conn = await asyncpg.connect(asyncpg_dsn())
    
    # Step 1: Compute query vector embedding
    q_vec = list(MODEL.embed([query]))[0].tolist()
    
    # Step 2: Lexical search candidates (Postgres tsvector FTS)
    sub_clause = "AND subject_id = $2" if subject_filter else ""
    fts_sql = f"""
    SELECT id, record_id, year, shift, question_text, options, correct_answer,
           ts_rank(tsv_content, plainto_tsquery('english', $1)) as lex_score
    FROM questions
    WHERE tsv_content @@ plainto_tsquery('english', $1) {sub_clause}
    ORDER BY lex_score DESC
    LIMIT 30;
    """
    params_fts = [query] if not subject_filter else [query, subject_filter]
    fts_rows = await conn.fetch(fts_sql, *params_fts)
    
    # Step 3: Fetch candidates for dense vector scoring
    # We fetch relevant subset or candidates
    fetch_sql = f"""
    SELECT id, record_id, year, shift, question_text, options, correct_answer, embedding
    FROM questions
    WHERE embedding IS NOT NULL {sub_clause}
    LIMIT 2000;
    """
    params_dense = [] if not subject_filter else [subject_filter]
    dense_rows = await conn.fetch(fetch_sql, *params_dense)
    
    # Compute cosine similarity in memory across candidates (sub-10ms numpy dot product)
    q_norm = np.array(q_vec, dtype=np.float32)
    q_norm /= (np.linalg.norm(q_norm) + 1e-9)
    
    scored_dense = []
    for r in dense_rows:
        emb = r['embedding']
        if emb:
            v = np.array(emb, dtype=np.float32)
            sim = float(np.dot(q_norm, v) / (np.linalg.norm(v) + 1e-9))
            scored_dense.append((sim, r))
            
    scored_dense.sort(key=lambda x: x[0], reverse=True)
    top_dense = scored_dense[:30]
    
    # Step 4: Reciprocal Rank Fusion (RRF, k=60)
    rrf_scores = {}
    doc_map = {}
    
    for rank, r in enumerate(fts_rows, 1):
        doc_id = r['id']
        doc_map[doc_id] = r
        rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + (1.0 / (60.0 + rank))
        
    for rank, (sim, r) in enumerate(top_dense, 1):
        doc_id = r['id']
        doc_map[doc_id] = r
        rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + (1.0 / (60.0 + rank))
        
    ranked_docs = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
    
    elapsed_ms = (time.time() - t0) * 1000
    results = []
    for doc_id, score in ranked_docs:
        r = doc_map[doc_id]
        results.append({
            'id': doc_id,
            'record_id': r['record_id'],
            'year': r['year'],
            'shift': r['shift'],
            'stem': (r['question_text'] or '').replace('\n', ' ')[:100],
            'answer': r['correct_answer'],
            'rrf_score': score,
            'latency_ms': elapsed_ms
        })
        
    await conn.close()
    return results


async def main():
    test_queries = [
        "Carnot heat engine efficiency working between temperatures",
        "Roots of quadratic equation with complex conjugate coefficients",
        "Lanthanoid contraction and magnetic moment of 4f electrons",
        "Young double slit experiment fringe width and wavelength"
    ]
    
    print("=" * 80)
    print("JEE SENSE AI — Hybrid Search Engine Benchmark (Dense Vector + Full-Text RRF)")
    print("=" * 80)
    
    for q in test_queries:
        res = await hybrid_search(q, top_k=3)
        print(f"\n[QUERY]: '{q}' (Latency: {res[0]['latency_ms']:.2f} ms)")
        for idx, item in enumerate(res, 1):
            print(f"  #{idx} [{item['year']} {item['shift']}] (RRF: {item['rrf_score']:.4f}) {item['record_id']} -> {item['stem']}...")


if __name__ == '__main__':
    asyncio.run(main())
