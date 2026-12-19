from __future__ import annotations
import json
import time
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
import numpy as np
import asyncpg
from app.core.config import asyncpg_dsn

router = APIRouter()





class SearchRequest(BaseModel):
    query: str = Field(..., min_length=2, description="Natural language search query")
    top_k: int = Field(5, ge=1, le=50, description="Number of results to return")
    subject_id: Optional[int] = Field(None, description="Optional subject filter (1: Math, 2: Physics, 3: Chemistry)")


@router.post("/hybrid")
async def execute_hybrid_search(req: SearchRequest):
    """Executes high-performance hybrid retrieval (Dense Vector + Postgres Full-Text with RRF)."""
    try:
        from app.core.embeddings import get_embedding_model
    except ModuleNotFoundError as exc:
        if exc.name != "fastembed":
            raise
        raise HTTPException(503, "Hybrid search requires FastEmbed.") from exc
    t0 = time.time()
    
    conn = await asyncpg.connect(asyncpg_dsn())
    
    # 1. Compute dense query embedding
    q_vec = list(get_embedding_model().embed([req.query]))[0].tolist()
    
    # 2. Lexical search candidates (Postgres FTS)
    sub_clause = "AND subject_id = $2" if req.subject_id else ""
    fts_sql = f"""
    SELECT id, record_id, year, shift, question_text, options, correct_answer, subject_id, chapter_id,
           ts_rank(tsv_content, plainto_tsquery('english', $1)) as lex_score
    FROM questions
    WHERE tsv_content @@ plainto_tsquery('english', $1) {sub_clause}
    ORDER BY lex_score DESC
    LIMIT 30;
    """
    params_fts = [req.query] if not req.subject_id else [req.query, req.subject_id]
    fts_rows = await conn.fetch(fts_sql, *params_fts)
    
    # 3. Dense vector candidates
    fetch_sql = f"""
    SELECT id, record_id, year, shift, question_text, options, correct_answer, subject_id, chapter_id, embedding
    FROM questions
    WHERE embedding IS NOT NULL {"AND subject_id = $1" if req.subject_id else ""}
    LIMIT 2000;
    """
    params_dense = [] if not req.subject_id else [req.subject_id]
    dense_rows = await conn.fetch(fetch_sql, *params_dense)
    
    # In-memory cosine dot product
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
    
    # 4. Reciprocal Rank Fusion (RRF, k=60)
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
        
    ranked_docs = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)[:req.top_k]
    elapsed_ms = (time.time() - t0) * 1000
    
    results = []
    for doc_id, score in ranked_docs:
        r = doc_map[doc_id]
        opts = []
        if r.get("options"):
            try:
                opts = json.loads(r["options"]) if isinstance(r["options"], str) else r["options"]
            except Exception:
                opts = []
        results.append({
            "id": doc_id,
            "record_id": r["record_id"],
            "year": r["year"],
            "shift": r["shift"],
            "subject_id": r["subject_id"],
            "chapter_id": r["chapter_id"],
            "question_text": (r["question_text"] or "").strip(),
            "options": opts,
            "correct_answer": r["correct_answer"],
            "rrf_score": round(score, 5)
        })
        
    await conn.close()
    
    return {
        "query": req.query,
        "latency_ms": round(elapsed_ms, 2),
        "results_count": len(results),
        "results": results
    }

