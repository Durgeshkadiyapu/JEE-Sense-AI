import os
import asyncio
import asyncpg

async def check():
    conn = await asyncpg.connect(
        user='postgres', password=os.environ["POSTGRES_PASSWORD"], database='jee_sense_ai', host='127.0.0.1', port=5433
    )
    cols = await conn.fetch(
        "SELECT column_name, data_type, is_nullable FROM information_schema.columns WHERE table_name = 'questions' ORDER BY ordinal_position;"
    )
    print("Columns in 'questions' table:")
    for c in cols:
        print(f"  {c['column_name']:<22} | {c['data_type']:<20} | Nullable: {c['is_nullable']}")
    await conn.close()

if __name__ == '__main__':
    asyncio.run(check())
