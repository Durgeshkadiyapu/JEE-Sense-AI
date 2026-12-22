"""PostgreSQL persistence for signed-in students. Guest files stay local."""

import re
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from fastapi import HTTPException
from psycopg import sql

from app.core.config import asyncpg_dsn
from app.db import student_data

SCHEMA = "jee_student_v1"
DDL = """
CREATE TABLE accounts (
    owner text PRIMARY KEY,
    username text NOT NULL UNIQUE,
    password_hash text NOT NULL,
    created timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE sessions (
    digest text PRIMARY KEY,
    owner text NOT NULL REFERENCES accounts(owner),
    expires timestamptz NOT NULL
);
CREATE INDEX session_expiry ON sessions(expires);
CREATE TABLE attempts (
    id text PRIMARY KEY, rows text NOT NULL, result text
);
CREATE TABLE practice_state (
    id text PRIMARY KEY REFERENCES attempts(id),
    rowid bigint GENERATED ALWAYS AS IDENTITY,
    owner text NOT NULL REFERENCES accounts(owner),
    revision integer NOT NULL DEFAULT 0,
    answers text NOT NULL DEFAULT '{}',
    updated timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX practice_owner ON practice_state(owner,updated DESC);
CREATE TABLE mistakes (
    source text NOT NULL REFERENCES attempts(id), rid text NOT NULL, reason text,
    PRIMARY KEY(source,rid)
);
CREATE TABLE review_tasks (
    source text NOT NULL, rid text NOT NULL, day integer NOT NULL,
    due bigint NOT NULL, child text UNIQUE REFERENCES attempts(id), scope text,
    PRIMARY KEY(source,rid,day), FOREIGN KEY(source,rid) REFERENCES mistakes(source,rid)
);
CREATE TABLE timed_exam (
    id text PRIMARY KEY REFERENCES attempts(id), blueprint text NOT NULL,
    seed text NOT NULL, started bigint NOT NULL, deadline bigint NOT NULL,
    flagged text NOT NULL DEFAULT '[]', visited text NOT NULL DEFAULT '[0]',
    position integer NOT NULL DEFAULT 0, ended bigint
);
CREATE INDEX timed_due ON timed_exam(deadline) WHERE ended IS NULL;
CREATE TABLE guest_imports (
    guest_hash text PRIMARY KEY, owner text NOT NULL REFERENCES accounts(owner),
    imported_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP, count integer NOT NULL
);
"""


def connect():
    if not re.fullmatch(r"jee_student_[a-z0-9_]+", SCHEMA):
        raise ValueError("Invalid student schema")
    try:
        dsn = asyncpg_dsn()
        host = urlsplit(dsn).hostname
        if host and host.endswith(".pooler.supabase.com"):
            # Session poolers may reject startup options. Set them once per session.
            conn = psycopg.connect(
                dsn,
                connect_timeout=8,
                autocommit=True,
                prepare_threshold=None,
                sslmode="verify-full",
                sslrootcert=str(Path(__file__).resolve().parents[1] / "prod-ca-2021.crt"),
            )
            try:
                conn.execute(
                    sql.SQL("SET search_path TO {}, pg_catalog").format(sql.Identifier(SCHEMA))
                )
                conn.execute("SET TIME ZONE 'UTC'")
                conn.execute("SET lock_timeout = 5000")
                conn.execute("SET statement_timeout = 30000")
                conn.execute("SET idle_in_transaction_session_timeout = 60000")
                conn.autocommit = False
                return conn
            except Exception:
                conn.close()
                raise
        return psycopg.connect(
            dsn,
            **(
                {}
                if host in ("localhost", "127.0.0.1", "::1", "db")
                else {"sslmode": "verify-full"}
            ),
            connect_timeout=4,
            options=f"-c search_path={SCHEMA},pg_catalog -c timezone=UTC -c lock_timeout=5000 -c statement_timeout=30000 -c idle_in_transaction_session_timeout=60000",
        )
    except psycopg.Error:
        raise HTTPException(503, "Account storage is offline. Try again later.") from None


ACCESS_DDL = """
CREATE TABLE auth_limits (
    bucket text PRIMARY KEY,
    expires timestamptz NOT NULL,
    used integer NOT NULL CHECK(used > 0)
);
CREATE INDEX auth_limit_expiry ON auth_limits(expires);
CREATE INDEX sessions_owner ON sessions(owner);
"""


GOOGLE_DDL = """
CREATE TABLE google_identities (
    subject text PRIMARY KEY,
    owner text NOT NULL UNIQUE REFERENCES accounts(owner),
    password_enabled boolean NOT NULL,
    linked_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""


def validate_schema(conn):
    """Reject partial or incompatible migrations before committing."""
    for table, columns in {
        "google_identities": "subject,owner,password_enabled,linked_at",
        "accounts": "owner,username,password_hash,created",
        "sessions": "digest,owner,expires",
        "student_data": "owner,bucket,item,payload,version,updated",
        "auth_limits": "bucket,expires,used",
        "practice_state": "id,owner,rowid,revision,answers,updated",
        "attempts": "id,rows,result",
        "guest_imports": "guest_hash,owner,imported_at,count",
        "mistakes": "source,rid,reason",
        "review_tasks": "source,rid,day,due,child,scope",
        "timed_exam": "id,blueprint,seed,started,deadline,flagged,visited,position,ended",
    }.items():
        conn.execute(
            sql.SQL("SELECT {} FROM {}.{} LIMIT 0").format(
                sql.SQL(",").join(map(sql.Identifier, columns.split(","))),
                sql.Identifier(SCHEMA),
                sql.Identifier(table),
            )
        )
    if conn.execute("SELECT current_schema()").fetchone()[0] != SCHEMA:
        raise RuntimeError("Student schema must be first in search path")


def migrate(conn):
    conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (SCHEMA,))
    if conn.execute("SELECT to_regnamespace(%s)", (SCHEMA,)).fetchone()[0]:
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema=%s",
                (SCHEMA,),
            )
        }
        if not set(re.findall(r"CREATE TABLE (\w+)", DDL)) <= tables:
            raise RuntimeError("Existing student schema is incomplete. No changes applied.")
        changed = False
        if "google_identities" not in tables:
            conn.execute(GOOGLE_DDL)
            changed = True
        if "student_data" not in tables:
            conn.execute(student_data.TABLE)
            changed = True
        if "auth_limits" not in tables:
            conn.execute(ACCESS_DDL)
            changed = True
        validate_schema(conn)
        return changed
    conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(SCHEMA)))
    conn.execute(DDL)
    conn.execute(GOOGLE_DDL)
    conn.execute(student_data.TABLE)
    conn.execute(ACCESS_DDL)
    validate_schema(conn)
    return True


class StudentDB:
    """Share parameterized attempt queries with SQLite and serialize writes per owner."""

    postgres = True

    def __init__(self, owner):
        self.conn = connect()
        self.owner = owner

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return self.conn.__exit__(*exc)

    def close(self):
        self.conn.close()

    def execute(self, query, params=()):
        if query == "BEGIN IMMEDIATE":
            return self.conn.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (self.owner,)
            )
        if query == "BEGIN":
            return self.conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        return self.conn.execute(query.replace("?", "%s"), params)

    def executemany(self, query, params):
        with self.conn.cursor() as cur:
            cur.executemany(query.replace("?", "%s"), params)


def copy_guest(conn, guest_hash, owner, details=False):
    """Single atomic copy. Only include attempts bound to the caller's guest cookie."""
    from app.api.v1.endpoints import mock

    with closing(mock.attempts()) as local, local:
        local.execute("BEGIN IMMEDIATE")
        rows = local.execute(
            """SELECT a.id,a.rows,a.result,s.revision,s.answers,s.updated
                                 FROM attempts a JOIN practice_state s ON a.id=s.id
                                 WHERE s.owner=? ORDER BY s.rowid""",
            (guest_hash,),
        ).fetchall()
        docs = local.execute(
            "SELECT bucket,item,payload,version,updated FROM student_data WHERE owner=?",
            (guest_hash,),
        ).fetchall()
        if any(doc[0] == "recovery" for doc in docs):
            raise HTTPException(409, "Guest history contains account-only data.")
        if not rows and not docs:
            return (0, 0) if details else 0
        if not conn.execute(
            """INSERT INTO guest_imports(guest_hash,owner,count)
              VALUES (%s,%s,%s) ON CONFLICT DO NOTHING RETURNING count""",
            (guest_hash, owner, len(rows)),
        ).fetchone():
            raise HTTPException(409, "This guest history has already been imported.")
        ids = {r[0] for r in rows}
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (owner,))
        with conn.cursor() as cur:
            if docs:
                cur.executemany(
                    """INSERT INTO student_data(owner,bucket,item,payload,version,updated)
                   VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                    [(owner, *doc) for doc in docs],
                )
            cur.executemany(
                "INSERT INTO attempts(id,rows,result) VALUES (%s,%s,%s)",
                [r[:3] for r in rows],
            )
            cur.executemany(
                """INSERT INTO practice_state(id,owner,revision,answers,updated)
                               VALUES (%s,%s,%s,%s,%s)""",
                [(r[0], owner, *r[3:]) for r in rows],
            )
            for table, field, columns in [
                ("mistakes", "source", "source,rid,reason"),
                ("review_tasks", "source", "source,rid,day,due,child,scope"),
                (
                    "timed_exam",
                    "id",
                    "id,blueprint,seed,started,deadline,flagged,visited,position,ended",
                ),
            ]:
                records = local.execute(
                    f"""SELECT {columns} FROM {table}
                    WHERE {field} IN (SELECT id FROM practice_state WHERE owner=?)""",
                    (guest_hash,),
                ).fetchall()
                if table == "review_tasks" and any(r[4] and r[4] not in ids for r in records):
                    raise HTTPException(
                        409, "Guest history contains an unmatched revision attempt."
                    )
                placeholders = ",".join(["%s"] * len(columns.split(",")))
                if records:
                    cur.executemany(
                        f"INSERT INTO {table}({columns}) VALUES ({placeholders})",
                        records,
                    )
        # Both sources can carry a running exam. Reject the entire import so
        # the student can finish the account exam and retry with the same cookie.
        if conn.execute(
            """SELECT 1 FROM timed_exam t JOIN practice_state s ON t.id=s.id
               WHERE s.owner=%s AND t.ended IS NULL AND t.deadline>%s LIMIT 1 OFFSET 1""",
            (owner, mock.simulator.now()),
        ).fetchone():
            raise HTTPException(409, "Finish your account exam before importing another active exam.")
    return (len(rows), len(docs)) if details else len(rows)


if __name__ == "__main__":
    with connect() as db:
        created = migrate(db)
    print("Student schema initialized." if created else "Student schema is already present.")
