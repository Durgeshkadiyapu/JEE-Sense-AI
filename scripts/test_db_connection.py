import os
import asyncio
import asyncpg

async def check():
    conn = await asyncpg.connect(
        user='postgres',
        password=os.environ["POSTGRES_PASSWORD"],
        database='jee_sense_ai',
        host='127.0.0.1',
        port=5433
    )
    tables = await conn.fetch(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public';"
    )
    print("Tables in jee_sense_ai:", [r['table_name'] for r in tables])
    for t in tables:
        tname = t['table_name']
        try:
            count = await conn.fetchval(f'SELECT count(*) FROM "{tname}";')
            print(f"  {tname}: {count} rows")
        except Exception as e:
            print(f"  {tname}: error {e}")
            
    exts = await conn.fetch("SELECT extname, extversion FROM pg_extension;")
    print("Extensions installed:", [(r['extname'], r['extversion']) for r in exts])
    
    avail_exts = await conn.fetch("SELECT name, default_version FROM pg_available_extensions WHERE name = 'vector';")
    print("pgvector available:", [(r['name'], r['default_version']) for r in avail_exts])
    
    await conn.close()

if __name__ == '__main__':
    asyncio.run(check())
