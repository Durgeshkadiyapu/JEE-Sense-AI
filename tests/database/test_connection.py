import os

import pytest
from sqlalchemy import text

from app.db.database import engine


@pytest.mark.skipif(os.getenv("JEE_TEST_POSTGRES") != "1", reason="requires local PostgreSQL")
@pytest.mark.asyncio
async def test_database_connection():
    try:
        async with engine.connect() as connection:
            result = await connection.execute(text("SELECT 1"))
            assert result.scalar() == 1
    finally:
        await engine.dispose()
