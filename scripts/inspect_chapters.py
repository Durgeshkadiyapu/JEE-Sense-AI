import os
import asyncio
import asyncpg

async def check():
    conn = await asyncpg.connect(
        user='postgres', password=os.environ["POSTGRES_PASSWORD"], database='jee_sense_ai', host='127.0.0.1', port=5433
    )
    subjects = await conn.fetch("SELECT id, name FROM subjects ORDER BY id;")
    sub_map = {r['id']: r['name'] for r in subjects}
    print("Subjects in DB:", sub_map)
    
    chapters = await conn.fetch("SELECT id, subject_id, name FROM chapters ORDER BY subject_id, id;")
    print(f"\nTotal Chapters in DB: {len(chapters)}")
    for c in chapters:
        s_name = sub_map.get(c['subject_id'], 'Unknown')
        print(f"[{s_name}] (ID: {c['id']}) {c['name']}")
    await conn.close()

if __name__ == '__main__':
    asyncio.run(check())
