"""Local vision tutor with separate, versioned review evidence and accepted content."""

import hashlib
import json
import re
import secrets
import sqlite3
import threading
import time
from contextlib import closing, contextmanager
from decimal import Decimal
from pathlib import Path

from fastapi import HTTPException

from . import arithmetic, revision, tutor_acceleration, tutor_quality, vision

DATABASE = Path(__file__).resolve().parents[4] / "output" / "tutor-cache" / "tutor-v1.sqlite3"
VERSION = "review-v1"
LEASE = 600
COOLDOWN = 60
LOCK = threading.Lock()


def hash_value(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def identity(row):
    return hash_value(
        {
            k: row[k]
            for k in (
                "record_id",
                "type",
                "paper",
                "question_number",
                "paper_sha256",
                "pixel_sha256",
                "printed_answer",
                "subject",
            )
        }
        | {"policy": VERSION, "prompt": vision.PROMPT, "model": vision.MODEL}
    )


def eligible(row):
    rid = row["record_id"]
    return (
        rid not in revision.SOLUTION_CHECKS
        and rid not in revision.PACK
        and row["type"] in ("MCQ", "NUMERICAL")
        and all(
            row.get(k)
            for k in (
                "pixel_sha256",
                "paper_sha256",
                "printed_answer",
                "subject",
                "paper",
                "question_number",
            )
        )
    )


@contextmanager
def store():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATABASE, timeout=5)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS jobs(
            fingerprint TEXT PRIMARY KEY, rid TEXT NOT NULL, state TEXT NOT NULL,
            claim TEXT NOT NULL, updated INTEGER NOT NULL, reason TEXT,
            digest TEXT, drafts TEXT, approved TEXT, checksum TEXT, reviewer TEXT)""")
        db.execute("""CREATE TABLE IF NOT EXISTS events(
            id INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL, state TEXT NOT NULL,
            reason TEXT, at INTEGER NOT NULL)""")
        db.execute("BEGIN IMMEDIATE")
        yield db


def log(db, key, state, reason=None):
    db.execute(
        "INSERT INTO events(fingerprint,state,reason,at) VALUES(?,?,?,?)",
        (key, state, reason, int(time.time())),
    )


def equivalent(kind, answer, expected):
    if kind == "MCQ":
        return answer in {"1", "2", "3", "4"} and answer == expected
    if kind != "NUMERICAL" or not all(
        re.fullmatch(r"[+-]?(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)", s) for s in (answer, expected)
    ):
        return False
    return Decimal(answer) == Decimal(expected)


def assess(row, drafts):
    if len(drafts) != 2 or not all(d.readable for d in drafts):
        return "unclear_image"
    first, second = drafts
    if not equivalent(row["type"], first.answer, second.answer):
        return "model_disagreement"
    if not equivalent(row["type"], first.answer, row["printed_answer"]):
        return "key_disagreement"
    if any(arithmetic.inspect_steps(d.steps)["conflicting_steps"] for d in drafts):
        return "arithmetic_conflict"
    return None


def checksum(key, digest, drafts, approved, reviewer):
    return hash_value([key, digest, drafts, approved, reviewer])


def read(row):
    """Return only student-visible information. Drafts never leave the review tools."""
    if not eligible(row):
        return {"state": "protected"}
    if not DATABASE.is_file():
        return {"state": "missing"}
    key = identity(row)
    with store() as db:
        job = db.execute("SELECT * FROM jobs WHERE fingerprint=?", (key,)).fetchone()
    if not job:
        return {"state": "missing"}
    state = job["state"]
    if state == "approved":
        actual = checksum(key, job["digest"], job["drafts"], job["approved"], job["reviewer"])
        if not job["approved"] or job["checksum"] != actual:
            return {"state": "held"}
        try:
            drafts = [vision.Draft.model_validate(item) for item in json.loads(job["drafts"])]
            if assess(row, drafts) or job["approved"] not in ["\n".join(d.steps) for d in drafts]:
                return {"state": "held"}
        except (ValueError, TypeError):
            return {"state": "held"}
        return {
            "state": state,
            "explanation": job["approved"],
            "model": vision.MODEL,
            "model_digest": job["digest"],
        }
    if state == "running" and time.time() - job["updated"] >= LEASE:
        return {"state": "retry"}
    if state == "unavailable":
        return {
            "state": state,
            "reason": job["reason"],
            "retry_after": max(0, int(job["updated"] + COOLDOWN - time.time())),
        }
    return {"state": state}


def claim_job(row):
    key = identity(row)
    now = int(time.time())
    claim = secrets.token_hex(16)
    with store() as db:
        old = db.execute("SELECT state,updated FROM jobs WHERE fingerprint=?", (key,)).fetchone()
        if old and not (
            (old["state"] == "running" and now - old["updated"] >= LEASE)
            or (old["state"] == "unavailable" and now - old["updated"] >= COOLDOWN)
        ):
            return None
        if db.execute(
            "SELECT 1 FROM jobs WHERE state='running' AND updated>?", (now - LEASE,)
        ).fetchone():
            return "busy"
        db.execute(
            """INSERT INTO jobs(fingerprint,rid,state,claim,updated) VALUES(?,?,'running',?,?)
            ON CONFLICT(fingerprint) DO UPDATE SET claim=excluded.claim,state='running',
            updated=excluded.updated,reason=NULL""",
            (key, row["record_id"], claim, now),
        )
        log(db, key, "running")
    return claim


def process(row, claim):
    from . import mock

    key = identity(row)
    drafts = []
    digest = None
    state, reason = "unavailable", "inference_error"
    try:
        raw = mock.checked_image(row)
        if tutor_acceleration.enabled():
            digest = tutor_acceleration.digest()
            with tutor_acceleration.session() as worker:
                drafts.append(tutor_acceleration.infer(worker, raw, row["type"], False))
                reason = tutor_acceleration.first_blocker(row, drafts[0], equivalent)
                if reason is None:
                    drafts.append(tutor_acceleration.infer(worker, raw, row["type"], True))
                    reason = assess(row, drafts)
        else:
            device = vision.device_budget()
            digest = vision.model_digest()
            drafts.append(vision.solve(raw, row["type"], False, device=device))
            reason = tutor_acceleration.first_blocker(row, drafts[0], equivalent)
            if reason is None:
                drafts.append(vision.solve(raw, row["type"], True, device=device))
                reason = assess(row, drafts)
            if vision.model_digest() != digest:
                raise vision.Unavailable()
        reason=reason or tutor_quality.gate(row,drafts)
        state = "held" if reason else "pending_review"
    except vision.BadDraft:
        state, reason = "held", "invalid_output"
    except vision.InsufficientMemory:
        reason = "low_memory"
    except vision.Unavailable:
        reason = "model_unavailable"
    except (OSError, ValueError, HTTPException):
        state, reason = "held", "image_error"
    finally:
        encoded = json.dumps([d.model_dump() for d in drafts])
        with store() as db:
            updated = db.execute(
                """UPDATE jobs SET state=?,reason=?,updated=?,digest=?,drafts=?
                WHERE fingerprint=? AND claim=? AND state='running'""",
                (state, reason, int(time.time()), digest, encoded, key, claim),
            )
            if updated.rowcount:
                log(db, key, state, reason)


def start(row):
    if not eligible(row):
        return {"state": "protected"}
    with LOCK:
        claim = claim_job(row)
        if claim is None:
            return read(row)
        if claim == "busy":
            return {"state": "busy"}
        threading.Thread(
            target=process, args=(row, claim), daemon=True, name="local-vision-tutor"
        ).start()
        return {"state": "running"}


def decide(row, expected, reviewer, accept, candidate=1):
    """Local CLI only. Require current question, current candidates and explicit sign-off."""
    from . import mock

    if not eligible(row) or not reviewer.strip() or candidate not in (1, 2):
        raise ValueError("Invalid decision")
    mock.checked_image(row)
    key = identity(row)
    with store() as db:
        job = db.execute("SELECT * FROM jobs WHERE fingerprint=?", (key,)).fetchone()
        if not job or job["state"] not in ("pending_review", "approved") or expected != ticket(job):
            raise ValueError("Refresh the review. Evidence changed or ineligible.")
        if accept and job["state"] != "pending_review":
            raise ValueError("Already approved")
        drafts = [vision.Draft.model_validate(item) for item in json.loads(job["drafts"])]
        if accept and (assess(row, drafts) or tutor_quality.gate(row,drafts)):
            raise ValueError("Unverified draft")
        approved = "\n".join(drafts[candidate - 1].steps) if accept else None
        state = "approved" if accept else "held"
        reason = f"signed_off_{candidate}" if accept else "reviewer_rejected"
        stamp = checksum(key, job["digest"], job["drafts"], approved, reviewer)
        db.execute(
            """UPDATE jobs SET state=?,reason=?,updated=?,approved=?,checksum=?,reviewer=?
            WHERE fingerprint=?""",
            (state, reason, int(time.time()), approved, stamp, reviewer, key),
        )
        log(db, key, state, reason)


def ticket(job):
    return hash_value([job[k] for k in ("fingerprint", "claim", "state", "drafts", "digest")])


def reviewed_ids(pool):
    """Filter the small set of approvals without opening a database per bank item."""
    from . import mock, student

    if not DATABASE.is_file():
        return set()
    with store() as db:
        candidates = db.execute(
            "SELECT rid,fingerprint FROM jobs WHERE state='approved'"
        ).fetchall()
    available = set()
    for rid, fingerprint in candidates:
        row = pool.get(rid)
        if not row or not eligible(row) or fingerprint != identity(row):
            continue
        try:
            mock.checked_image(row)
            if student.hybrid_solution(row, False)["state"] == "approved":
                available.add(rid)
        except HTTPException:
            continue
    return available
