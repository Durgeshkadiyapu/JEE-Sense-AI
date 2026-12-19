"""Seed the stable subject and chapter IDs consumed by the classifier."""
import asyncio
import json
from pathlib import Path

import asyncpg
from app.core.config import asyncpg_dsn


async def seed():
    catalog = json.loads(Path(__file__).with_name("syllabus_seed.json").read_text())
    conn = await asyncpg.connect(asyncpg_dsn())
    try:
        async with conn.transaction():
            for table, columns in (("subjects", ("id", "name")), ("chapters", ("id", "subject_id", "name"))):
                fields = ", ".join(columns)
                placeholders = ", ".join(f"${i}" for i in range(1, len(columns) + 1))
                for row in catalog[table]:
                    await conn.execute(f"INSERT INTO {table} ({fields}) VALUES ({placeholders}) ON CONFLICT (id) DO NOTHING", *(row[k] for k in columns))
                    existing = await conn.fetchrow(f"SELECT {fields} FROM {table} WHERE id=$1", row["id"])
                    if dict(existing) != row:
                        raise ValueError(f"Conflicting {table} entry for ID {row['id']}")
                await conn.execute(f"SELECT setval(pg_get_serial_sequence('{table}','id'), greatest(max(id), coalesce(pg_sequence_last_value(pg_get_serial_sequence('{table}','id')::regclass), 1))) FROM {table}")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(seed())
