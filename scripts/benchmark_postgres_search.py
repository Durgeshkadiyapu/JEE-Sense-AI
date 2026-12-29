"""Run the read-only benchmark with python -m scripts.benchmark_postgres_search."""

import asyncio
import time

import asyncpg

from app.core.config import asyncpg_dsn


async def benchmark():
    conn = await asyncpg.connect(asyncpg_dsn())
    try:
        await run_queries(conn)
    finally:
        await conn.close()


async def run_queries(conn):
    queries = [
        "Carnot engine efficiency",
        "eigenvalues of symmetric matrix",
        "carius method estimation halogen",
        "young double slit experiment wavelength",
    ]

    print("=" * 80)
    print("POSTGRESQL FULL-TEXT SEARCH BENCHMARK")
    print("=" * 80)

    for q in queries:
        t0 = time.perf_counter()
        rows = await conn.fetch(
            """
            SELECT id, year, shift, question_text, ts_rank(tsv_content, plainto_tsquery('english', $1)) as score
            FROM questions
            WHERE tsv_content @@ plainto_tsquery('english', $1)
            ORDER BY score DESC
            LIMIT 3;
        """,
            q,
        )
        latency_ms = (time.perf_counter() - t0) * 1000
        print(f"\nQuery: '{q}' (Latency: {latency_ms:.2f} ms | Results found: {len(rows)})")
        for r in rows:
            stem = (r["question_text"] or "").replace("\n", " ")[:90]
            print(f"  [{r['year']} {r['shift']}] (score: {r['score']:.4f}) -> {stem}...")


if __name__ == "__main__":
    asyncio.run(benchmark())
