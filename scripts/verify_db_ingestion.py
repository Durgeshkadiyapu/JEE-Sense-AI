import os
import asyncio
import asyncpg
import sys

sys.stdout.reconfigure(encoding='utf-8')

async def check():
    conn = await asyncpg.connect(os.environ["DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://", 1))
    rows = await conn.fetch(
        "SELECT record_id, year, shift, tier, question_type, substring(question_text from 1 for 75) as stem FROM questions ORDER BY year DESC, id ASC LIMIT 5;"
    )
    print("Latest 2025 Extracted Questions in Database:")
    for r in rows:
        stem = (r['stem'] or '').replace('\n', ' ')
        print(f"[{r['year']} {r['shift']}] ({r['tier']}) {r['record_id']} | {stem}...")
    await conn.close()

if __name__ == '__main__':
    asyncio.run(check())
