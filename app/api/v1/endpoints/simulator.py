"""Generated Paper 1 practice. Clock, ordering and grading live on the server."""
import asyncio
import json
import logging
import sys
import random
import re
import secrets
from contextlib import asynccontextmanager, closing, suppress
from decimal import Decimal

from fastapi import HTTPException
from pydantic import BaseModel, Field, StrictInt

VERSION = "generated-p1-v1"
SECONDS = 180 * 60
QUOTAS = {"MCQ": 20, "NUMERICAL": 5}


def now():
    from . import revision
    return revision.now()


def active(db, owner):
    row = db.execute("""SELECT t.id FROM timed_exam t JOIN practice_state s ON t.id=s.id
                        WHERE s.owner=? AND t.ended IS NULL AND t.deadline>?
                        ORDER BY t.started DESC,t.id LIMIT 1""", (owner, now())).fetchone()
    return row[0] if row else None


class Draft(BaseModel):
    revision: StrictInt = Field(ge=0)
    answers: dict[str, str]
    flagged: list[StrictInt]
    visited: list[StrictInt]
    position: StrictInt

    def navigation(self, size):
        flags, visited = set(self.flagged), set(self.visited)
        if (len(flags) != len(self.flagged) or len(visited) != len(self.visited)
                or not flags <= visited or self.position not in visited
                or not visited <= set(range(size))):
            raise HTTPException(422, "Invalid question navigation.")
        return flags, visited


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS timed_exam (
        id TEXT PRIMARY KEY REFERENCES attempts(id), blueprint TEXT NOT NULL,
        seed TEXT NOT NULL, started INTEGER NOT NULL, deadline INTEGER NOT NULL,
        flagged TEXT NOT NULL DEFAULT '[]', visited TEXT NOT NULL DEFAULT '[0]',
        position INTEGER NOT NULL DEFAULT 0, ended INTEGER)""")
    db.execute("CREATE INDEX IF NOT EXISTS timed_due ON timed_exam(deadline) WHERE ended IS NULL")


def sample(pool, labels, subjects, seed):
    rng = random.Random(seed)
    selected, shortages, pixels = [], [], set()
    for subject in subjects:
        for kind, quota in QUOTAS.items():
            choices = []
            for rid in sorted(labels):
                row = pool[rid]
                if row["subject"] != subject or row["type"] != kind:
                    continue
                if kind == "NUMERICAL":
                    key = Decimal(row["printed_answer"])
                    if not key.is_finite() or key != key.to_integral_value():
                        continue
                if row["pixel_sha256"] in pixels:
                    continue
                pixels.add(row["pixel_sha256"])
                choices.append(row)
            if len(choices) < quota:
                shortages.append(f"{subject} {kind} needs {quota}, available {len(choices)}")
            else:
                if choices and "original_family" in choices[0]:
                    # The extended numerical pool supplies five independent families
                    # per subject, so no item type needs to reuse an earlier template.
                    used = {row["original_family"] for row in selected}
                    groups = {}
                    for row in choices:
                        name = row["original_family"]
                        if name not in used:
                            groups.setdefault(name,[]).append(row)
                    if len(groups) < quota:
                        shortages.append(f"{subject} needs more distinct exercises")
                    else:
                        selected.extend(rng.choice(groups[name]) for name in rng.sample(sorted(groups),quota))
                else:
                    selected.extend(rng.sample(choices, quota))
    if shortages:
        raise HTTPException(409, ". ".join(shortages))
    return selected


def rotation(db, owner):
    # One sequence per owner. Attempt snapshots preserve the paper number across logins.
    assigned = list(db.execute("""SELECT t.blueprint,t.deadline,t.ended FROM timed_exam t
                     JOIN practice_state s ON t.id=s.id
                     WHERE s.owner=? AND substr(t.blueprint,1,12)='original525-' ORDER BY s.rowid""", (owner,)))
    current = next((int(b.split("-")[-1]) for b, deadline, ended in reversed(assigned)
                    if ended is None and deadline > now()), None)
    return dict(number=current or len(assigned) % 5 + 1, papers=5, attempts=len(assigned),
                repeating=len(assigned) > 5 or (len(assigned) == 5 and current is None),
                active=current is not None)


def create(owner):
    from . import mock
    with closing(mock.attempts(owner)) as db:
        if current := active(db, owner):
            return {"attempt_id": current}
    pool = mock.catalog()
    seed = secrets.token_hex(16)
    blueprint = VERSION
    if not mock.sealed():
        _, labels = mock.reviewed_chapters(pool)
        rows = sample(pool, labels, mock.SUBJECTS, seed)
        for row in rows:
            mock.checked_image(row)
    with closing(mock.attempts(owner)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        # Recheck under the owner lock after the potentially slow image checks.
        if current := active(db, owner):
            return {"attempt_id": current}
        if mock.sealed():
            number = rotation(db, owner)["number"]
            blueprint = f"original525-{number}"
            rows = sorted((row for row in pool.values() if row["session_set"] == f"mock-{number}"),
                          key=lambda row: row["question_number"])
            if len(rows) != 75:
                raise HTTPException(409, "Incomplete paper.")
            for row in rows:
                mock.checked_image(row)
        token = mock.insert_attempt(db, rows, owner)
        started = now()
        db.execute("INSERT INTO timed_exam(id,blueprint,seed,started,deadline) VALUES (?,?,?,?,?)",
                   (token,blueprint,seed,started,started+SECONDS))
    return {"attempt_id":token}


def state(db, token):
    rec = db.execute("""SELECT started,deadline,flagged,visited,position,blueprint
                        FROM timed_exam WHERE id=?""",(token,)).fetchone()
    if rec:
        start,end,flags,seen,pos,version = rec
        return dict(started=start, deadline=end, server_time=now(), flagged=json.loads(flags),
                    visited=json.loads(seen), position=pos, blueprint=version)


def save(db, token, rows, draft, actual, info):
    from . import mock
    mock.check_revision(draft.revision, actual)
    if info is None:
        raise HTTPException(404, "Unknown exam.")
    if now() >= info["deadline"]:
        raise HTTPException(409, "Time is up. Open your result.")
    flags, visited = draft.navigation(len(rows))
    clean = mock.validate_answers(rows, draft.answers)
    for i,row in enumerate(rows):
        value = clean.get(row["record_id"])
        if value and i not in visited:
            raise HTTPException(422, "Visit the question before answering.")
        if value and row["type"] == "NUMERICAL" and not re.fullmatch(r"[+-]?[0-9]+", value):
            raise HTTPException(422, "Use whole numbers in the simulator.")
    db.execute("UPDATE timed_exam SET flagged=?,visited=?,position=? WHERE id=?",
               (json.dumps(sorted(flags)),json.dumps(sorted(visited)),draft.position,token))
    db.execute("""UPDATE practice_state SET answers=?,revision=revision+1,
                  updated=CURRENT_TIMESTAMP WHERE id=?""",(json.dumps(clean),token))
    return {"revision":actual+1,"server_time":now()}


def add_report(db, token, info, rows, result, expired):
    ended = info["deadline"] if expired else min(now(), info["deadline"])
    subjects = {}
    for i,(row,q) in enumerate(zip(rows,result["questions"],strict=True)):
        stats = subjects.setdefault(row["subject"],dict(correct=0,incorrect=0,skipped=0,score=0,flagged=0))
        outcome = {4:"correct",-1:"incorrect",0:"skipped"}[q["marks"]]
        stats[outcome] += 1
        stats["score"] += q["marks"]
        stats["flagged"] += int(i in info["flagged"])
        q.update(flagged=i in info["flagged"],subject=row["subject"],type=row["type"])
    result["exam"] = dict(subjects=subjects, elapsed=ended-info["started"], expired=expired,
                          blueprint=info["blueprint"])
    db.execute("UPDATE timed_exam SET ended=? WHERE id=?",(ended,token))


def sweep():
    from . import mock
    if not mock.guest_database().is_file():
        return
    with closing(mock.attempts()) as db:
        due = db.execute("""SELECT t.id,s.owner FROM timed_exam t JOIN practice_state s ON t.id=s.id
                            WHERE t.ended IS NULL AND t.deadline<=?""",(now(),)).fetchall()
    for token,owner in due:
        mock._finalize(token, None, 0, owner, sweep=True)


def sweep_accounts():
    from . import mock
    from app.db import student_store
    with student_store.connect() as db:
        due = db.execute("""SELECT t.id,s.owner FROM timed_exam t JOIN practice_state s ON t.id=s.id
                            WHERE t.ended IS NULL AND t.deadline<=%s""",(now(),)).fetchall()
    for token,owner in due:
        mock._finalize(token, None, 0, owner, sweep=True)


async def watchdog():
    while True:
        try:
            await asyncio.to_thread(sweep)
        except Exception:
            logging.getLogger(__name__).exception("Timed exam sweep failed")
        try:
            await asyncio.to_thread(sweep_accounts)
        except Exception:
            logging.getLogger(__name__).warning("Account exam sweep unavailable")
        await asyncio.sleep(3)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(watchdog())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

        # Pooled async connections belong to the event loop serving this app.
        database = sys.modules.get("app.db.database")
        if database is not None:
            await database.engine.dispose()
