from contextlib import contextmanager
import secrets, re
from psycopg import sql
from app.db import student_store as store


@contextmanager
def temporary_schema():
    """For isolated tests in a dedicated process only."""
    previous = store.SCHEMA
    name = "jee_student_test_" + secrets.token_hex(12)
    store.SCHEMA = name
    created = False
    try:
        with store.connect() as conn:
            assert store.migrate(conn)
            conn.rollback()
            assert conn.execute("SELECT to_regnamespace(%s)", (name,)).fetchone() == (
                None,
            )
            if not store.migrate(conn):
                raise RuntimeError("Test namespace occupied")
        created = True
        with store.connect() as conn:
            assert not store.migrate(conn)
        yield
    finally:
        store.SCHEMA = previous
        if created and re.fullmatch("jee_student_test_[0-9a-f]{24}", name):
            with store.connect() as conn:
                conn.execute(
                    sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name))
                )

