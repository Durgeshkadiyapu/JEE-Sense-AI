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
    subjects = await conn.fetch("SELECT id, name FROM subjects ORDER BY id;")
    sub_map = {r["id"]: r["name"] for r in subjects}
    print("Subjects in DB:", sub_map)

    chapters = await conn.fetch(
        "SELECT id, subject_id, name FROM chapters ORDER BY subject_id, id;"
    )
    print(f"\nTotal Chapters in DB: {len(chapters)}")
    for c in chapters:
        s_name = sub_map.get(c["subject_id"], "Unknown")
        print(f"[{s_name}] (ID: {c['id']}) {c['name']}")


if __name__ == "__main__":
    asyncio.run(check())
