import asyncio
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import asyncpg_dsn
import asyncpg
import time
import sys

sys.stdout.reconfigure(encoding='utf-8')

async def test_search():
    conn = await asyncpg.connect(asyncpg_dsn())
    queries = [
        'Carnot engine efficiency',
        'eigenvalues of symmetric matrix',
        'carius method estimation halogen',
        'young double slit experiment wavelength'
    ]
    
    print("=" * 80)
    print("POSTGRESQL FULL-TEXT SEARCH BENCHMARK")
    print("=" * 80)
    
    for q in queries:
        t0 = time.time()
        rows = await conn.fetch('''
            SELECT id, year, shift, question_text, ts_rank(tsv_content, plainto_tsquery('english', $1)) as score
            FROM questions
            WHERE tsv_content @@ plainto_tsquery('english', $1)
            ORDER BY score DESC
            LIMIT 3;
        ''', q)
        latency_ms = (time.time() - t0) * 1000
        print(f"\nQuery: '{q}' (Latency: {latency_ms:.2f} ms | Results found: {len(rows)})")
        for r in rows:
            stem = (r['question_text'] or '').replace('\n', ' ')[:90]
            print(f"  [{r['year']} {r['shift']}] (score: {r['score']:.4f}) -> {stem}...")
            
    await conn.close()

if __name__ == '__main__':
    asyncio.run(test_search())
