"""
JEE SENSE AI — High-Speed Dense Vector Embedding Engine
Generates 384-dimensional dense vectors for all 15,825 questions using BAAI/bge-small-en-v1.5,
and streams them into PostgreSQL for sub-15ms hybrid retrieval.
"""

from __future__ import annotations

import asyncio
import os
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import asyncpg_dsn

import asyncpg
from fastembed import TextEmbedding

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BATCH_SIZE = 256


async def generate_and_store_embeddings():
    t0 = time.time()
    print("=" * 80)
    print("JEE SENSE AI — Vector Embedding Pipeline (BAAI/bge-small-en-v1.5)")
    print("=" * 80)
    print("Initializing ONNX embedding model...")
    model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
    
    conn = await asyncpg.connect(asyncpg_dsn())
    
    # Check questions needing embeddings
    rows = await conn.fetch(
        "SELECT id, question_text FROM questions WHERE embedding IS NULL ORDER BY id;"
    )
    total_to_embed = len(rows)
    print(f"Total questions to embed: {total_to_embed:,}\n")
    
    if total_to_embed == 0:
        print("All questions already have embeddings generated!")
        await conn.close()
        return

    update_sql = "UPDATE questions SET embedding = $1 WHERE id = $2;"
    processed = 0

    for i in range(0, total_to_embed, BATCH_SIZE):
        batch_rows = rows[i:i + BATCH_SIZE]
        batch_ids = [r['id'] for r in batch_rows]
        # Clean text snippet (up to 512 chars)
        batch_texts = [
            (r['question_text'] or 'None').replace('\n', ' ')[:512] for r in batch_rows
        ]
        
        # Generate embeddings with fastembed ONNX
        vectors = list(model.embed(batch_texts, batch_size=BATCH_SIZE))
        
        # Prepare parameters for bulk update
        update_params = [
            ([float(x) for x in vec.tolist()], qid)
            for vec, qid in zip(vectors, batch_ids)
        ]
        
        async with conn.transaction():
            await conn.executemany(update_sql, update_params)
            
        processed += len(batch_rows)
        if processed % 1024 == 0 or processed == total_to_embed:
            rate = processed / (time.time() - t0)
            print(f"  Embedded & Saved: {processed:>6} / {total_to_embed:,} ({processed/total_to_embed*100:.1f}%) | {rate:.1f} questions/sec")

    elapsed = time.time() - t0
    final_count = await conn.fetchval("SELECT count(*) FROM questions WHERE embedding IS NOT NULL;")
    print("\n" + "=" * 80)
    print("EMBEDDING GENERATION SUMMARY")
    print("=" * 80)
    print(f"  Total questions embedded:   {final_count:,}")
    print(f"  Total elapsed time:         {elapsed:.2f} seconds ({total_to_embed / elapsed:.1f} q/s)")
    print(f"  Vector dimensions:          384 (dense float32)")
    print(f"  Model used:                 BAAI/bge-small-en-v1.5 (ONNX Runtime)")
    print("=" * 80)
    
    await conn.close()


if __name__ == '__main__':
    asyncio.run(generate_and_store_embeddings())
