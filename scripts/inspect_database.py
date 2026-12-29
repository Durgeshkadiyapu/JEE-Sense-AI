"""Read-only diagnostics for the configured PostgreSQL research database."""

import asyncio

import asyncpg

from app.core.config import asyncpg_dsn


async def check():
    conn = await asyncpg.connect(asyncpg_dsn())
    try:
        await inspect_metadata(conn)
    finally:
        await conn.close()


async def inspect_metadata(conn):
    tables = await conn.fetch(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public';"
    )
    print("Tables in the public schema:", [r["table_name"] for r in tables])
    for t in tables:
        tname = t["table_name"]
        try:
            quoted = tname.replace('"', '""')
            count = await conn.fetchval(f'SELECT count(*) FROM public."{quoted}"')
            print(f"  {tname}: {count} rows")
        except asyncpg.PostgresError as e:
            print(f"  {tname}: error {e}")

    exts = await conn.fetch("SELECT extname, extversion FROM pg_extension;")
    print("Extensions installed:", [(r["extname"], r["extversion"]) for r in exts])

    avail_exts = await conn.fetch(
        "SELECT name, default_version FROM pg_available_extensions WHERE name = 'vector';"
    )
    print("pgvector available:", [(r["name"], r["default_version"]) for r in avail_exts])


if __name__ == "__main__":
    asyncio.run(check())
