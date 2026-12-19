"""Versioned, owner-scoped documents shared by SQLite and PostgreSQL."""

import json

from fastapi import HTTPException

TABLE = """
CREATE TABLE IF NOT EXISTS student_data (
    owner TEXT NOT NULL,
    bucket TEXT NOT NULL,
    item TEXT NOT NULL,
    payload TEXT NOT NULL,
    version INTEGER NOT NULL,
    updated TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(owner,bucket,item)
)"""


def read(db, owner, bucket, item):
    row = db.execute(
        "SELECT payload,version FROM student_data WHERE owner=? AND bucket=? AND item=?",
        (owner, bucket, item),
    ).fetchone()
    return (json.loads(row[0]), row[1]) if row else ({}, 0)


def write(db, owner, bucket, item, version, payload):
    # Callers acquire BEGIN IMMEDIATE (per-owner advisory lock on PostgreSQL).
    if read(db, owner, bucket, item)[1] != version:
        raise HTTPException(409, "Data changed. Reload and retry.")
    db.execute(
        """INSERT INTO student_data(owner,bucket,item,payload,version)
                  VALUES(?,?,?,?,?) ON CONFLICT(owner,bucket,item) DO UPDATE SET
                  payload=excluded.payload, version=excluded.version, updated=CURRENT_TIMESTAMP""",
        (owner, bucket, item, json.dumps(payload), version + 1),
    )
    return dict(version=version + 1, **payload)
