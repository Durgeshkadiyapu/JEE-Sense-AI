"""
JEE SENSE AI — Deterministic Agent Tools.
Provides SQL analytics and hybrid question retrieval tools for the LangGraph agent.
"""

from __future__ import annotations
import asyncio
import json
import re
from typing import Optional
import asyncpg
from app.core.config import asyncpg_dsn
import numpy as np
from app.core.embeddings import get_embedding_model


DB_URL = asyncpg_dsn()


async def analytical_query_tool(query_type: str, param: str = "") -> str:
    """
    Executes analytical queries against the PostgreSQL question database.
    Supported query_types:
    - 'chapter_weightage': returns historical question count and importance score for a chapter name.
    - 'top_units': returns the top high-yield units for a subject (Mathematics, Physics, Chemistry).
    - 'era_stats': returns question breakdown across historical exam eras.
    - 'question_by_id': returns details of a question given its record_id.
    """
    conn = await asyncpg.connect(DB_URL)
    try:
        if query_type == "chapter_weightage":
            row = await conn.fetchrow("""
                SELECT c.name as chapter, s.name as subject, count(q.id) as q_cnt
                FROM chapters c
                JOIN subjects s ON c.subject_id = s.id
                LEFT JOIN questions q ON q.chapter_id = c.id
                WHERE c.name ILIKE $1
                GROUP BY c.name, s.name;
            """, f"%{param}%")
            if row:
                return f"Chapter '{row['chapter']}' ({row['subject']}) has {row['q_cnt']} questions across 2002–2025."
            return f"No chapter found matching '{param}'."

        elif query_type == "top_units":
            rows = await conn.fetch("""
                SELECT c.name as chapter, s.name as subject, count(q.id) as q_cnt
                FROM chapters c
                JOIN subjects s ON c.subject_id = s.id
                LEFT JOIN questions q ON q.chapter_id = c.id
                WHERE s.name ILIKE $1
                GROUP BY c.name, s.name
                ORDER BY q_cnt DESC
                LIMIT 5;
            """, f"%{param}%")
            lines = [f"{r['chapter']}: {r['q_cnt']} questions" for r in rows]
            return f"Top 5 high-yield units for {param}:\n" + "\n".join(lines)

        elif query_type == "era_stats":
            rows = await conn.fetch("""
                SELECT 
                    CASE 
                        WHEN year <= 2012 THEN '2002-2012 (AIEEE Era)'
                        WHEN year <= 2018 THEN '2013-2018 (Early JEE Main)'
                        WHEN year <= 2021 THEN '2019-2021 (NTA Multi-Shift Early)'
                        ELSE '2022-2025 (NTA Recent Multi-Shift)'
                    END as era,
                    count(*) as questions_count
                FROM questions
                GROUP BY 1
                ORDER BY min(year);
            """)
            lines = [f"{r['era']}: {r['questions_count']:,} questions" for r in rows]
            return "Corpus distribution across exam eras:\n" + "\n".join(lines)

        elif query_type == "question_by_id":
            r = await conn.fetchrow("""
                SELECT id, record_id, year, shift, question_text, options, correct_answer
                FROM questions
                WHERE record_id = $1;
            """, param.strip())
            if r:
                return f"[{r['year']} {r['shift']}] {r['record_id']}\n{r['question_text']}\nAnswer: {r['correct_answer']}"
            return f"Question with record_id '{param}' not found."

        return f"Unknown analytical query type '{query_type}'."
    finally:
        await conn.close()


async def hybrid_search_tool(query: str, top_k: int = 3) -> str:
    """
    Executes hybrid semantic (dense vector) + lexical (Postgres tsvector) search with RRF
    and formats relevant question citations.
    """
    conn = await asyncpg.connect(DB_URL)
    try:
        q_vec = list(get_embedding_model().embed([query]))[0].tolist()

        # FTS Candidates
        fts_rows = await conn.fetch("""
            SELECT id, record_id, year, shift, question_text, options, correct_answer
            FROM questions
            WHERE tsv_content @@ plainto_tsquery('english', $1)
            ORDER BY ts_rank(tsv_content, plainto_tsquery('english', $1)) DESC
            LIMIT 20;
        """, query)

        # Dense Candidates
        dense_rows = await conn.fetch("""
            SELECT id, record_id, year, shift, question_text, options, correct_answer, embedding
            FROM questions
            WHERE embedding IS NOT NULL
            LIMIT 1000;
        """)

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
        top_dense = scored_dense[:20]

        # RRF Fusion
        rrf = {}
        docs = {}
        for rank, r in enumerate(fts_rows, 1):
            rrf[r['id']] = rrf.get(r['id'], 0.0) + (1.0 / (60.0 + rank))
            docs[r['id']] = r
        for rank, (sim, r) in enumerate(top_dense, 1):
            rrf[r['id']] = rrf.get(r['id'], 0.0) + (1.0 / (60.0 + rank))
            docs[r['id']] = r

        top_hits = sorted(rrf.items(), key=lambda x: x[1], reverse=True)[:top_k]
        if not top_hits:
            return "No relevant past year questions found for this query."

        results = []
        for idx, (doc_id, score) in enumerate(top_hits, 1):
            r = docs[doc_id]
            stem = (r['question_text'] or '').replace('\n', ' ')[:140]
            ans = r['correct_answer'] or 'N/A'
            results.append(
                f"[{idx}] Exam: {r['year']} {r['shift'] or ''} (Record: {r['record_id']})\n"
                f"Question: {stem}...\n"
                f"Official Answer Key: {ans}\n"
            )
        return "\n".join(results)
    finally:
        await conn.close()
